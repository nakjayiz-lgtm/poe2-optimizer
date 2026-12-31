#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
overlay.py — внутриигровой оверлей PoE 2 Optimizer (ToS-safe).

Что это:
  * отдельное окно поверх игры (borderless-режим PoE2), показывает живой FPS,
    время кадра, 1% low, GPU-время кадра, CPU Present, RAM процесса игры и
    график времени кадра — аналог встроенного оверлея игры (F1) + возможности мода;
  * глобальные горячие клавиши (RegisterHotKey, без хуков и инжектов):
        Ctrl+Alt+O  — показать / скрыть оверлей
        Ctrl+Alt+M  — свернуть / показать главное окно мода
  * кнопки на оверлее: «Открыть меню» и «Скрыть».

Важно:
  * это НЕ внедрение в клиент игры: окно просто рисуется поверх (topmost),
    игра, её память и файлы не изменяются; ToS-safe;
  * данные FPS берутся из ETW-счётчиков кадров через Intel PresentMon (окно 3 с,
    обновление ~каждые 3–4 с), поэтому цифры немного запаздывают по сравнению
    со встроенным F1-оверлеем игры;
  * настройки конфига применяются только при следующем запуске игры (игра
    перезаписывает конфиг при выходе), поэтому на оверлее показан текущий
    пресет из файла, а менять его нужно в главном окне при закрытой игре.
"""
import ctypes
import ctypes.wintypes as wt
import glob
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque

import tkinter as tk
import tkinter.font as tkfont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import poe2opt as core  # noqa: E402

try:
    import psutil  # noqa: E402
except Exception:  # noqa: BLE001
    psutil = None

# ------------------------------------------------------------------ палитра (тёмное фэнтези PoE2, как в меню)
BG = "#12100d"
PANEL = "#1d1813"
PANEL2 = "#2a2219"
LINE = "#4a3b22"
FG = "#e8dcc2"
MUTED = "#a3957c"
ACCENT = "#c8a24a"
ACCENT_DARK = "#15120e"
GOOD = "#8fb86a"
WARN = "#d6953c"
BAD = "#c9584d"
BLUE = "#5aa7e6"
RED = "#d9634f"
GRAPH_BG = "#0b0a08"

FONT = ("Segoe UI", 9)
FONT_B = ("Georgia", 10, "bold")
FONT_S = ("Segoe UI", 8)
FONT_BIG = ("Segoe UI", 26, "bold")
FONT_MONO = ("Consolas", 9)

# ------------------------------------------------------------------ горячие клавиши
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

# (имя, модификаторы, VK, подпись, что делает)
HOTKEY_DEFS = [
    ("overlay", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x4F, "Ctrl+Alt+O", "показать/скрыть оверлей"),
    ("window", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x4D, "Ctrl+Alt+M", "свернуть/показать окно мода"),
]


class HotkeyManager(threading.Thread):
    """Глобальные горячие клавиши через Win32 RegisterHotKey (без хуков)."""

    _ID_BASE = 0x5000

    def __init__(self, defs, on_hotkey):
        super().__init__(daemon=True)
        self.defs = list(defs)
        self.on_hotkey = on_hotkey
        self.failed = []
        self.tid = None
        self.ready = threading.Event()

    def run(self):
        u = ctypes.windll.user32
        self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
        for i, (name, mods, vk, _title, _label) in enumerate(self.defs):
            if not u.RegisterHotKey(None, self._ID_BASE + i, mods, vk):
                self.failed.append(name)
        self.ready.set()
        msg = wt.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                name = self._hotkey_name(msg.wParam)
                if name:
                    try:
                        self.on_hotkey(name)
                    except Exception:  # noqa: BLE001
                        pass
        for i in range(len(self.defs)):
            try:
                u.UnregisterHotKey(None, self._ID_BASE + i)
            except Exception:  # noqa: BLE001
                pass

    def _hotkey_name(self, hid):
        i = int(hid) - self._ID_BASE
        return self.defs[i][0] if 0 <= i < len(self.defs) else None

    def stop(self):
        if self.tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(self.tid, WM_QUIT, 0, 0)
            except Exception:  # noqa: BLE001
                pass


def find_presentmon():
    cands = []
    w = shutil.which("presentmon")
    if w:
        cands.append(w)
    cands += glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages",
                                    "Intel.PresentMon*", "**", "presentmon.exe"), recursive=True)
    cands += glob.glob(r"C:\Program Files\PresentMon*\**\presentmon.exe", recursive=True)
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def _decode(b):
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def game_pid(proc):
    """PID процесса игры по имени exe, или None."""
    if psutil is not None:
        for p in psutil.process_iter(["name"]):
            try:
                if (p.info.get("name") or "").lower() == proc.lower():
                    return p.pid
            except Exception:  # noqa: BLE001
                continue
        return None
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {proc}", "/FO", "CSV", "/NH"],
                             capture_output=True, timeout=10,
                             creationflags=(0x08000000 if os.name == "nt" else 0)).stdout
    except Exception:  # noqa: BLE001
        return None
    import csv as _csv
    for row in _csv.reader(_decode(out).splitlines()):
        if len(row) >= 2 and row[0].strip().lower() == proc.lower():
            try:
                return int(row[1])
            except ValueError:
                pass
    return None


def current_preset_name():
    """Какой пресет сейчас записан в конфиге (или None)."""
    try:
        cur = core.parse_ini(core.read_lines())
    except Exception:  # noqa: BLE001
        return None
    for name, vals in core.PRESET_VALUES.items():
        if all(str(cur.get(k, "")).strip().lower() == str(v).strip().lower() for k, v in vals.items()):
            return name
    return None


class LiveStats(threading.Thread):
    """Живые счётчики: короткие окна PresentMon (3 с) в цикле, пока запущена игра."""

    def __init__(self, proc="PathOfExileSteam.exe", window=3, demo=None):
        super().__init__(daemon=True)
        self.proc = proc
        self.window = window
        self.auto_demo = os.environ.get("POE2OPT_OVERLAY_DEMO") == "1" if demo is None else demo
        self.lock = threading.Lock()
        self.stats = None
        self.error = None
        self.updated = 0.0
        self.game_pid = None
        self.ram_gb = None
        self.history = deque(maxlen=72)   # (frame_ms, low1_ms)
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._first = True
        self._pm = None
        self._tmp = tempfile.mkdtemp(prefix="poe2ovl_")
        self._demo_t = 0
        self._demo_vals = None

    # ---- управление
    def stop(self):
        self._stop.set()

    def pause(self):
        self._pause.set()

    def unpause(self):
        self._pause.clear()

    # ---- демо-режим (для скриншотов/автотеста)
    def step_demo(self):
        self._demo_t += 1
        t = self._demo_t * 0.4
        avg_ms = 31.0 + 3.0 * math.sin(t * 0.7) + (2.0 if int(t) % 7 == 0 else 0.0)
        low1_ms = avg_ms * 1.9 + 3.0 * math.sin(t * 0.3)
        self._demo_vals = {
            "frames": int(3000 / avg_ms), "duration": 3.0, "avg_fps": 1000.0 / avg_ms,
            "low1": 1000.0 / low1_ms, "worst_ms": avg_ms * 3.1, "median_ms": avg_ms,
            "gpu_ms": avg_ms * 0.82, "cpu_ms": 0.09,
        }
        with self.lock:
            self.game_pid = 12524
            self.ram_gb = 3.7
            self.stats = self._demo_vals
            self.error = None
            self.updated = time.time()
            self.history.append((avg_ms, low1_ms))

    # ---- поток
    def run(self):
        self._pm = find_presentmon()
        while not self._stop.is_set():
            if self.auto_demo:
                self.step_demo()
                self._stop.wait(0.4)
                continue
            pid = game_pid(self.proc)
            if pid is None:
                with self.lock:
                    self.game_pid = None
                    self.stats = None
                    self.error = None
                self._first = True
                self._stop.wait(1.5)
                continue
            if self._pause.is_set():
                self._stop.wait(0.3)
                continue
            if not self._pm:
                with self.lock:
                    self.game_pid = pid
                    self.error = "PresentMon не найден (winget install Intel.PresentMon.Console)"
                self._stop.wait(3.0)
                continue
            csv_path = os.path.join(self._tmp, "ovl.csv")
            try:
                os.remove(csv_path)
            except OSError:
                pass
            cmd = [self._pm, "--process_name", self.proc, "--output_file", csv_path,
                   "--timed", str(self.window), "--no_console_stats", "--v1_metrics",
                   "--terminate_after_timed", "--session_name", "PoE2OptOverlay"]
            if self._first:
                cmd.append("--stop_existing_session")
            try:
                subprocess.run(cmd, capture_output=True, timeout=self.window + 25,
                               creationflags=(0x08000000 if os.name == "nt" else 0))
                self._first = False
            except Exception as e:  # noqa: BLE001
                with self.lock:
                    self.game_pid = pid
                    self.error = f"PresentMon: {e}"
                self._stop.wait(1.0)
                continue
            if self._stop.is_set():
                break
            stats, err = core.parse_presentmon_csv(csv_path)
            ram = None
            if psutil is not None:
                try:
                    ram = psutil.Process(pid).memory_info().rss / (1024.0 ** 3)
                except Exception:  # noqa: BLE001
                    pass
            with self.lock:
                self.game_pid = pid
                self.ram_gb = ram
                if stats:
                    self.stats = stats
                    self.error = None
                    self.updated = time.time()
                    self.history.append((1000.0 / stats["avg_fps"], 1000.0 / stats["low1"]))
                else:
                    self.error = err
        try:
            for f in os.listdir(self._tmp):
                try:
                    os.remove(os.path.join(self._tmp, f))
                except OSError:
                    pass
            os.rmdir(self._tmp)
        except OSError:
            pass


class OverlayWindow(tk.Toplevel):
    """Компактное окно поверх игры: FPS/кадр/1% low/GPU/CPU/RAM + график + кнопки."""

    W, H = 386, 212
    BASE_W, BASE_H = 386, 212
    BASE_ALPHA = 0.93
    PRESET_SHORT = {"performance": "Производительность", "balanced": "Баланс", "quality": "Качество"}
    HINT_NORMAL = "Ctrl+Alt+M — скрыть окно · Ctrl+колесо — прозрачность · Shift+колесо — размер"
    HINT_FIRST = "Перетащите мышью куда удобно · Ctrl+Alt+O — скрыть/показать"

    def __init__(self, master, live, on_open_menu=None, on_close=None, saved=None, on_save=None):
        super().__init__(master)
        self.live = live
        self.on_open_menu = on_open_menu
        self.on_close = on_close
        self.on_save = on_save
        saved = saved if isinstance(saved, dict) else {}
        self.scale = self._clamp_scale(saved.get("ovl_scale", 1.0))
        self.alpha = self._clamp_alpha(saved.get("ovl_alpha", self.BASE_ALPHA))
        self.W, self.H = int(self.BASE_W * self.scale), int(self.BASE_H * self.scale)
        self._hint_done = bool(saved.get("ovl_hint_shown", False))
        self._hint_job = None
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        try:
            self.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self.configure(bg=BG, highlightthickness=1, highlightbackground=ACCENT)
        # позиция запоминается между запусками; по умолчанию — левый верхний угол (F1-панель игры справа)
        self._pos = self._restore_pos(saved.get("ovl_pos"))
        self.geometry(f"{self.W}x{self.H}+{self._pos[0]}+{self._pos[1]}")
        self._job = None
        self._preset_name = None
        self._preset_ts = 0.0
        self._drag = None
        self._make_fonts()
        self._build()

    # ---------------- память положения/прозрачности/масштаба
    @staticmethod
    def _clamp_scale(v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = 1.0
        return max(0.8, min(1.6, round(v, 2)))

    @classmethod
    def _clamp_alpha(cls, v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = cls.BASE_ALPHA
        return max(0.4, min(1.0, round(v, 2)))

    def _restore_pos(self, pos):
        x, y = 30, 40
        try:
            if isinstance(pos, (list, tuple)) and len(pos) == 2:
                x, y = int(pos[0]), int(pos[1])
        except (TypeError, ValueError):
            x, y = 30, 40
        # не даём окну уехать за пределы экрана (например, после смены монитора)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(-self.W + 90, min(x, sw - 90))
        y = max(0, min(y, sh - 70))
        return [x, y]

    def _save_state(self):
        if self.on_save is None:
            return
        try:
            self.on_save({"ovl_pos": [int(self._pos[0]), int(self._pos[1])], "ovl_alpha": self.alpha,
                          "ovl_scale": self.scale, "ovl_hint_shown": bool(self._hint_done)})
        except Exception:  # noqa: BLE001
            pass

    def _make_fonts(self):
        s = self.scale
        self.f_b = tkfont.Font(root=self, family="Georgia", size=max(7, int(round(10 * s))), weight="bold")
        self.f_s = tkfont.Font(root=self, family="Segoe UI", size=max(6, int(round(8 * s))))
        self.f_big = tkfont.Font(root=self, family="Segoe UI", size=max(14, int(round(26 * s))), weight="bold")
        self.f_mono = tkfont.Font(root=self, family="Consolas", size=max(7, int(round(9 * s))))

    def _wheel_alpha(self, e):
        delta = 0.05 if getattr(e, "delta", 0) > 0 else -0.05
        self.alpha = self._clamp_alpha(self.alpha + delta)
        try:
            self.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self._save_state()
        return "break"

    def _wheel_scale(self, e):
        step = 0.1 if getattr(e, "delta", 0) > 0 else -0.1
        self._set_scale(self.scale + step)
        return "break"

    def _set_scale(self, sc):
        sc = self._clamp_scale(sc)
        if abs(sc - self.scale) < 0.005:
            return
        self.scale = sc
        self.W, self.H = int(self.BASE_W * sc), int(self.BASE_H * sc)
        for w in self.winfo_children():
            w.destroy()
        self._make_fonts()
        self._build()
        self.geometry(f"{self.W}x{self.H}+{self._pos[0]}+{self._pos[1]}")
        self._render()
        self._save_state()

    # ---------------- построение
    def _build(self):
        s = self.scale
        pad = max(6, int(round(8 * s)))
        head = tk.Frame(self, bg=PANEL, height=int(round(22 * s)))
        head.pack(fill="x", side="top")
        head.pack_propagate(False)
        tk.Label(head, text="PoE 2 Optimizer", bg=PANEL, fg=ACCENT, font=self.f_b).pack(side="left", padx=(pad, 6))
        tk.Label(head, text="перетащить мышью", bg=PANEL, fg=MUTED, font=self.f_s).pack(side="left")
        tk.Label(head, text="Ctrl+Alt+O — скрыть", bg=PANEL, fg=MUTED, font=self.f_s).pack(side="right", padx=(4, pad))

        body = tk.Frame(self, bg=BG)
        body.pack(fill="x", padx=pad, pady=(6, 0))
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", anchor="nw")
        self.lbl_fps = tk.Label(left, text="—", bg=BG, fg=FG, font=self.f_big, width=4, anchor="w")
        self.lbl_fps.pack(side="left", anchor="n")
        col = tk.Frame(left, bg=BG)
        col.pack(side="left", anchor="n", padx=(0, 4), pady=(4, 0))
        tk.Label(col, text="FPS", bg=BG, fg=MUTED, font=self.f_b).pack(anchor="w")
        self.lbl_frame = tk.Label(col, text="", bg=BG, fg=FG, font=self.f_s, anchor="w", justify="left")
        self.lbl_frame.pack(anchor="w")
        self.lbl_low = tk.Label(col, text="", bg=BG, fg=MUTED, font=self.f_s, anchor="w", justify="left")
        self.lbl_low.pack(anchor="w")

        self.canvas = tk.Canvas(body, width=int(round(172 * s)), height=int(round(62 * s)), bg=GRAPH_BG,
                                highlightthickness=0, bd=0)
        self.canvas.pack(side="right", anchor="ne")

        self.lbl_info = tk.Label(self, text="", bg=BG, fg=FG, font=self.f_mono, anchor="w", justify="left")
        self.lbl_info.pack(fill="x", padx=pad, pady=(4, 0))
        self.lbl_status = tk.Label(self, text="", bg=BG, fg=MUTED, font=self.f_s, anchor="w", justify="left")
        self.lbl_status.pack(fill="x", padx=pad, pady=(1, 0))

        foot = tk.Frame(self, bg=BG)
        foot.pack(fill="x", padx=pad, pady=(4, 0))
        self.lbl_preset = tk.Label(foot, text="", bg=BG, fg=ACCENT, font=self.f_s, anchor="w")
        self.lbl_preset.pack(side="left")
        btn = dict(bg=PANEL2, fg=FG, activebackground=LINE, activeforeground=FG, relief="flat", bd=0,
                   font=self.f_s, padx=8, pady=3, cursor="hand2", highlightthickness=0)
        tk.Button(foot, text="Скрыть", command=self._hide_click, **btn).pack(side="right", padx=(4, 0))
        tk.Button(foot, text="Меню", command=self._menu_click, **btn).pack(side="right")

        self.lbl_hint = tk.Label(self, text=self.HINT_NORMAL, bg=BG, fg=MUTED, font=self.f_s, anchor="w",
                                 justify="left", wraplength=max(100, self.W - 2 * pad - 4))
        self.lbl_hint.pack(fill="x", padx=pad)

        # перетаскивание за любое место окна (и запоминание позиции после отпускания)
        for w in (self, head, body, left, col, self.lbl_fps, self.lbl_info, self.lbl_status,
                  self.lbl_preset, self.canvas, self.lbl_hint, self.lbl_frame, self.lbl_low):
            w.bind("<ButtonPress-1>", self._drag_start, add="+")
            w.bind("<B1-Motion>", self._drag_move, add="+")
            w.bind("<ButtonRelease-1>", self._drag_end, add="+")
        self._bind_wheel(self)

    def _bind_wheel(self, w):
        w.bind("<Control-MouseWheel>", self._wheel_alpha, add="+")
        w.bind("<Shift-MouseWheel>", self._wheel_scale, add="+")
        for ch in w.winfo_children():
            self._bind_wheel(ch)

    def _drag_start(self, e):
        self._drag = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())

    def _drag_move(self, e):
        if self._drag:
            x = e.x_root - self._drag[0]
            y = e.y_root - self._drag[1]
            self._pos = [x, y]
            self.geometry(f"+{x}+{y}")

    def _drag_end(self, e=None):
        self._drag = None
        self._save_state()

    def _hide_click(self):
        self.hide()
        if self.on_close:
            self.on_close()

    def _menu_click(self):
        if self.on_open_menu:
            self.on_open_menu()

    # ---------------- показ/скрытие
    @property
    def visible(self):
        try:
            return bool(self.winfo_exists()) and self.state() != "withdrawn"
        except tk.TclError:
            return False

    def show(self):
        self.deiconify()
        self.lift()
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        if not self._hint_done:
            self._show_first_hint()
        self._render()
        if self._job is None:
            self._job = self.after(300, self._tick)

    def _show_first_hint(self):
        """Подсказка при самом первом показе оверлея (один раз, флаг ovl_hint_shown)."""
        self._hint_done = True
        try:
            self.lbl_hint.configure(text=self.HINT_FIRST, fg=ACCENT)
        except (tk.TclError, AttributeError):
            pass
        self._hint_job = self.after(12000, self._end_first_hint)
        self._save_state()

    def _end_first_hint(self):
        self._hint_job = None
        try:
            if self.winfo_exists():
                self.lbl_hint.configure(text=self.HINT_NORMAL, fg=MUTED)
        except (tk.TclError, AttributeError):
            pass

    def hide(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None
        self.withdraw()

    def _hwnd(self):
        try:
            u = ctypes.windll.user32
            return u.GetParent(self.winfo_id()) or self.winfo_id()
        except Exception:  # noqa: BLE001
            return None

    def _raise_topmost(self):
        """Окно игры в borderless-режиме тоже topmost, поэтому периодически поднимаем своё окно."""
        try:
            hwnd = self._hwnd()
            if not hwnd:
                return
            u = ctypes.windll.user32
            HWND_TOPMOST = ctypes.c_void_p(-1)
            SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
            u.SetWindowPos(ctypes.c_void_p(hwnd), HWND_TOPMOST, 0, 0, 0, 0,
                           SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
        except Exception:  # noqa: BLE001
            pass

    def set_click_through(self, on):
        """В игре окно «прозрачно» для мыши (клики уходят в игру, фокус не крадётся).

        На рабочем столе (игра не запущена) — интерактивно: можно перетаскивать и нажимать кнопки.
        """
        if getattr(self, "_click_through", None) == on:
            return
        hwnd = self._hwnd()
        if not hwnd:
            return
        try:
            u = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_TRANSPARENT = 0x20
            WS_EX_LAYERED = 0x80000
            WS_EX_NOACTIVATE = 0x08000000
            SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x1, 0x2, 0x4, 0x10, 0x20
            ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if on:
                ex |= WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_LAYERED
            else:
                ex &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
            u.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0,
                           SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED)
            self._click_through = on
        except Exception:  # noqa: BLE001
            pass

    def _tick(self):
        self._job = None
        try:
            if not self.winfo_exists():
                return
            with self.live.lock:
                pid = self.live.game_pid
            self.set_click_through(pid is not None)
            self._raise_topmost()
            self._render()
            self._job = self.after(300, self._tick)
        except tk.TclError:
            pass

    # ---------------- отрисовка
    def _render(self):
        with self.live.lock:
            pid = self.live.game_pid
            stats = dict(self.live.stats) if self.live.stats else None
            err = self.live.error
            updated = self.live.updated
            ram = self.live.ram_gb
            hist = list(self.live.history)
        # имя пресета — не чаще раза в секунду
        now = time.time()
        if now - self._preset_ts > 1.0:
            self._preset_ts = now
            self._preset_name = current_preset_name()
        pname = self.PRESET_SHORT.get(self._preset_name) if self._preset_name else None
        self.lbl_preset.configure(text=("Пресет: " + pname) if pname else "Пресет: свой")
        self._draw_graph(hist)
        if pid is None:
            self.lbl_fps.configure(text="—", fg=MUTED)
            self.lbl_frame.configure(text="игра не запущена")
            self.lbl_low.configure(text="")
            self.lbl_info.configure(text="")
            self.lbl_status.configure(text=f"Запустите {self.live.proc} — оверлей сам подхватит кадры")
            return
        if stats is None:
            self.lbl_fps.configure(text="…", fg=MUTED)
            self.lbl_frame.configure(text="первый замер…")
            self.lbl_low.configure(text="")
            self.lbl_info.configure(text=f"RAM игры: {ram:.1f} ГБ" if ram else "")
            self.lbl_status.configure(text=(err or f"Ждём кадры (окно {self.live.window} с)…"))
            return
        avg_fps = stats["avg_fps"]
        frame_ms = 1000.0 / avg_fps
        col = GOOD if avg_fps >= 55 else (ACCENT if avg_fps >= 30 else BAD)
        self.lbl_fps.configure(text=f"{avg_fps:.0f}" if avg_fps >= 10 else f"{avg_fps:.1f}", fg=col)
        self.lbl_frame.configure(text=f"кадр {frame_ms:.1f} мс")
        self.lbl_low.configure(text=f"1% low {stats['low1']:.1f}")
        parts = []
        if stats.get("gpu_ms") is not None:
            parts.append(f"GPU {stats['gpu_ms']:.1f} мс")
        if stats.get("cpu_ms") is not None:
            parts.append(f"CPU {stats['cpu_ms']:.2f} мс")
        if ram:
            parts.append(f"RAM {ram:.1f} ГБ")
        self.lbl_info.configure(text=" · ".join(parts) if parts else "GPU/CPU/RAM: нет данных")
        age = max(0.0, now - updated) if updated else 0.0
        self.lbl_status.configure(text=f"окно {self.live.window} с · обновлено {age:.0f} с назад · PID {pid}")

    def _draw_graph(self, hist):
        c = self.canvas
        c.delete("all")
        w, h = int(c["width"]), int(c["height"])
        c.create_line(0, h - 1, w, h - 1, fill="#2a2219")
        if len(hist) < 2:
            c.create_text(w // 2, h // 2, text="график кадра", fill="#5a4d3a", font=self.f_s)
            return
        vals = [m for pair in hist for m in pair]
        ymax = max(40.0, max(vals) * 1.25)
        n = len(hist)
        dx = (w - 4) / max(1, n - 1)

        def y_of(ms):
            return 3 + (h - 6) * (1.0 - ms / ymax)

        # опорная линия 30 FPS (33.3 мс)
        if 33.3 < ymax:
            y30 = y_of(33.3)
            c.create_line(0, y30, w, y30, fill="#3a2f20", dash=(2, 3))
        for color, idx in ((RED, 1), (BLUE, 0)):
            pts = []
            for i, pair in enumerate(hist):
                pts += [2 + i * dx, y_of(pair[idx])]
            if len(pts) >= 4:
                c.create_line(*pts, fill=color, width=1.5, smooth=False)
