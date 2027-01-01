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

# ------------------------------------------------------------------ палитра (стиль меню PoE2: уголь, пергамент, старое золото)
BG = "#0e0c0a"          # почти чёрный фон окна
PANEL = "#17130d"       # шапка
PANEL2 = "#241d14"      # кнопки в покое
PANEL_HI = "#33291a"    # кнопка под курсором
LINE = "#4a3b22"        # рамки
GOLD_DIM = "#6b5528"    # тонкие разделители-волоски
FG = "#e8dcc2"          # пергаментный текст
MUTED = "#a3957c"
ACCENT = "#c8a24a"      # золото
ACCENT_HI = "#e6c56a"
ACCENT_DARK = "#15120e"
GOOD = "#8fb86a"
WARN = "#d6953c"
BAD = "#c9584d"
BLUE = "#5aa7e6"
GOLD_LINE = "#d6b45a"   # линия времени кадра на графике
RED = "#d9634f"
GRAPH_BG = "#0a0908"

FONT = ("Segoe UI", 9)
FONT_B = ("Georgia", 10, "bold")
FONT_S = ("Segoe UI", 8)
FONT_BIG = ("Times New Roman", 26, "bold")  # крупная цифра FPS — антиква, ровные цифры
FONT_MONO = ("Consolas", 9)
FONT_ORN = ("Segoe UI Symbol", 9)      # ромб-орнамент ◆ (рисуется этим шрифтом)

# ------------------------------------------------------------------ горячие клавиши
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

# (имя, модификаторы, VK, подпись, что делает)
# Две комбинации настраиваются в «Настройках» (задача 3), остальные — фиксированные.
OVL_HOTKEY_OPTS = ("Ctrl+Alt+O", "Ctrl+Alt+H", "Ctrl+Alt+F12", "Ctrl+Alt+F11")
WIN_HOTKEY_OPTS = ("Ctrl+Alt+M", "Ctrl+Alt+W", "Ctrl+Alt+F10", "Ctrl+Alt+F9")


def _combo_vk(combo):
    """'Ctrl+Alt+F12' -> (флаги модификаторов, VK-код клавиши)."""
    parts = [p.strip().lower() for p in str(combo).split("+") if p.strip()]
    mods, key = 0, (parts[-1] if parts else "")
    for p in parts[:-1]:
        if p in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif p == "alt":
            mods |= MOD_ALT
        elif p == "shift":
            mods |= MOD_SHIFT
        elif p in ("win", "super"):
            mods |= MOD_WIN
    vk = 0
    if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    elif len(key) == 1:
        vk = ord(key.upper())
    return mods, vk


def build_hotkey_defs(ovl_hotkey=None, window_hotkey=None):
    """Список горячих клавиш с учётом выбранных пользователем комбинаций."""
    ovk_combo = ovl_hotkey if ovl_hotkey in OVL_HOTKEY_OPTS else OVL_HOTKEY_OPTS[0]
    win_combo = window_hotkey if window_hotkey in WIN_HOTKEY_OPTS else WIN_HOTKEY_OPTS[0]
    om, ovk = _combo_vk(ovk_combo)
    wm, wvk = _combo_vk(win_combo)
    ac = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
    return [
        ("overlay", om | MOD_NOREPEAT, ovk, ovk_combo, "показать/скрыть оверлей"),
        ("window", wm | MOD_NOREPEAT, wvk, win_combo, "свернуть/показать окно мода"),
        ("ovl_alpha_dn", ac, 0x39, "Ctrl+Alt+9", "менее прозрачный оверлей"),
        ("ovl_alpha_up", ac, 0x30, "Ctrl+Alt+0", "более прозрачный оверлей"),
        ("ovl_scale_dn", ac, 0x38, "Ctrl+Alt+8", "мельче оверлей"),
        ("ovl_scale_up", ac, 0x37, "Ctrl+Alt+7", "крупнее оверлей"),
        ("ovl_layout", ac, 0x4C, "Ctrl+Alt+L", "раскладка оверлея"),
        ("ovl_compact", ac, 0x43, "Ctrl+Alt+C", "компактный оверлей"),
        ("ovl_pause", ac, 0x20, "Ctrl+Alt+Space", "пауза графика"),
        ("ovl_monitor", ac, 0x4E, "Ctrl+Alt+N", "другой монитор"),
        ("ovl_snap", ac, 0x47, "Ctrl+Alt+G", "привязка к краю экрана"),
    ]


HOTKEY_DEFS = build_hotkey_defs()


def hotkey_text(name, defs=None):
    """Подпись комбинации для подсказок ('Ctrl+Alt+O')."""
    for d in (defs or HOTKEY_DEFS):
        if d[0] == name:
            return d[3]
    return ""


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
                if not self._pause.is_set():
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
    PRESET_SHORT = {"turbo": "Турбо 80 FPS", "performance": "Производительность", "balanced": "Баланс", "quality": "Качество"}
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
        # режимы оверлея (задачи 4–13)
        self.compact = bool(saved.get("ovl_compact", False))
        lay = saved.get("ovl_layout", "full")
        self.layout = lay if lay in ("min", "full", "graph") else "full"
        self.monitor = saved.get("ovl_monitor", "primary")
        if self.monitor not in ("primary", "second"):
            self.monitor = "primary"
        self.warn_fps = self._num(saved.get("warn_below_fps", 0), 0.0)
        self.sound_on = bool(saved.get("sound", True))
        self.paused = False
        self._sess = None
        self._sess_pid = None
        self._sess_upd = 0.0
        self._beep_ts = 0.0
        self.W, self.H = int(self.BASE_W * self.scale), int(self._base_h() * self.scale)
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

    @staticmethod
    def _num(v, default=0.0):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    def _base_h(self):
        """Высота окна без масштаба по текущему режиму (компактно/раскладка)."""
        if self.compact:
            return 113
        if self.layout == "min":
            return 144
        if self.layout == "graph":
            return 181
        return self.BASE_H

    def _restore_pos(self, pos):
        x, y = 30, 40
        try:
            if isinstance(pos, (list, tuple)) and len(pos) == 2:
                x, y = int(pos[0]), int(pos[1])
        except (TypeError, ValueError):
            x, y = 30, 40
        # не даём окну уехать за пределы виртуального экрана (учитываем второй монитор)
        try:
            u = ctypes.windll.user32
            vx, vy = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
            vw, vh = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
            if vw <= 0 or vh <= 0:
                raise ValueError
        except Exception:  # noqa: BLE001
            vx, vy, vw, vh = 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(vx - self.W + 90, min(x, vx + vw - 90))
        y = max(vy, min(y, vy + vh - 70))
        return [x, y]

    def _save_state(self):
        if self.on_save is None:
            return
        try:
            self.on_save({"ovl_pos": [int(self._pos[0]), int(self._pos[1])], "ovl_alpha": self.alpha,
                          "ovl_scale": self.scale, "ovl_hint_shown": bool(self._hint_done),
                          "ovl_compact": bool(self.compact), "ovl_layout": self.layout,
                          "ovl_monitor": self.monitor})
        except Exception:  # noqa: BLE001
            pass

    def _make_fonts(self):
        s = self.scale
        self.f_b = tkfont.Font(root=self, family="Georgia", size=max(7, int(round(10 * s))), weight="bold")
        self.f_s = tkfont.Font(root=self, family="Segoe UI", size=max(6, int(round(8 * s))))
        self.f_big = tkfont.Font(root=self, family="Times New Roman", size=max(14, int(round(26 * s))),
                                 weight="bold")
        self.f_mono = tkfont.Font(root=self, family="Consolas", size=max(7, int(round(9 * s))))
        self.f_orn = tkfont.Font(root=self, family="Segoe UI Symbol", size=max(6, int(round(9 * s))))

    def alpha_step(self, delta):
        """Прозрачность кнопками/горячими клавишами (задача 6)."""
        self.alpha = self._clamp_alpha(self.alpha + delta)
        try:
            self.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self._save_state()

    def alpha_up(self):
        self.alpha_step(0.05)

    def alpha_down(self):
        self.alpha_step(-0.05)

    def scale_up(self):
        self._set_scale(self.scale + 0.1)

    def scale_down(self):
        self._set_scale(self.scale - 0.1)

    def _wheel_alpha(self, e):
        self.alpha_step(0.05 if getattr(e, "delta", 0) > 0 else -0.05)
        return "break"

    def _wheel_scale(self, e):
        self._set_scale(self.scale + (0.1 if getattr(e, "delta", 0) > 0 else -0.1))
        return "break"

    def _set_scale(self, sc):
        sc = self._clamp_scale(sc)
        if abs(sc - self.scale) < 0.005:
            return
        self.scale = sc
        self.W, self.H = int(self.BASE_W * sc), int(self._base_h() * sc)
        for w in self.winfo_children():
            w.destroy()
        self._make_fonts()
        self._build()
        self.geometry(f"{self.W}x{self.H}+{self._pos[0]}+{self._pos[1]}")
        self._render()
        self._save_state()

    # ---------------- режимы и действия (задачи 7–13)
    LAYOUTS = ("full", "min", "graph")

    def cycle_layout(self):
        """Раскладка оверлея: полная → минимум → график (задача 9)."""
        try:
            i = (self.LAYOUTS.index(self.layout) + 1) % len(self.LAYOUTS)
        except ValueError:
            i = 0
        self.layout = self.LAYOUTS[i]
        self._apply_mode()
        self._save_state()
        self._render()

    def toggle_compact(self):
        """Компактный режим: только FPS и время кадра (задача 7)."""
        self.compact = not self.compact
        self._apply_mode()
        self._save_state()
        self._render()

    def toggle_pause(self, e=None):
        """Пауза сбора статистики по клику на график (задача 13)."""
        self.paused = not self.paused
        if self.paused:
            self.live.pause()
        else:
            self.live.unpause()
        self._update_pause_btn()
        self._render()
        return "break"

    def _update_pause_btn(self):
        b = getattr(self, "hbtns", {}).get("pause")
        if b is None:
            return
        try:
            b.configure(text=">" if self.paused else "II",
                        fg=GOOD if self.paused else MUTED, bg=PANEL)
        except tk.TclError:
            pass

    def _btn_rest(self, key):
        """Вернуть кнопке шапки вид в покое (после ухода курсора)."""
        b = getattr(self, "hbtns", {}).get(key)
        if b is None:
            return
        try:
            if key == "pause" and self.paused:
                b.configure(fg=GOOD, bg=PANEL)
            else:
                b.configure(fg=MUTED, bg=PANEL)
        except tk.TclError:
            pass

    def _hint_set(self, text):
        """Подсказка внизу окна (используется как tooltip для кнопок)."""
        try:
            w = getattr(self, "lbl_hint", None)
            if w is not None and w.winfo_exists():
                w.configure(text=text)
        except tk.TclError:
            pass

    # ---- мониторы (задача 12)
    def _monitors(self):
        """Прямоугольники мониторов [(left, top, right, bottom), …] через WinAPI."""
        rects = []
        try:
            import ctypes.wintypes as wt
            u = ctypes.windll.user32

            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                            ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

            def cb(hmon, _hdc, _lprc, _dw):
                mi = MONITORINFO()
                mi.cbSize = ctypes.sizeof(MONITORINFO)
                if u.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                    r = mi.rcMonitor
                    rects.append((int(r.left), int(r.top), int(r.right), int(r.bottom)))
                return 1

            enum = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC,
                                      ctypes.POINTER(wt.RECT), wt.DWORD)
            u.EnumDisplayMonitors(None, None, enum(cb), 0)
        except Exception:  # noqa: BLE001
            return []
        return rects

    def _monitor_rect(self, which=None):
        """Прямоугольник выбранного монитора (основной по умолчанию)."""
        which = which or self.monitor
        ms = self._monitors()
        if not ms:
            return None
        primary = next((r for r in ms if r[0] == 0 and r[1] == 0), ms[0])
        if which == "second" and len(ms) > 1:
            return next((r for r in ms if r != primary), primary)
        return primary

    def set_monitor(self, which=None):
        """Перенести оверлей на основной/второй монитор (задача 12)."""
        which = which or ("second" if self.monitor == "primary" else "primary")
        ms = self._monitors()
        if len(ms) < 2:
            which = "primary"
        rect = self._monitor_rect(which)
        if not rect:
            return
        self.monitor = which
        x, y = rect[0] + 24, rect[1] + 24
        self._pos = [x, y]
        try:
            self.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass
        self._save_state()

    # ---- магнит к краю (задача 10)
    def _snap_pos(self, x, y, margin=10):
        """Притянуть к краям монитора, если отступ < margin px."""
        rect = self._monitor_rect()
        if not rect:
            return x, y
        left, top, right, bottom = rect
        if abs(x - left) < margin:
            x = left
        elif abs((x + self.W) - right) < margin:
            x = right - self.W
        if abs(y - top) < margin:
            y = top
        elif abs((y + self.H) - bottom) < margin:
            y = bottom - self.H
        return int(x), int(y)

    def snap_now(self):
        """Привязать окно к краю экрана вручную (Ctrl+Alt+G)."""
        x, y = self._snap_pos(int(self._pos[0]), int(self._pos[1]))
        self._pos = [x, y]
        try:
            self.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass
        self._save_state()

    # ---- пауза по клику на график
    def _graph_press(self, e):
        self._graph_from = (e.x_root, e.y_root)

    def _graph_release(self, e):
        frm = getattr(self, "_graph_from", None)
        self._graph_from = None
        if not frm:
            return
        if abs(e.x_root - frm[0]) < 4 and abs(e.y_root - frm[1]) < 4:
            self.toggle_pause()

    # ---------------- построение
    def _build(self):
        s = self.scale
        pad = max(6, int(round(8 * s)))
        head = tk.Frame(self, bg=PANEL, height=int(round(22 * s)))
        head.pack(fill="x", side="top")
        head.pack_propagate(False)
        # золотой волосок внизу шапки (внутри фиксированной высоты — не ест высоту окна)
        tk.Frame(head, bg=GOLD_DIM, height=1).pack(fill="x", side="bottom")
        row = tk.Frame(head, bg=PANEL)
        row.pack(fill="both", expand=True)
        tk.Label(row, text="◆", bg=PANEL, fg=ACCENT, font=self.f_orn).pack(side="left", padx=(pad, 0))
        tk.Label(row, text="PoE 2 Optimizer", bg=PANEL, fg=ACCENT, font=self.f_b).pack(side="left", padx=(4, 6))
        # кнопки управления (задачи 6/9/13): прозрачность, масштаб, пауза, раскладка
        btns = tk.Frame(row, bg=PANEL)
        btns.pack(side="right", padx=(4, pad))
        self.hbtns = {}

        def hbtn(key, sym, tip, cmd):
            b = tk.Label(btns, text=sym, bg=PANEL, fg=MUTED, font=self.f_s, padx=4, pady=1,
                         relief="flat", cursor="hand2")
            b.pack(side="right", padx=1)
            b.bind("<Button-1>", lambda e: cmd())
            b.bind("<Enter>", lambda e: (b.configure(fg=ACCENT_HI, bg=PANEL_HI), self._hint_set(tip)))
            b.bind("<Leave>", lambda e: (self._btn_rest(key), self._hint_set(
                self.HINT_FIRST if not getattr(self, "_hint_done", False) else self.HINT_NORMAL)))
            self.hbtns[key] = b
            return b

        hbtn("hide", "✕", "Скрыть оверлей (Ctrl+Alt+O)", self._hide_click)
        hbtn("scale_dn", "S−", "Мельче (Shift+колесо)", self.scale_down)
        hbtn("scale_up", "S+", "Крупнее (Shift+колесо)", self.scale_up)
        hbtn("alpha_dn", "−", "Менее прозрачный (Ctrl+колесо)", self.alpha_down)
        hbtn("alpha_up", "+", "Более прозрачный (Ctrl+колесо)", self.alpha_up)
        hbtn("pause", "II", "Пауза графика (Ctrl+Alt+Space)", self.toggle_pause)
        hbtn("layout", "≡", "Раскладка: полная/минимум/график (Ctrl+Alt+L)", self.cycle_layout)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="x", padx=pad, pady=(6, 0))
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", anchor="nw")
        self.lbl_fps = tk.Label(left, text="—", bg=BG, fg=FG, font=self.f_big, width=4, anchor="w")
        self.lbl_fps.pack(side="left", anchor="n")
        col = tk.Frame(left, bg=BG)
        col.pack(side="left", anchor="n", padx=(0, 4), pady=(4, 0))
        tk.Label(col, text="FPS", bg=BG, fg=ACCENT, font=self.f_b).pack(anchor="w")
        self.lbl_frame = tk.Label(col, text="", bg=BG, fg=FG, font=self.f_s, anchor="w", justify="left")
        self.lbl_frame.pack(anchor="w")
        self.lbl_low = tk.Label(col, text="", bg=BG, fg=MUTED, font=self.f_s, anchor="w", justify="left")
        self.lbl_low.pack(anchor="w")

        self.canvas = tk.Canvas(body, width=int(round(172 * s)), height=int(round(62 * s)), bg=GRAPH_BG,
                                highlightthickness=1, highlightbackground=LINE, bd=0)
        self.canvas.pack(side="right", anchor="ne")

        self.lbl_info = tk.Label(self, text="", bg=BG, fg=FG, font=self.f_mono, anchor="w", justify="left")
        self.lbl_info.pack(fill="x", padx=pad, pady=(4, 0))
        self.lbl_status = tk.Label(self, text="", bg=BG, fg=MUTED, font=self.f_s, anchor="w", justify="left")
        self.lbl_status.pack(fill="x", padx=pad, pady=(1, 0))

        foot = tk.Frame(self, bg=BG)
        foot.pack(fill="x", padx=pad, pady=(4, 0))
        self.lbl_preset = tk.Label(foot, text="", bg=BG, fg=ACCENT, font=self.f_s, anchor="w")
        self.lbl_preset.pack(side="left")
        # кнопки «Меню»/«Скрыть»: тонкая золотая рамка, подсветка при нажатии
        btn = dict(bg=PANEL2, fg=FG, activebackground=PANEL_HI, activeforeground=ACCENT_HI,
                   relief="flat", bd=0, font=self.f_s, padx=8, pady=3, cursor="hand2",
                   highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT)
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
        # клик по графику без движения мыши = пауза (задача 13)
        self.canvas.bind("<ButtonPress-1>", self._graph_press, add="+")
        self.canvas.bind("<ButtonRelease-1>", self._graph_release, add="+")
        self._pad = pad
        self._apply_mode()
        self._update_pause_btn()
        self._bind_wheel(self)

    def _apply_mode(self):
        """Компактный режим и раскладки (задачи 7/9): скрыть блоки, подогнать высоту."""
        if getattr(self, "lbl_low", None) is None:
            return
        try:
            if self.compact or self.layout == "graph":
                self.lbl_low.pack_forget()
            else:
                self.lbl_low.pack(anchor="w")
            if self.compact or self.layout in ("min", "graph"):
                self.lbl_info.pack_forget()
            else:
                self.lbl_info.pack(fill="x", padx=self._pad, pady=(4, 0), before=self.lbl_status)
            if self.compact or self.layout == "min":
                self.canvas.pack_forget()
            else:
                self.canvas.pack(side="right", anchor="ne")
        except tk.TclError:
            return
        self.W, self.H = int(self.BASE_W * self.scale), int(self._base_h() * self.scale)
        try:
            self.geometry(f"{self.W}x{self.H}+{int(self._pos[0])}+{int(self._pos[1])}")
        except tk.TclError:
            pass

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
        # магнит к краю экрана при отпускании (задача 10)
        try:
            x, y = self._snap_pos(int(self._pos[0]), int(self._pos[1]))
            if (x, y) != (int(self._pos[0]), int(self._pos[1])):
                self._pos = [x, y]
                self.geometry(f"+{x}+{y}")
        except (tk.TclError, ValueError, TypeError):
            pass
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
        if not self.compact and self.layout != "min":
            self._draw_graph(hist)
        if pid is None:
            self._sess = None
            self.lbl_fps.configure(text="—", fg=MUTED)
            self.lbl_frame.configure(text="игра не запущена")
            self.lbl_low.configure(text="")
            self.lbl_info.configure(text="")
            self.lbl_status.configure(text=self._pause_prefix() +
                                      f"Запустите {self.live.proc} — оверлей сам подхватит кадры")
            return
        if stats is None:
            self.lbl_fps.configure(text="…", fg=MUTED)
            self.lbl_frame.configure(text="первый замер…")
            self.lbl_low.configure(text="")
            self.lbl_info.configure(text=f"RAM игры: {ram:.1f} ГБ" if ram else "")
            self.lbl_status.configure(text=self._pause_prefix() +
                                      (err or f"Ждём кадры (окно {self.live.window} с)…"))
            return
        avg_fps = stats["avg_fps"]
        frame_ms = 1000.0 / avg_fps
        col = GOOD if avg_fps >= 55 else (ACCENT if avg_fps >= 30 else BAD)
        # задача 4: предупреждение о низком FPS (красным + звук, если звук включён)
        if self.warn_fps > 0 and avg_fps < self.warn_fps:
            col = RED
            self._beep_low()
        self.lbl_fps.configure(text=f"{avg_fps:.0f}" if avg_fps >= 10 else f"{avg_fps:.1f}", fg=col)
        self.lbl_frame.configure(text=f"кадр {frame_ms:.1f} мс")
        self.lbl_low.configure(text=f"1% low {stats['low1']:.1f}")
        parts = []
        gpu = stats.get("gpu_ms")
        if gpu is not None:
            parts.append(f"GPU {gpu:.1f} мс")
        if stats.get("cpu_ms") is not None:
            parts.append(f"CPU {stats['cpu_ms']:.2f} мс")
        if ram:
            parts.append(f"RAM {ram:.1f} ГБ")
        # задача 5: цвет строки по времени кадра GPU (<16 — хорошо, <33 — средне, иначе плохо)
        info_fg = FG
        if gpu is not None:
            info_fg = GOOD if gpu < 16 else (WARN if gpu < 33 else BAD)
        self.lbl_info.configure(text=" · ".join(parts) if parts else "GPU/CPU/RAM: нет данных", fg=info_fg)
        # задача 8: статистика сессии (мин/средний/макс FPS и её длительность)
        if not self.paused:
            self._sess_update(pid, avg_fps, updated)
        age = max(0.0, now - updated) if updated else 0.0
        self.lbl_status.configure(text=self._pause_prefix() + self._status_text(age, pid))

    # ---------------- сессия/предупреждения (задачи 4/8/13)
    def _pause_prefix(self):
        return "пауза · " if self.paused else ""

    def _sess_update(self, pid, fps, updated):
        if not updated or updated == self._sess_upd:
            return
        self._sess_upd = updated
        if self._sess is None or self._sess_pid != pid:
            self._sess_pid = pid
            self._sess = {"n": 0, "sum": 0.0, "min": None, "max": None, "t0": time.time()}
        s = self._sess
        s["n"] += 1
        s["sum"] += fps
        s["min"] = fps if s["min"] is None else min(s["min"], fps)
        s["max"] = fps if s["max"] is None else max(s["max"], fps)

    def _status_text(self, age, pid):
        base = f"окно {self.live.window} с · {age:.0f} с назад"
        s = self._sess
        if s and s["n"]:
            mm, ss = divmod(max(0, int(time.time() - s["t0"])), 60)
            base += (f" · сессия {mm:02d}:{ss:02d} · avg {s['sum'] / s['n']:.0f}"
                     f" · min {s['min']:.0f} · max {s['max']:.0f}")
        else:
            base += f" · PID {pid}"
        return base

    def _beep_low(self):
        """Звук при низком FPS — только если звук включён и не идёт демо-режим."""
        if not self.sound_on or getattr(self.live, "auto_demo", False):
            return
        now = time.time()
        if now - self._beep_ts < 10:
            return
        self._beep_ts = now
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:  # noqa: BLE001
            pass

    def _draw_graph(self, hist):
        c = self.canvas
        c.delete("all")
        w, h = int(c["width"]), int(c["height"])
        c.create_line(0, h - 1, w, h - 1, fill=LINE)
        if len(hist) < 2:
            c.create_text(w // 2, h // 2, text="график кадра", fill=MUTED, font=self.f_s)
            return
        vals = [m for pair in hist for m in pair]
        ymax = max(40.0, max(vals) * 1.25)
        n = len(hist)
        dx = (w - 4) / max(1, n - 1)

        def y_of(ms):
            return 3 + (h - 6) * (1.0 - ms / ymax)

        # опорная линия 30 FPS (33.3 мс) — пунктир тёмным золотом
        if 33.3 < ymax:
            y30 = y_of(33.3)
            c.create_line(0, y30, w, y30, fill=GOLD_DIM, dash=(2, 3))
        for color, idx in ((RED, 1), (GOLD_LINE, 0)):
            pts = []
            for i, pair in enumerate(hist):
                pts += [2 + i * dx, y_of(pair[idx])]
            if len(pts) >= 4:
                c.create_line(*pts, fill=color, width=1.5 if idx == 0 else 1, smooth=False)
