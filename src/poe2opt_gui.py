#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PoE 2 Optimizer 4 — меню в стиле Path of Exile 2 (RU/EN, авто-подбор профиля, оверлей, замеры).

Только конфиг игры poe2_production_Config.ini и безопасные твики Windows. ToS-safe: без инжекторов,
хуков, чтения/записи памяти игры, модификации её файлов. Оверлей — отдельное topmost-окно.
Запуск:  python poe2opt_gui.py [--page home|profiles|params|bench|backups|settings|donate]
         python poe2opt_gui.py --selftest
"""
import csv
import datetime
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import webbrowser

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import poe2opt as core      # noqa: E402
import hwdetect             # noqa: E402
import poe2ui as ui         # noqa: E402
import overlay as ovl       # noqa: E402
import autotune as atmod    # noqa: E402

try:
    import tweaks           # noqa: E402
except Exception:  # noqa: BLE001
    tweaks = None
try:
    import winsound
except Exception:  # noqa: BLE001
    winsound = None

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
FPS_RESULTS = os.path.join(core.DATA_DIR, "fps_results.md")
SHARP_KEY = ("DISPLAY", "upscale_sharpness")
CLARITY_BASE = "balanced"
NAV = [
    ("home", "nav_home"), ("profiles", "nav_profiles"), ("params", "nav_params"),
    ("bench", "nav_bench"), ("backups", "nav_backups"), ("settings", "nav_settings"), ("donate", "nav_donate"),
]
# «Простой режим» для новичков: эти вкладки прячутся из меню (остаются Главная, Профили, Бэкапы, Настройки, Донат)
SIMPLE_HIDDEN = ("params", "bench")


def _decode(b):
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return b.decode(enc)
        except Exception:  # noqa: BLE001
            continue
    return b.decode("utf-8", "replace")


def _norm_cmp(setting, a, b):
    """Сравнить значения настроек с учётом типа."""
    if a is None or b is None:
        return False
    t = setting.get("type")
    try:
        if t == "float":
            return abs(float(a) - float(b)) < 1e-9
        if t == "int":
            return int(str(a).strip()) == int(str(b).strip())
        if t == "bool":
            return str(a).strip().lower() == str(b).strip().lower()
    except (TypeError, ValueError):
        pass
    return str(a).strip() == str(b).strip()


def _fmt_val(setting, value, lang):
    if value is None:
        return "—"
    if setting.get("type") == "bool":
        return ui.tr(lang, "on") if str(value).lower() == "true" else ui.tr(lang, "off")
    return str(value)


class App(tk.Tk):
    def __init__(self, selftest=False, page=None, demo_overlay=None, lang=None, theme=None, hw_override=None,
                 params_filter=None):
        super().__init__()
        self.selftest = selftest
        self.user = core.load_user_settings()
        self.lang = lang or self.user.get("lang", "ru")
        if self.lang not in ("ru", "en"):
            self.lang = "ru"
        self.theme_name = theme or self.user.get("theme", "gold")
        if self.theme_name not in ui.THEMES:
            self.theme_name = "gold"
        self.T = ui.THEMES[self.theme_name]
        self.sc = max(1.0, min(2.0, self.winfo_fpixels("1i") / 96.0))
        try:
            self.tk.call("tk", "scaling", self.winfo_fpixels("1i") / 72.0)
        except tk.TclError:
            pass
        ui.load_fonts()
        self.title(f"{ui.tr(self.lang, 'app_title')} {core.APP_VERSION}")
        self.configure(bg=self.T["BG"])
        self._set_icon()
        w, h = int(1240 * self.sc), int(830 * self.sc)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{min(w, sw - 40)}x{min(h, sh - 60)}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 3)}")
        self.minsize(int(1000 * self.sc), int(660 * self.sc))
        # ---- состояние
        self.hw = hw_override
        self.hw_q = queue.Queue()
        self.cur = None
        self.cfg_ok = False
        self.cfg_match = (0, 0)
        self.active_profile = None
        self.selected_profile = self.user.get("profile", "auto")
        if self.selected_profile not in list(core.PRESETS) + ["auto"]:
            self.selected_profile = "auto"
        self.clarity = self.user.get("clarity", "balanced")
        if self.clarity not in core.CLARITY_PRESETS and self.clarity != "custom":
            self.clarity = "balanced"
        # Профиль «Турбо 80 FPS» всегда со своей чёткостью (цель 80), иначе «Баланс»
        # перезапишет цель dynamic_resolution_fps на 50.
        if self.selected_profile == "turbo" and self.clarity != "turbo":
            self.clarity = "turbo"
            self.user["clarity"] = "turbo"
        # рендерер: auto (рекомендация по железу/замеру) | DirectX12 | Vulkan | keep (не менять)
        self.renderer_pref = self.user.get("renderer", "auto")
        if self.renderer_pref not in ("auto", "keep") + core.RENDERER_CHOICES:
            self.renderer_pref = "auto"
        self.rec_rend = {}
        # сценарий твиков Windows: turbo (по умолчанию) | carbon (максимум, нужен админ)
        self.tw_scenario = self.user.get("tw_scenario", "turbo")
        if self.tw_scenario not in ("turbo", "carbon"):
            self.tw_scenario = "turbo"
        self._progress_running = False
        self.pending = {}
        self.auto_hw = {}
        self.page = None
        self.pages = {}
        self.nav_buttons = {}
        self.page_title = None
        self.page_sub = None
        self.lbl_game = None
        self.lbl_chip_profile = None
        self.lbl_status = None
        self._progress_job = None
        self._progress_val = None
        self._busy = False
        self.params_filter = params_filter if params_filter in ("changed", "all") else "changed"
        self.bench_secs = 20
        self.bench_q = queue.Queue()
        self.bench_busy = False
        self._bench_mode = "manual"
        self.at = None if selftest else atmod.AutoTune.load()
        self.hist = []
        self.bench_rows = []
        self.tw_q = queue.Queue()
        self.tw_busy = False
        # оверлей/клавиши
        self.live = None
        self.ovl = None
        self._auto_ovl_on = False   # оверлей показан автоматически при старте игры
        self._gpids = []            # кэш PID игры (обновляется в фоне, UI не блокируется)
        self._gpids_busy = False
        self._gpids_ready = False
        self._gpids_q = queue.Queue()
        self._hk = None
        self._hkq = queue.Queue()
        self._apply_q = queue.Queue()
        self._demo_overlay = (os.environ.get("POE2OPT_OVERLAY_DEMO") == "1") if demo_overlay is None else demo_overlay
        self.start_page = page or "home"
        self._build_style()
        self._build_ui()
        self._bind_keys()
        self._reload_config()
        self._reset_pending()
        self._show_page(self.start_page, fade=False)
        self._refresh_chips()
        if not selftest:
            self._init_hotkeys()
            self._poll_hotkeys()
        if self.hw is None:
            self._set_status(ui.tr(self.lang, "status_detecting"), self.T["WARN"])
            threading.Thread(target=self._detect_hw_bg, daemon=True).start()
            self.after(250, self._poll_hw)
        else:
            self._apply_hw(self.hw)
        self._tick_game_status()
        if self._demo_overlay:
            self.after(600, self.toggle_overlay)
        if selftest:
            self.after(300, self.run_selftest)

    # ------------------------------------------------------------ ошибки интерфейса
    def report_callback_exception(self, exc, val, tb):
        """Любая ошибка Tk-колбэка: пишем в errors.log и показываем понятное окно (в exe консоли нет)."""
        txt = "".join(traceback.format_exception(exc, val, tb))
        path = os.path.join(core.DATA_DIR, "errors.log")
        try:
            os.makedirs(core.DATA_DIR, exist_ok=True)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(f"\n=== {datetime.datetime.now():%Y-%m-%d %H:%M:%S} v{core.APP_VERSION} ===\n{txt}")
        except OSError:
            pass
        if self.selftest:
            self._selftest_errors = getattr(self, "_selftest_errors", []) + [txt]
            return
        try:
            messagebox.showwarning(ui.tr(self.lang, "err_title"), ui.tr(self.lang, "err_body", path=path), parent=self)
        except tk.TclError:
            pass
        try:
            self._set_status(ui.tr(self.lang, "err_title"), self.T["BAD"])
        except tk.TclError:
            pass

    # ------------------------------------------------------------ окно/стиль
    def _set_icon(self):
        ico = core.resource_path("assets", "icon.ico")
        try:
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except tk.TclError:
            pass

    def _build_style(self):
        T = self.T
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        body = ui.font("body", 10)
        st.configure("TCombobox", fieldbackground=T["PANEL2"], background=T["PANEL2"], foreground=T["FG"],
                     arrowcolor=T["ACCENT"], bordercolor=T["LINE2"], lightcolor=T["LINE2"], darkcolor=T["LINE2"],
                     selectbackground=T["SEL"], selectforeground=T["FG"], padding=4, arrowsize=14)
        st.map("TCombobox", fieldbackground=[("readonly", T["PANEL2"]), ("disabled", T["PANEL"])],
               foreground=[("disabled", T["MUTED"])], bordercolor=[("focus", T["ACCENT"])],
               selectbackground=[("readonly", T["SEL"])], selectforeground=[("readonly", T["FG"])])
        st.configure("TEntry", fieldbackground=T["PANEL2"], foreground=T["FG"], insertcolor=T["FG"],
                     bordercolor=T["LINE2"], lightcolor=T["LINE2"], darkcolor=T["LINE2"], padding=4)
        st.map("TEntry", bordercolor=[("focus", T["ACCENT"])])
        st.configure("Treeview", background=T["PANEL"], fieldbackground=T["PANEL"], foreground=T["FG"],
                     bordercolor=T["LINE"], rowheight=int(26 * self.sc), font=body, borderwidth=0)
        st.configure("Treeview.Heading", background=T["PANEL2"], foreground=T["ACCENT"], relief="flat",
                     font=ui.font("body", 9, bold=True), padding=(4, 4))
        st.map("Treeview.Heading", background=[("active", T["PANEL3"])])
        st.map("Treeview", background=[("selected", T["SEL"])], foreground=[("selected", T["ACCENT_HI"])])
        st.configure("Vertical.TScrollbar", background=T["PANEL2"], troughcolor=T["BG"], bordercolor=T["BG"],
                     arrowcolor=T["ACCENT"], darkcolor=T["PANEL2"], lightcolor=T["PANEL2"], gripcount=0)
        st.map("Vertical.TScrollbar", background=[("active", T["PANEL3"])])
        st.configure("TRadiobutton", background=T["PANEL"], foreground=T["FG"], font=body,
                     indicatorcolor=T["PANEL2"], focuscolor=T["ACCENT"])
        st.map("TRadiobutton", background=[("active", T["PANEL"])], foreground=[("selected", T["ACCENT_HI"])],
               indicatorcolor=[("selected", T["ACCENT"])])
        st.configure("TScale", background=T["PANEL"], troughcolor=T["PANEL3"], bordercolor=T["LINE2"],
                     lightcolor=T["ACCENT"], darkcolor=T["ACCENT"])
        self.option_add("*TCombobox*Listbox.background", T["PANEL2"])
        self.option_add("*TCombobox*Listbox.foreground", T["FG"])
        self.option_add("*TCombobox*Listbox.selectBackground", T["SEL"])
        self.option_add("*TCombobox*Listbox.selectForeground", T["ACCENT_HI"])
        self.option_add("*TCombobox*Listbox.font", body)

    def _build_ui(self):
        T = self.T
        for w in self.winfo_children():
            w.destroy()
        self.T = T
        # -------- боковая панель
        side = tk.Frame(self, bg=T["PANEL"], width=int(218 * self.sc))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(self, bg=T["LINE"], width=1).pack(side="left", fill="y")
        logo = tk.Frame(side, bg=T["PANEL"])
        logo.pack(fill="x", padx=14, pady=(16, 4))
        self._logo_img = None
        try:
            png = core.resource_path("assets", "icon.png")
            if os.path.exists(png):
                im = tk.PhotoImage(file=png)
                factor = max(1, int(round(im.width() / (46 * self.sc))))
                self._logo_img = im.subsample(factor, factor) if factor > 1 else im
                tk.Label(logo, image=self._logo_img, bg=T["PANEL"]).pack(side="left", padx=(0, 8))
        except tk.TclError:
            self._logo_img = None
        lt = tk.Frame(logo, bg=T["PANEL"])
        lt.pack(side="left", fill="x")
        tk.Label(lt, text="POE 2", bg=T["PANEL"], fg=T["ACCENT"], font=ui.font("head", 17, bold=True)).pack(anchor="w")
        tk.Label(lt, text="OPTIMIZER", bg=T["PANEL"], fg=T["FG"], font=ui.font("head", 12, bold=True)).pack(anchor="w")
        tk.Label(side, text=ui.tr(self.lang, "app_tag"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 8),
                 wraplength=int(190 * self.sc), justify="left").pack(fill="x", padx=14, pady=(2, 8))
        tk.Frame(side, bg=T["LINE"], height=1).pack(fill="x", padx=12, pady=(0, 8))
        self.nav_buttons = {}
        for key, sk in NAV:
            if key in SIMPLE_HIDDEN and self._simple_mode():
                continue
            nb = ui.NavButton(side, ui.tr(self.lang, sk), lambda k=key: self._show_page(k), T)
            nb.pack(fill="x", padx=0, pady=1)
            self.nav_buttons[key] = nb
        foot = tk.Frame(side, bg=T["PANEL"])
        foot.pack(side="bottom", fill="x", padx=14, pady=12)
        tk.Label(foot, text=f"v{core.APP_VERSION} · MIT", bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 8)).pack(anchor="w")
        tk.Label(foot, text=ui.tr(self.lang, "footer_keys"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 8),
                 wraplength=int(190 * self.sc), justify="left").pack(anchor="w", pady=(2, 0))
        # -------- правая часть
        main = tk.Frame(self, bg=T["BG"])
        main.pack(side="left", fill="both", expand=True)
        top = tk.Frame(main, bg=T["BG"], height=int(78 * self.sc))
        top.pack(fill="x")
        top.pack_propagate(False)
        tt = tk.Frame(top, bg=T["BG"])
        tt.pack(side="left", padx=(26, 0), pady=(6, 0))
        self.page_title = tk.Label(tt, text="", bg=T["BG"], fg=T["ACCENT"], font=ui.font("head", 20, bold=True))
        self.page_title.pack(anchor="w")
        self.page_sub = tk.Label(tt, text="", bg=T["BG"], fg=T["MUTED"], font=ui.font("body", 9))
        self.page_sub.pack(anchor="w")
        chips = tk.Frame(top, bg=T["BG"])
        chips.pack(side="right", padx=(0, 20), pady=(16, 0))
        self.lbl_chip_profile = tk.Label(chips, text="", bg=T["PANEL2"], fg=T["ACCENT"], font=ui.font("body", 9, bold=True),
                                         padx=10, pady=4)
        self.lbl_chip_profile.pack(side="right", padx=(8, 0))
        self.lbl_game = tk.Label(chips, text="", bg=T["PANEL2"], fg=T["MUTED"], font=ui.font("body", 9), padx=10, pady=4)
        self.lbl_game.pack(side="right")
        self._ornament = tk.Canvas(main, height=3, bg=T["BG"], highlightthickness=0, bd=0)
        self._ornament.pack(fill="x", padx=22)
        self._ornament.bind("<Configure>", self._draw_ornament)
        self.content = tk.Frame(main, bg=T["BG"])
        self.content.pack(fill="both", expand=True)
        # -------- статус-бар
        status = tk.Frame(main, bg=T["PANEL"], height=int(32 * self.sc))
        status.pack(fill="x", side="bottom")
        status.pack_propagate(False)
        tk.Frame(main, bg=T["LINE"], height=1).pack(fill="x", side="bottom")
        self.lbl_status = tk.Label(status, text="", bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w")
        self.lbl_status.pack(side="left", padx=14)
        self.prog = tk.Canvas(status, width=int(170 * self.sc), height=10, bg=T["PANEL"], highlightthickness=0, bd=0)
        self.prog.pack(side="right", padx=14)
        self._prog_frac = None
        self._prog_phase = 0

    def _draw_ornament(self, ev=None):
        c = self._ornament
        c.delete("all")
        w = c.winfo_width()
        T = self.T
        c.create_line(0, 1, w, 1, fill=T["LINE"])
        c.create_line(0, 1, int(w * 0.35), 1, fill=T["ACCENT"])
        c.create_polygon(6, 1, 10, 5, 14, 1, 10, -3, fill=T["ACCENT"])

    def _bind_keys(self):
        self.bind("<F5>", lambda e: self._reload_everything())
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------ статус/прогресс/звук
    def _set_status(self, text, color=None):
        try:
            if self.lbl_status is not None and self.lbl_status.winfo_exists():
                self.lbl_status.configure(text=text, fg=color or self.T["MUTED"])
        except tk.TclError:
            pass

    def _sound(self, kind="click"):
        if self.selftest or not self.user.get("sound", True) or winsound is None:
            return
        try:
            if kind == "ok":
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            elif kind == "err":
                winsound.MessageBeep(winsound.MB_ICONHAND)
            else:
                winsound.MessageBeep(winsound.MB_OK)
        except Exception:  # noqa: BLE001
            pass

    def _progress_start(self, frac=None):
        """frac=None — бегущий сегмент; frac=0..1 — детерминированный прогресс."""
        self._prog_frac = frac
        self._prog_phase = 0
        self._progress_running = True
        if self._progress_job is None:
            self._progress_tick()

    def _progress_set(self, frac):
        self._prog_frac = max(0.0, min(1.0, frac))

    def _progress_stop(self):
        self._progress_running = False
        self._prog_frac = None
        if self._progress_job is not None:
            try:
                self.after_cancel(self._progress_job)
            except tk.TclError:
                pass
        self._progress_job = None
        try:
            self.prog.delete("all")
        except tk.TclError:
            pass

    def _progress_tick(self):
        self._progress_job = None
        if not self._progress_running:
            return
        try:
            c = self.prog
            c.delete("all")
            w, h = int(c.cget("width")), int(c.cget("height"))
            T = self.T
            c.create_rectangle(0, 0, w, h, fill=T["PANEL2"], outline=T["LINE"])
            if self._prog_frac is not None:
                fw = int(w * self._prog_frac)
                if fw > 1:
                    c.create_rectangle(1, 1, fw, h - 1, fill=T["ACCENT"], outline="")
            else:
                seg = int(w * 0.28)
                x = int((self._prog_phase % 100) / 100.0 * (w + seg)) - seg
                x0, x1 = max(1, x), min(w - 1, x + seg)
                if x1 > x0:
                    c.create_rectangle(x0, 1, x1, h - 1, fill=T["ACCENT"], outline="")
                self._prog_phase += 7
            self._progress_job = self.after(33, self._progress_tick)
        except tk.TclError:
            pass

    # ------------------------------------------------------------ данные
    def _reload_config(self):
        self.cfg_ok = os.path.exists(core.CONFIG_PATH)
        if self.cfg_ok:
            try:
                lines = core.read_lines()
                self.cur = core.parse_ini(lines)
                self.active_profile, m, t = core.detect_profile(self.cur)
                self.cfg_match = (m, t)
            except Exception:  # noqa: BLE001
                self.cfg_ok = False
                self.cur = None
        else:
            self.cur = None
            self.active_profile = None
            self.cfg_match = (0, 0)

    def _eff_profile(self):
        if self.selected_profile == "auto":
            if self.hw is not None:
                return self._auto_rec()[0]
            return "balanced"
        return self.selected_profile

    def _auto_rec(self):
        """(profile, reason, rule) для текущего железа (кэш по hw)."""
        if self.hw is None:
            return "balanced", "", ""
        key = (self.hw.get("gpu") or {}).get("name"), (self.hw.get("monitor") or {}).get("pixels"), self.lang
        if self.auto_hw.get("key") != key:
            p, r, rid = hwdetect.recommend_profile(self.hw, self.lang)
            self.auto_hw = {"key": key, "profile": p, "reason": r, "rule": rid}
        return self.auto_hw["profile"], self.auto_hw["reason"], self.auto_hw["rule"]

    def _rec_renderer(self):
        """(renderer, reason) — рекомендация рендерера для текущего железа (кэш по hw)."""
        if self.hw is None:
            return "DirectX12", ""
        key = (self.hw.get("gpu") or {}).get("name"), self.lang
        if self.rec_rend.get("key") != key:
            r, why = hwdetect.recommend_renderer(self.hw, self.lang)
            self.rec_rend = {"key": key, "renderer": r, "reason": why or ""}
        return self.rec_rend["renderer"], self.rec_rend["reason"]

    def _renderer_pending(self):
        """Какой рендерер попадёт в pending (None — не трогаем)."""
        if self.renderer_pref == "keep":
            return None
        if self.renderer_pref == "auto":
            if self.hw is None:
                return None
            return self._rec_renderer()[0]
        return self.renderer_pref if self.renderer_pref in core.RENDERER_CHOICES else None

    def _set_renderer(self, pref):
        self.renderer_pref = pref
        self.user["renderer"] = pref
        core.save_user_settings(self.user)
        self._reset_pending()
        self._refresh_current()
        self._sound("click")

    def _sharp_value(self):
        try:
            return float(self.user.get("sharpness", core.CLARITY_PRESETS.get(self.clarity, {}).get("values", {}).get("DISPLAY.upscale_sharpness", "0.4")))
        except (TypeError, ValueError):
            return 0.4

    def _reset_pending(self, keep_edits=False):
        eff = self._eff_profile()
        base = self.clarity if self.clarity in core.CLARITY_PRESETS else CLARITY_BASE
        vals = {(s, k): v for s, k, v in core.profile_values(eff, base)}
        if self.clarity not in core.CLARITY_PRESETS:  # своя резкость
            vals[SHARP_KEY] = ("%g" % round(float(self._sharp_value()), 2))
        rv = self._renderer_pending()
        if rv:
            vals[("DISPLAY", "renderer_type")] = rv
        self.pending = vals
        self._invalidate_pages()

    def _diff_pending(self):
        """[(setting, cur_val, new_val)] — только отличающиеся от конфига."""
        out = []
        if not self.cur:
            return out
        for (sec, key), val in self.pending.items():
            s = core.SETTINGS_BY_KEY.get((sec, key))
            if not s or (sec, key) not in self.cur:
                continue
            if not _norm_cmp(s, self.cur[(sec, key)], val):
                out.append((s, self.cur[(sec, key)], val))
        return out

    def _refresh_chips(self):
        try:
            if self.lbl_chip_profile is not None:
                prof = self.active_profile
                if prof:
                    txt = f"{ui.tr(self.lang, 'profile')}: {core.PROFILES_DATA['profiles'][prof]['title'].get(self.lang, prof)}"
                elif self.cfg_ok:
                    txt = f"{ui.tr(self.lang, 'profile')}: {ui.tr(self.lang, 'profile_custom')}"
                else:
                    txt = ui.tr(self.lang, "profile")
                self.lbl_chip_profile.configure(text=txt)
            if self.lbl_game is not None:
                pids = self._gpids
                if pids:
                    self.lbl_game.configure(text=ui.tr(self.lang, "game_running", pid=pids[0]), fg=self.T["GOOD"])
                else:
                    self.lbl_game.configure(text=ui.tr(self.lang, "game_stopped"), fg=self.T["MUTED"])
        except tk.TclError:
            pass

    def _invalidate_pages(self):
        self.pages = {}

    def _refresh_current(self):
        if self.page:
            self._show_page(self.page, fade=False, force=True)

    def _simple_mode(self):
        """Простой режим для новичков: «Параметры» и «Замеры» скрыты (флаг simple_mode в user_settings)."""
        return bool(self.user.get("simple_mode", False))

    def _toggle_simple(self):
        self.user["simple_mode"] = not self._simple_mode()
        core.save_user_settings(self.user)
        self._rebuild_ui()
        self._sound("click")

    def _set_hotkey(self, key, value):
        """Смена комбинации оверлея/окна в настройках (задача 3)."""
        if self.user.get(key) == value:
            return
        self.user[key] = value
        core.save_user_settings(self.user)
        self._rebind_hotkeys()
        self._set_status(ui.tr(self.lang, "hk_set", combo=value), self.T["GOOD"])

    def _set_warn_fps(self, text, opts):
        """Порог предупреждения о низком FPS: 0 — выкл., 30/45/60 (задача 4)."""
        vals = [0, 30, 45, 60]
        try:
            v = vals[opts.index(text)]
        except ValueError:
            return
        if int(float(self.user.get("warn_below_fps", 0) or 0)) == v:
            return
        self.user["warn_below_fps"] = v
        core.save_user_settings(self.user)
        if self.ovl is not None:
            self.ovl.warn_fps = float(v)
        val = ui.tr(self.lang, "off") if v == 0 else f"{v} FPS"
        self._set_status(ui.tr(self.lang, "warn_fps_set", fps=val), self.T["GOOD"])

    def _show_page(self, name, fade=True, force=False):
        if name not in dict(NAV) or (self.nav_buttons and name not in self.nav_buttons):
            name = "home"
        if self.page == name and not force and name in self.pages:
            return
        self.page = name
        for k, nb in self.nav_buttons.items():
            nb.set_active(k == name)
        self.page_title.configure(text=ui.tr(self.lang, f"p_{name}"))
        self.page_sub.configure(text=ui.tr(self.lang, f"p_{name}_sub"))
        if force or name not in self.pages:
            # старые страницы уничтожаются вместе с содержимым — кэш тоже сбрасываем,
            # иначе ссылки в self.pages указывают на удалённые окна (TclError → пустая страница)
            for w in self.content.winfo_children():
                w.destroy()
            self.pages = {}
            builder = getattr(self, f"_build_{name}")
            frame = tk.Frame(self.content, bg=self.T["BG"])
            builder(frame)
            self.pages[name] = frame
        else:
            for w in self.content.winfo_children():
                if w is not self.pages.get(name):
                    w.pack_forget()
        self.pages[name].pack(fill="both", expand=True, padx=24, pady=(8, 10))
        if fade and not self.selftest:
            self._fade_in()

    def _fade_in(self):
        seq = [0.86, 0.92, 0.97, 1.0]
        def step(i=0):
            try:
                self.attributes("-alpha", seq[i])
                if i + 1 < len(seq):
                    self.after(24, lambda: step(i + 1))
            except tk.TclError:
                pass
        step()

    # ------------------------------------------------------------ железо
    def _detect_hw_bg(self):
        try:
            hw = hwdetect.detect_hardware()
        except Exception as e:  # noqa: BLE001
            hw = {"error": str(e)}
        self.hw_q.put(hw)

    def _poll_hw(self):
        try:
            hw = self.hw_q.get_nowait()
        except queue.Empty:
            if self.hw is None:
                self.after(250, self._poll_hw)
            return
        self._apply_hw(hw)

    def _apply_hw(self, hw):
        self.hw = hw
        core.GAME_EXE = hw.get("game_exe", "") or ""
        self._reload_config()
        self._reset_pending()
        self._refresh_chips()
        self._refresh_current()
        self._set_status(ui.tr(self.lang, "status_ready"), self.T["GOOD"])

    def _reload_everything(self):
        self._reload_config()
        self._reset_pending()
        self._refresh_chips()
        self._refresh_current()
        self._set_status(ui.tr(self.lang, "status_ready"), self.T["GOOD"])

    # ------------------------------------------------------------ ГЛАВНАЯ
    def _status_value(self, key):
        """Текст значения для строки статуса (key: game, gpu, cpu, ram, os, mon, cfg, profile)."""
        lang, hw = self.lang, self.hw
        if key == "game":
            if hw is None:
                return ui.tr(lang, "not_detected"), self.T["MUTED"]
            exe = hw.get("game_exe") or ""
            if exe:
                return exe, self.T["FG"]
            return ui.tr(lang, "not_found_hint"), self.T["WARN"]
        if hw is None:
            return ui.tr(lang, "not_detected"), self.T["MUTED"]
        if key == "gpu":
            g = hw.get("gpu")
            if not g:
                return ui.tr(lang, "not_found"), self.T["WARN"]
            parts = [g["name"]]
            if g.get("vram_mb"):
                parts.append(f"{g['vram_mb']} {ui.tr(lang, 'vram')}")
            if g.get("driver"):
                parts.append(f"{ui.tr(lang, 'driver')} {g['driver']}" + (f" ({g['driver_date']})" if g.get("driver_date") else ""))
            return " · ".join(parts), self.T["FG"]
        if key == "cpu":
            c = hw.get("cpu") or {}
            return f"{c.get('name', '—')} · {c.get('cores', '?')} / {c.get('threads', '?')}", self.T["FG"]
        if key == "ram":
            return f"{hw.get('ram_gb', 0):.1f} GB".replace(".", ","), self.T["FG"]
        if key == "os":
            return hw.get("os", "—"), self.T["FG"]
        if key == "mon":
            m = hw.get("monitor") or {}
            if not m.get("width"):
                return "—", self.T["MUTED"]
            s = f"{m['width']}×{m['height']}"
            if m.get("hz"):
                s += f" @ {m['hz']} {ui.tr(lang, 'hz')}"
            return s, self.T["FG"]
        if key == "cfg":
            if self.cfg_ok:
                return f"{core.CONFIG_PATH}  ({ui.tr(lang, 'cfg_ok', n=len(self.cur or {}))})", self.T["FG"]
            return f"{core.CONFIG_PATH}  — {ui.tr(lang, 'cfg_missing_hint')}", self.T["WARN"]
        if key == "profile":
            if self.active_profile:
                return core.PROFILES_DATA["profiles"][self.active_profile]["title"].get(lang, self.active_profile), self.T["GOOD"]
            if self.cfg_ok:
                return f"{ui.tr(lang, 'profile_custom')} ({self.cfg_match[0]}/{self.cfg_match[1]})", self.T["MUTED"]
            return "—", self.T["MUTED"]
        return "—", self.T["MUTED"]

    def _build_home(self, f):
        T, lang = self.T, self.lang
        f.columnconfigure(0, weight=3, uniform="home")
        f.columnconfigure(1, weight=2, uniform="home")
        f.rowconfigure(0, weight=1)
        left = tk.Frame(f, bg=T["BG"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right = tk.Frame(f, bg=T["BG"])
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        # ---- статус
        outer, inner = ui.card(left, T)
        outer.pack(fill="x")
        ui.section(inner, ui.tr(lang, "p_home"), T, ui.tr(lang, "p_home_sub")).pack(fill="x", padx=14, pady=(12, 6))
        grid = tk.Frame(inner, bg=T["PANEL"])
        grid.pack(fill="x", padx=14, pady=(0, 12))
        grid.columnconfigure(1, weight=1)
        self.home_status_lbls = {}
        for i, key in enumerate(("game", "gpu", "cpu", "ram", "os", "mon", "cfg", "profile")):
            tk.Label(grid, text=ui.tr(lang, f"st_{key}"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9),
                     anchor="nw", width=15).grid(row=i, column=0, sticky="nw", pady=3)
            txt, color = self._status_value(key)
            lbl = tk.Label(grid, text=txt, bg=T["PANEL"], fg=color, font=ui.font("body", 10, bold=(key == "profile")),
                           anchor="w", justify="left", wraplength=int(380 * self.sc))
            lbl.grid(row=i, column=1, sticky="w", pady=3)
            ui.autowrap(lbl, pad=4)
            self.home_status_lbls[key] = lbl
        if self.hw is None:
            self.after(200, self._tick_home_status)
        # ---- большие кнопки
        btns = tk.Frame(left, bg=T["BG"])
        btns.pack(fill="x", pady=(14, 4))
        ui.OrnateButton(btns, ui.tr(lang, "btn_optimize"), self._do_apply, kind="primary",
                        width=int(236 * self.sc), height=int(62 * self.sc), font_spec=ui.font("head", 15, bold=True)).pack(side="left")
        ui.OrnateButton(btns, ui.tr(lang, "btn_rollback"), self._do_rollback, kind="secondary",
                        width=int(150 * self.sc), height=int(62 * self.sc), font_spec=ui.font("body", 10, bold=True)).pack(side="left", padx=(8, 0))
        ui.OrnateButton(btns, ui.tr(lang, "btn_verify"), self._do_verify, kind="secondary",
                        width=int(150 * self.sc), height=int(62 * self.sc), font_spec=ui.font("body", 10, bold=True)).pack(side="left", padx=(8, 0))
        self.lbl_home_warn = tk.Label(left, text="", bg=T["BG"], fg=T["WARN"], font=ui.font("body", 9), anchor="w", justify="left")
        self.lbl_home_warn.pack(fill="x", pady=(4, 0))
        ui.autowrap(self.lbl_home_warn, pad=4)
        # ---- рекомендация
        outer2, rec = ui.card(left, T)
        outer2.pack(fill="x", pady=(12, 0))
        ui.section(rec, ui.tr(lang, "rec_title"), T).pack(fill="x", padx=14, pady=(12, 4))
        eff = self._eff_profile()
        ptitle = core.PROFILES_DATA["profiles"][eff]["title"].get(lang, eff)
        line1 = tk.Frame(rec, bg=T["PANEL"])
        line1.pack(fill="x", padx=14, pady=(2, 2))
        tk.Label(line1, text=ptitle, bg=T["PANEL"], fg=T["ACCENT_HI"], font=ui.font("head", 15, bold=True)).pack(side="left")
        if self.selected_profile == "auto":
            _, reason, _ = self._auto_rec()
        else:
            reason = core.PROFILES_DATA["profiles"][eff].get("clarity", {}).get(lang, "")
        cl_txt = core.CLARITY_PRESETS.get(self.clarity, {}).get("title", {}).get(lang, ui.tr(lang, "clarity_custom"))
        tk.Label(line1, text=f"   {ui.tr(lang, 'rec_clarity')}: {cl_txt}", bg=T["PANEL"], fg=T["MUTED"],
                 font=ui.font("body", 10)).pack(side="left", padx=(8, 0))
        rtxt, rcol = self._renderer_line()
        ui.autowrap(tk.Label(rec, text=rtxt, bg=T["PANEL"], fg=rcol, font=ui.font("body", 10, bold=True), anchor="w",
                             justify="left", wraplength=int(380 * self.sc)), pad=30).pack(fill="x", padx=14, pady=(0, 2))
        if reason:
            ui.autowrap(tk.Label(rec, text=reason, bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), anchor="w",
                                 justify="left", wraplength=int(380 * self.sc)), pad=30).pack(fill="x", padx=14, pady=(0, 4))
        diff = self._diff_pending()
        if not self.cur:
            dtxt = ui.tr(lang, "cfg_missing_hint")
            dcol = T["WARN"]
        elif diff:
            dtxt = ui.tr(lang, "rec_will_change", n=len(diff))
            if len(diff) <= 3:  # мало изменений — сразу показываем, какие именно (что: было → станет)
                names = []
                for s, a, b in diff:
                    lbl = s.get("label_en") if lang == "en" else s.get("label")
                    names.append(f"{lbl}: {_fmt_val(s, a, lang)} → {_fmt_val(s, b, lang)}")
                dtxt += " — " + "; ".join(names)
            dcol = T["GOOD"]
        else:
            dtxt = ui.tr(lang, "rec_nothing")
            dcol = T["MUTED"]
        ui.autowrap(tk.Label(rec, text=dtxt, bg=T["PANEL"], fg=dcol, font=ui.font("body", 10, bold=True), anchor="w",
                             justify="left", wraplength=int(380 * self.sc)), pad=30).pack(fill="x", padx=14, pady=(2, 10))
        # ---- правая колонка
        outer3, qa = ui.card(right, T)
        outer3.pack(fill="x")
        qa_in = tk.Frame(qa, bg=T["PANEL"])
        qa_in.pack(fill="x", padx=16, pady=14)
        try:
            png = core.resource_path("assets", "icon.png")
            if os.path.exists(png):
                im = tk.PhotoImage(file=png)
                factor = max(1, int(round(im.width() / (150 * self.sc))))
                self._home_logo = im.subsample(factor, factor) if factor > 1 else im
                tk.Label(qa_in, image=self._home_logo, bg=T["PANEL"]).pack(pady=(0, 6))
        except tk.TclError:
            pass
        bw = int(260 * self.sc)
        ui.OrnateButton(qa_in, "◈  " + ui.tr(lang, "btn_open_overlay"), self.toggle_overlay, kind="secondary",
                        width=bw, height=40).pack(pady=4)
        if not self._simple_mode():
            ui.OrnateButton(qa_in, ui.tr(lang, "btn_tests"), lambda: self._show_page("bench"), kind="secondary",
                            width=bw, height=40).pack(pady=4)
        ui.OrnateButton(qa_in, ui.tr(lang, "bench_launch"), self._launch_game, kind="secondary",
                        width=bw, height=40).pack(pady=4)
        ui.OrnateButton(qa_in, ui.tr(lang, "nav_backups"), lambda: self._show_page("backups"), kind="ghost",
                        width=bw, height=40).pack(pady=4)
        tk.Label(qa_in, text=ui.tr(lang, "footer_keys"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 8)).pack(pady=(8, 0))
        # ---- «Как пользоваться»: коротко для тех, кто вообще не разбирается
        outer4, how = ui.card(right, T)
        outer4.pack(fill="x", pady=(12, 0))
        ui.section(how, ui.tr(lang, "howto_title"), T).pack(fill="x", padx=14, pady=(10, 2))
        for _i in (1, 2, 3):
            ui.autowrap(tk.Label(how, text=ui.tr(lang, f"howto_{_i}"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 9),
                                 anchor="w", justify="left", wraplength=int(300 * self.sc)),
                        pad=36).pack(fill="x", padx=14, pady=(0, 4))
        ui.autowrap(tk.Label(how, text=ui.tr(lang, "howto_note"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 8),
                             anchor="w", justify="left"), pad=36).pack(fill="x", padx=14, pady=(2, 10))

    def _tick_home_status(self):
        """Пока железо определяется — обновлять строки статуса на главной (если страница открыта)."""
        try:
            if self.page == "home" and getattr(self, "home_status_lbls", None):
                for key, lbl in self.home_status_lbls.items():
                    if lbl.winfo_exists():
                        txt, color = self._status_value(key)
                        lbl.configure(text=txt, fg=color)
            if self.hw is None:
                self.after(350, self._tick_home_status)
        except tk.TclError:
            pass

    # ------------------------------------------------------------ ПРОФИЛИ
    def _renderer_line(self):
        """Текст строки «Рендерер (API): …» и цвет для главной."""
        T, lang = self.T, self.lang
        cur = (self.cur or {}).get(("DISPLAY", "renderer_type"))
        head = ui.tr(lang, "rec_renderer")
        if self.renderer_pref == "keep":
            return f"{head}: {cur or '—'} ({ui.tr(lang, 'rec_renderer_keep')})", T["MUTED"]
        rv = self._renderer_pending()
        if not rv:
            return f"{head}: {ui.tr(lang, 'not_detected')}", T["MUTED"]
        if self.renderer_pref == "auto":
            tail = ui.tr(lang, "rec_renderer_rec")
        else:
            rec, _ = self._rec_renderer()
            tail = ui.tr(lang, "rec_renderer_manual") + (f"; {ui.tr(lang, 'rec_renderer_advice', r=rec)}" if rec != rv else "")
        col = T["ACCENT_HI"] if cur and cur != rv else T["MUTED"]
        return f"{head}: {rv} — {tail}", col

    def _what_changes_text(self, key):
        """Короткая сводка: что изменится относительно текущего конфига (топ-6 параметров)."""
        lang = self.lang
        eff = self._eff_profile() if key == "auto" else key
        base = self.clarity if self.clarity in core.CLARITY_PRESETS else CLARITY_BASE
        vals = {(s, k): v for s, k, v in core.profile_values(eff, base)}
        if key == "auto" and self.hw is None:
            return ui.tr(lang, "not_detected")
        if not self.cur:
            return core.PROFILES_DATA["profiles"][eff]["desc"].get(lang, "")
        ch = []
        for (sec, k), s in core.SETTINGS_BY_KEY.items():
            if (sec, k) in vals and (sec, k) in self.cur and not _norm_cmp(s, self.cur[(sec, k)], vals[(sec, k)]):
                ch.append((s["impact"], core.label_of(s, lang), _fmt_val(s, self.cur[(sec, k)], lang), _fmt_val(s, vals[(sec, k)], lang)))
        if not ch:
            return ui.tr(lang, "rec_nothing")
        ch.sort(key=lambda x: ui.core.IMPACT_ORDER.get(x[0], 9))
        parts = [f"{n}: {o}→{v}" for _, n, o, v in ch[:6]]
        more = f" … +{len(ch) - 6}" if len(ch) > 6 else ""
        return f"{ui.tr(lang, 'rec_will_change', n=len(ch))}: " + "; ".join(parts) + more

    def _profile_card(self, parent, key, title, desc, clarity_line):
        T, lang = self.T, self.lang
        sel = self.selected_profile == key
        outer = tk.Frame(parent, bg=T["ACCENT"] if sel else T["LINE"], padx=1, pady=1, cursor="hand2")
        inner = tk.Frame(outer, bg=T["SEL"] if sel else T["PANEL"])
        inner.pack(fill="both", expand=True)
        top = tk.Frame(inner, bg=inner.cget("bg"))
        top.pack(fill="x", padx=14, pady=(10, 0))
        tk.Label(top, text=title, bg=inner.cget("bg"), fg=T["ACCENT_HI"] if sel else T["FG"],
                 font=ui.font("head", 14, bold=True)).pack(side="left")
        if sel:
            tk.Label(top, text="◆ " + ui.tr(lang, "selected"), bg=inner.cget("bg"), fg=T["ACCENT"],
                     font=ui.font("body", 9, bold=True)).pack(side="right")
        ui.autowrap(tk.Label(inner, text=desc, bg=inner.cget("bg"), fg=T["FG"], font=ui.font("body", 10), anchor="w",
                             justify="left", wraplength=int(500 * self.sc)), pad=30).pack(fill="x", padx=14, pady=(4, 0))
        ui.autowrap(tk.Label(inner, text=clarity_line, bg=inner.cget("bg"), fg=T["MUTED"], font=ui.font("body", 9),
                             anchor="w", justify="left", wraplength=int(500 * self.sc)), pad=30).pack(fill="x", padx=14, pady=(3, 0))
        ui.autowrap(tk.Label(inner, text=self._what_changes_text(key), bg=inner.cget("bg"),
                             fg=T["ACCENT"] if sel else T["MUTED"], font=ui.font("body", 9), anchor="w", justify="left",
                             wraplength=int(500 * self.sc)), pad=30).pack(fill="x", padx=14, pady=(3, 10))
        def click(_e=None):
            if self.selected_profile != key:
                self.selected_profile = key
                self.user["profile"] = key
                # Профиль «Турбо 80 FPS» требует своей чёткости (цель 80), иначе «Баланс»
                # перезапишет цель на 50; при уходе с «Турбо» возвращаем обычную чёткость.
                if key == "turbo" and self.clarity != "turbo":
                    self.clarity = "turbo"
                    self.user["clarity"] = "turbo"
                elif key != "turbo" and self.clarity == "turbo":
                    self.clarity = "balanced"
                    self.user["clarity"] = "balanced"
                core.save_user_settings(self.user)
                self._reset_pending()
                self._sound("click")
        def bind_all(w):
            w.bind("<Button-1>", click)
            for c in w.winfo_children():
                bind_all(c)
        bind_all(outer)
        return outer

    def _build_profiles(self, f):
        T, lang = self.T, self.lang
        sf = ui.ScrollFrame(f, T)
        sf.pack(fill="both", expand=True)
        p = sf.inner
        # Авто
        if self.hw is not None:
            ap, ar, _ = self._auto_rec()
            auto_what = ui.tr(lang, "profiles_auto_what", profile=core.PROFILES_DATA["profiles"][ap]["title"].get(lang, ap), reason=ar or "")
        else:
            auto_what = ui.tr(lang, "not_detected")
        self._profile_card(p, "auto", "✦ " + ui.tr(lang, "rec_auto"), ui.tr(lang, "profiles_auto_desc"), auto_what).pack(fill="x", pady=4)
        for key in core.PROFILE_ORDER:
            prof = core.PROFILES_DATA["profiles"][key]
            self._profile_card(p, key, prof["title"].get(lang, key), prof["desc"].get(lang, ""),
                               prof.get("clarity", {}).get(lang, "")).pack(fill="x", pady=4)
        # Чёткость
        outer, inner = ui.card(p, T)
        outer.pack(fill="x", pady=(12, 4))
        ui.section(inner, ui.tr(lang, "clarity_title"), T).pack(fill="x", padx=14, pady=(10, 4))
        row = tk.Frame(inner, bg=T["PANEL"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        for ckey in sorted(core.CLARITY_PRESETS, key=lambda k: core.CLARITY_PRESETS[k].get("order", 9)):
            cp = core.CLARITY_PRESETS[ckey]
            active = self.clarity == ckey
            ui.OrnateButton(row, cp["title"].get(lang, ckey), lambda k=ckey: self._set_clarity(k),
                            kind="primary" if active else "secondary", width=int(140 * self.sc), height=38).pack(side="left", padx=(0, 8))
        tk.Label(row, text=(ui.tr(lang, "clarity_custom") if self.clarity not in core.CLARITY_PRESETS else ""),
                 bg=T["PANEL"], fg=T["ACCENT"], font=ui.font("body", 9, bold=True)).pack(side="left", padx=(4, 0))
        for ckey in sorted(core.CLARITY_PRESETS, key=lambda k: core.CLARITY_PRESETS[k].get("order", 9)):
            cp = core.CLARITY_PRESETS[ckey]
            tk.Label(inner, text=f"{cp['title'].get(lang, ckey)}: {cp['desc'].get(lang, '')}", bg=T["PANEL"], fg=T["MUTED"],
                     font=ui.font("body", 9), anchor="w", justify="left", wraplength=int(860 * self.sc)).pack(fill="x", padx=14, pady=1)
        srow = tk.Frame(inner, bg=T["PANEL"])
        srow.pack(fill="x", padx=14, pady=(8, 2))
        tk.Label(srow, text=ui.tr(lang, "sharp_label"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10, bold=True),
                 width=26, anchor="w").pack(side="left")
        self.var_sharp = tk.DoubleVar(value=self._sharp_value())
        self.lbl_sharp = tk.Label(srow, text="", bg=T["PANEL"], fg=T["ACCENT_HI"], font=ui.font("body", 10, bold=True), width=5)
        self.lbl_sharp.pack(side="right")
        sc = ttk.Scale(srow, from_=0.0, to=1.0, variable=self.var_sharp, command=self._on_sharp_move, length=int(420 * self.sc))
        sc.pack(side="left", padx=(0, 10))
        self._update_sharp_label(self.var_sharp.get())
        tk.Label(inner, text=ui.tr(lang, "sharp_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                 justify="left", wraplength=int(860 * self.sc)).pack(fill="x", padx=14, pady=(0, 10))
        # Рендерер (API) — применяется вместе с профилем
        outer_r, rcard = ui.card(p, T)
        outer_r.pack(fill="x", pady=(12, 4))
        ui.section(rcard, ui.tr(lang, "rend_title"), T).pack(fill="x", padx=14, pady=(10, 4))
        rrow = tk.Frame(rcard, bg=T["PANEL"])
        rrow.pack(fill="x", padx=14, pady=(0, 4))
        for pref, label in (("auto", ui.tr(lang, "rend_auto")), ("DirectX12", "DirectX12"), ("Vulkan", "Vulkan"),
                            ("keep", ui.tr(lang, "rend_keep"))):
            ui.OrnateButton(rrow, label, lambda p_=pref: self._set_renderer(p_),
                            kind="primary" if self.renderer_pref == pref else "secondary",
                            width=int(176 * self.sc), height=38).pack(side="left", padx=(0, 8))
        if self.hw is not None:
            rec_r, rec_why = self._rec_renderer()
            rdesc = ui.tr(lang, "rend_rec_line", r=rec_r) + (f" — {rec_why}" if rec_why else "")
        else:
            rdesc = ui.tr(lang, "not_detected")
        tk.Label(rcard, text=rdesc, bg=T["PANEL"], fg=T["ACCENT"], font=ui.font("body", 10), anchor="w", justify="left",
                 wraplength=int(860 * self.sc)).pack(fill="x", padx=14, pady=(0, 2))
        tk.Label(rcard, text=ui.tr(lang, "rend_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                 justify="left", wraplength=int(860 * self.sc)).pack(fill="x", padx=14, pady=(0, 10))
        # Таблица автоподбора
        outer_t, tab = ui.card(p, T)
        outer_t.pack(fill="x", pady=(12, 4))
        ui.section(tab, ui.tr(lang, "table_title"), T).pack(fill="x", padx=14, pady=(10, 6))
        tg = tk.Frame(tab, bg=T["PANEL"])
        tg.pack(fill="x", padx=14, pady=(0, 10))
        tg.columnconfigure(2, weight=1)
        for j, ck in enumerate(("col_class", "col_profile", "col_what")):
            tk.Label(tg, text=ui.tr(lang, ck), bg=T["PANEL"], fg=T["ACCENT"], font=ui.font("body", 9, bold=True),
                     anchor="w").grid(row=0, column=j, sticky="w", padx=(0, 14), pady=(0, 4))
        for i, r in enumerate(core.AUTO_RULES.get("recommended_table", []), start=1):
            tk.Frame(tg, bg=T["LINE"], height=1).grid(row=i * 2 - 1, column=0, columnspan=3, sticky="ew", pady=2)
            tk.Label(tg, text=r["class"].get(lang, ""), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 9), anchor="w",
                     justify="left", wraplength=int(250 * self.sc)).grid(row=i * 2, column=0, sticky="w", padx=(0, 14), pady=3)
            tk.Label(tg, text=core.PROFILES_DATA["profiles"][r["profile"]]["title"].get(lang, r["profile"]), bg=T["PANEL"],
                     fg=T["ACCENT_HI"], font=ui.font("body", 9, bold=True), anchor="w").grid(row=i * 2, column=1, sticky="w", padx=(0, 14), pady=3)
            tk.Label(tg, text=r["what"].get(lang, ""), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                     justify="left", wraplength=int(460 * self.sc)).grid(row=i * 2, column=2, sticky="w", pady=3)
        tk.Label(tab, text=ui.tr(lang, "profiles_note"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 8), anchor="w").pack(
            fill="x", padx=14, pady=(0, 10))
        # Применить
        bar = tk.Frame(p, bg=T["BG"])
        bar.pack(fill="x", pady=(10, 6))
        ui.OrnateButton(bar, "◆  " + ui.tr(lang, "apply_profile"), self._do_apply, kind="primary",
                        width=int(300 * self.sc), height=int(50 * self.sc), font_spec=ui.font("head", 14, bold=True)).pack(side="left")

    def _update_sharp_label(self, v):
        try:
            self.lbl_sharp.configure(text=f"{float(v):.2f}")
        except Exception:  # noqa: BLE001
            pass

    def _set_clarity(self, key):
        self.clarity = key
        self.user["clarity"] = key
        self.user.pop("sharpness", None)
        core.save_user_settings(self.user)
        self._reset_pending()
        self._refresh_current()
        self._sound("click")

    def _on_sharp_move(self, v):
        try:
            val = round(float(v), 2)
        except (TypeError, ValueError):
            return
        self._update_sharp_label(val)
        preset_val = float(core.CLARITY_PRESETS.get(self.clarity, {}).get("values", {}).get("DISPLAY.upscale_sharpness", "0.4")) if self.clarity in core.CLARITY_PRESETS else None
        self.user["sharpness"] = val
        if preset_val is None or abs(val - preset_val) > 0.004:
            self.clarity = "custom"
            self.user["clarity"] = "custom"
        core.save_user_settings(self.user)
        self.pending[SHARP_KEY] = "%g" % val
        self._invalidate_pages()
        self._set_status(f"{ui.tr(self.lang, 'sharp_label')}: {val:.2f} · {ui.tr(self.lang, 'rec_will_change', n=len(self._diff_pending()))}", self.T["ACCENT"])
    def _params_reset(self):
        self._reset_pending()
        self._refresh_current()
        self._set_status(ui.tr(self.lang, "params_reset"), self.T["ACCENT"])

    def _set_params_filter(self, k):
        self.params_filter = k
        self._refresh_current()

    # ------------------------------------------------------------ ПАРАМЕТРЫ
    def _params_edit(self, key, value):
        s = core.SETTINGS_BY_KEY[key]
        ok, norm, err = core.validate_value(s, value)
        if not ok:
            self._set_status(err or "error", self.T["BAD"])
            self._sound("err")
            return False
        if self.cur and key in self.cur and _norm_cmp(s, self.cur[key], norm):
            self.pending.pop(key, None)
        else:
            self.pending[key] = norm
        n = len(self._diff_pending())
        self._set_status(ui.tr(self.lang, "rec_will_change", n=n), self.T["ACCENT"])
        self._invalidate_pages()
        if self.params_filter == "changed":
            self.after(40, self._refresh_current)
        elif hasattr(self, "_mark_lbls") and key in getattr(self, "_mark_lbls", {}):
            mk = self._mark_lbls.get(key)
            try:
                if mk and mk.winfo_exists():
                    ch = key in self.pending
                    mk.configure(text=ui.tr(self.lang, "params_changed") if ch else ui.tr(self.lang, "params_unchanged"),
                                 fg=self.T["ACCENT"] if ch else self.T["MUTED"])
                if hasattr(self, "lbl_params_count") and self.lbl_params_count.winfo_exists():
                    self.lbl_params_count.configure(text=ui.tr(self.lang, "rec_will_change", n=n))
            except tk.TclError:
                pass
        self._sound("click")
        return True

    def _proposed_widget(self, parent, s, key, val):
        T, lang = self.T, self.lang
        if s["type"] == "choice":
            var = tk.StringVar(value=val if val in s.get("options", []) else (s.get("options") or [""])[0])
            cb = ttk.Combobox(parent, textvariable=var, values=s.get("options", []), state="readonly", width=13,
                              font=ui.font("body", 9))
            cb.bind("<<ComboboxSelected>>", lambda e: self._params_edit(key, var.get()))
            return cb, var
        if s["type"] == "bool":
            on, off = ui.tr(lang, "on"), ui.tr(lang, "off")
            var = tk.StringVar(value=on if str(val).lower() == "true" else off)
            cb = ttk.Combobox(parent, textvariable=var, values=[on, off], state="readonly", width=13, font=ui.font("body", 9))
            cb.bind("<<ComboboxSelected>>", lambda e: self._params_edit(key, "true" if var.get() == on else "false"))
            return cb, var
        var = tk.StringVar(value=str(val))

        def commit(_e=None):
            raw = var.get().strip().replace(",", ".")
            if s["type"] == "int":
                try:
                    raw = str(int(raw))
                except ValueError:
                    self._set_status(f"{s['label'].get(lang, s['label'])}: {s.get('min')}..{s.get('max')}", T["BAD"])
                    self._sound("err")
                    var.set(str(self.pending.get(key, self.cur.get(key, "")) if self.cur else val))
                    return
            else:
                try:
                    raw = "%g" % float(raw)
                except ValueError:
                    self._set_status(f"{s['label'].get(lang, s['label'])}: {s.get('min')}..{s.get('max')}", T["BAD"])
                    self._sound("err")
                    var.set(str(self.pending.get(key, self.cur.get(key, "")) if self.cur else val))
                    return
            self._params_edit(key, raw)

        ent = ttk.Entry(parent, textvariable=var, width=13, font=ui.font("body", 9))
        ent.bind("<FocusOut>", commit)
        ent.bind("<Return>", commit)
        return ent, var

    def _param_tags(self, s):
        lang, T = self.lang, self.T
        parts = []
        if s.get("effect") in ("fps", "fps_image"):
            parts.append(ui.tr(lang, "tag_fps", v=ui.tr(lang, "impact_" + s.get("impact", "none"))))
        if s.get("clarity") == "good":
            parts.append(ui.tr(lang, "tag_img_good"))
        elif s.get("clarity") == "warn":
            parts.append(ui.tr(lang, "tag_img_warn"))
        elif s.get("effect") == "image":
            parts.append(ui.tr(lang, "tag_img"))
        if s.get("effect") == "latency":
            parts.append(ui.tr(lang, "tag_lat"))
        parts.append(f"[{s['sec']}] {s['key']}")
        return " · ".join(p for p in parts if p)

    def _build_params(self, f):
        T, lang = self.T, self.lang
        if not self.cur:
            outer, inner = ui.card(f, T)
            outer.pack(fill="x")
            tk.Label(inner, text=ui.tr(lang, "params_no_cfg") + "\n" + core.CONFIG_PATH, bg=T["PANEL"], fg=T["WARN"],
                     font=ui.font("body", 11), padx=16, pady=16, justify="left").pack(anchor="w")
            return
        top = tk.Frame(f, bg=T["BG"])
        top.pack(fill="x", pady=(0, 6))
        tk.Label(top, text=ui.tr(lang, "params_filter"), bg=T["BG"], fg=T["MUTED"], font=ui.font("body", 9)).pack(side="left", padx=(2, 6))
        for fk in ("changed", "all"):
            ui.OrnateButton(top, ui.tr(lang, "filter_" + fk), lambda k=fk: self._set_params_filter(k),
                            kind="primary" if self.params_filter == fk else "secondary",
                            width=int(150 * self.sc), height=32).pack(side="left", padx=(0, 6))
        self.lbl_params_count = tk.Label(top, text=ui.tr(lang, "rec_will_change", n=len(self._diff_pending())), bg=T["BG"],
                                         fg=T["ACCENT"], font=ui.font("body", 9, bold=True))
        self.lbl_params_count.pack(side="left", padx=10)
        ui.OrnateButton(top, ui.tr(lang, "params_reset"), self._params_reset, kind="ghost",
                        width=int(175 * self.sc), height=32).pack(side="right")
        sf = ui.ScrollFrame(f, T)
        sf.pack(fill="both", expand=True)
        p = sf.inner
        self._mark_lbls = {}
        diff_keys = {(s["sec"], s["key"]) for s, _, _ in self._diff_pending()}
        shown = 0
        for g in core.GROUPS:
            items = [s for s in core.SETTINGS if s["group"] == g["id"]]
            if self.params_filter == "changed":
                items = [s for s in items if (s["sec"], s["key"]) in diff_keys]
                if not items:
                    continue
            ui.section(p, core.group_title(g["id"], lang), T).pack(fill="x", padx=12, pady=(12, 4))
            for s in items:
                key = (s["sec"], s["key"])
                now = self.cur.get(key)
                val = self.pending.get(key, now)
                changed = now is not None and not _norm_cmp(s, now, val)
                row = tk.Frame(p, bg=T["PANEL"] if shown % 2 == 0 else T["PANEL2"])
                row.pack(fill="x", padx=12, pady=1)
                row.columnconfigure(0, weight=1)
                info = tk.Frame(row, bg=row.cget("bg"))
                info.grid(row=0, column=0, sticky="nsew", padx=(10, 6), pady=6)
                lrow = tk.Frame(info, bg=row.cget("bg"))
                lrow.pack(fill="x")
                tk.Label(lrow, text=core.label_of(s, lang), bg=row.cget("bg"), fg=T["FG"],
                         font=ui.font("body", 10, bold=True), anchor="w").pack(side="left")
                tcol = T["ACCENT"] if s.get("clarity") == "good" else (T["WARN"] if s.get("clarity") == "warn" else T["MUTED"])
                tl = tk.Label(lrow, text="  " + self._param_tags(s), bg=row.cget("bg"), fg=tcol, font=ui.font("body", 8), anchor="w")
                tl.pack(side="left", padx=(6, 0))
                ui.Tooltip(tl, lambda s=s: core.hint_of(s, lang))
                tk.Label(info, text=core.hint_of(s, lang), bg=row.cget("bg"), fg=T["MUTED"], font=ui.font("body", 9),
                         anchor="w", justify="left", wraplength=int(560 * self.sc)).pack(fill="x", pady=(1, 0))
                tk.Label(row, text=ui.tr(lang, "col_now"), bg=row.cget("bg"), fg=T["MUTED"], font=ui.font("body", 8)).grid(
                    row=0, column=1, sticky="e", padx=(4, 4), pady=(6, 0))
                now_lbl = tk.Label(row, text=_fmt_val(s, now, lang), bg=row.cget("bg"), fg=T["FG"] if now is not None else T["BAD"],
                                   font=ui.font("mono", 9), width=12, anchor="w")
                now_lbl.grid(row=0, column=2, sticky="w", padx=(0, 8), pady=(6, 0))
                tk.Label(row, text=ui.tr(lang, "col_new"), bg=row.cget("bg"), fg=T["MUTED"], font=ui.font("body", 8)).grid(
                    row=0, column=3, sticky="w", padx=(4, 4))
                w, var = self._proposed_widget(row, s, key, val)
                w.grid(row=0, column=4, sticky="w", padx=(0, 10), pady=(4, 0))
                mk = tk.Label(row, text=ui.tr(lang, "params_changed") if changed else ui.tr(lang, "params_unchanged"),
                              bg=row.cget("bg"), fg=T["ACCENT"] if changed else T["MUTED"], font=ui.font("body", 8),
                              width=13, anchor="w")
                mk.grid(row=1, column=4, sticky="w", padx=(2, 10), pady=(0, 4))
                self._mark_lbls[key] = mk
                shown += 1
        if self.params_filter == "changed" and not shown:
            tk.Label(p, text=ui.tr(lang, "rec_nothing"), bg=T["BG"], fg=T["GOOD"], font=ui.font("body", 11)).pack(pady=20)
        bar = tk.Frame(p, bg=T["BG"])
        bar.pack(fill="x", pady=(14, 8), padx=12)
        ui.OrnateButton(bar, "◆  " + ui.tr(lang, "params_apply"), self._do_apply, kind="primary",
                        width=int(280 * self.sc), height=int(48 * self.sc), font_spec=ui.font("head", 13, bold=True)).pack(side="left")

    # ------------------------------------------------------------ ЗАМЕРЫ
    @staticmethod
    def find_presentmon():
        return ovl.find_presentmon()

    @staticmethod
    def _parse_presentmon(csv_path):
        return core.parse_presentmon_csv(csv_path)

    def _bench_secs_changed(self):
        try:
            self.bench_secs = int(self.var_bench_secs.get())
        except (tk.TclError, ValueError):
            self.bench_secs = 20

    def _load_history(self):
        rows = []
        txt = ""
        for src in (FPS_RESULTS, core.resource_path("fps_results.md")):
            try:
                with open(src, encoding="utf-8", errors="replace") as f:
                    txt = f.read()
                break
            except OSError:
                continue
        if not txt:
            return rows
        pat = re.compile(
            r"^(?:\[(?P<tag>.+?)\]\s*)?Замер от (?P<when>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d).*?окно (?P<sec>\d+) с\s*\n"
            r"\s*Средний FPS:\s*(?P<fps>[\d.]+)\s*\n"
            r"\s*1% low:\s*(?P<low>[\d.]+).*?\n"
            r"(?:\s*Худший кадр:[^\n]*\n)?"
            r"(?:\s*GPU-время кадра \(ср\.\):\s*(?P<gpu>[\d.]+) мс)?"
            r"(?:\s*·\s*CPU \(Present, ср\.\):\s*(?P<cpu>[\d.]+) мс)?", re.M)
        for m in pat.finditer(txt):
            rows.append({"tag": (m.group("tag") or "—").strip(), "when": m.group("when"), "sec": m.group("sec"),
                         "fps": float(m.group("fps")), "low": float(m.group("low")),
                         "gpu": m.group("gpu"), "cpu": m.group("cpu")})
        return rows

    def _build_bench(self, f):
        T, lang = self.T, self.lang
        outer, inner = ui.card(f, T)
        outer.pack(fill="x")
        row = tk.Frame(inner, bg=T["PANEL"])
        row.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(row, text=ui.tr(lang, "bench_sec"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9)).pack(side="left", padx=(0, 6))
        self.var_bench_secs = tk.IntVar(value=self.bench_secs)
        for s in (10, 20, 30):
            ttk.Radiobutton(row, text=f"{s} s" if lang == "en" else f"{s} с", value=s, variable=self.var_bench_secs,
                            command=self._bench_secs_changed).pack(side="left", padx=3)
        tk.Label(row, text=ui.tr(lang, "bench_tag"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9)).pack(side="left", padx=(18, 6))
        self.var_bench_tag = tk.StringVar(value=self.user.get("bench_tag", ""))
        ttk.Entry(row, textvariable=self.var_bench_tag, width=26).pack(side="left")
        row2 = tk.Frame(inner, bg=T["PANEL"])
        row2.pack(fill="x", padx=14, pady=(4, 4))
        self.btn_bench = ui.OrnateButton(row2, "◆  " + ui.tr(lang, "bench_run"), self._bench_start, kind="primary",
                                         width=int(190 * self.sc), height=int(46 * self.sc), font_spec=ui.font("head", 13, bold=True))
        self.btn_bench.pack(side="left")
        self.lbl_bench_state = tk.Label(row2, text="", bg=T["PANEL"], fg=T["ACCENT"], font=ui.font("body", 9), anchor="w",
                                        justify="left", wraplength=int(430 * self.sc))
        self.lbl_bench_state.pack(side="left", padx=12)
        ui.OrnateButton(row2, ui.tr(lang, "bench_overlay"), self.toggle_overlay, kind="secondary",
                        width=int(165 * self.sc), height=int(46 * self.sc)).pack(side="right", padx=(6, 0))
        ui.OrnateButton(row2, ui.tr(lang, "bench_launch"), self._launch_game, kind="secondary",
                        width=int(150 * self.sc), height=int(46 * self.sc)).pack(side="right")
        tk.Label(inner, text=ui.tr(lang, "f1_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                 justify="left", wraplength=int(900 * self.sc)).pack(fill="x", padx=14, pady=(4, 10))
        # ---- подбор профиля по замерам
        outera, atc = ui.card(f, T)
        outera.pack(fill="x", pady=(10, 0))
        ui.section(atc, ui.tr(lang, "at_title"), T, ui.tr(lang, "at_sub")).pack(fill="x", padx=14, pady=(10, 4))
        self._build_autotune_body(atc)
        # ---- история
        outer2, hist = ui.card(f, T)
        outer2.pack(fill="both", expand=True, pady=(10, 0))
        hbar = tk.Frame(hist, bg=T["PANEL"])
        hbar.pack(fill="x", padx=14, pady=(10, 4))
        ui.section(hbar, ui.tr(lang, "bench_history"), T).pack(side="left")
        ui.OrnateButton(hbar, ui.tr(lang, "bench_clear"), self._refresh_current, kind="ghost",
                        width=int(140 * self.sc), height=30).pack(side="right")
        cols = ("when", "tag", "fps", "low", "gpu", "cpu", "vram")
        titles = ("col_when", "col_series", "col_fps", "col_low", "col_gpu", "col_cpu", "col_vram")
        widths = (140, 250, 70, 70, 70, 70, 60)
        tbox = tk.Frame(hist, bg=T["PANEL"])
        tbox.pack(fill="x", padx=14, pady=(0, 6))
        self.bench_tv = ttk.Treeview(tbox, columns=cols, show="headings", height=8, style="Treeview")
        for c, tk_, wd in zip(cols, titles, widths):
            self.bench_tv.heading(c, text=ui.tr(lang, tk_))
            self.bench_tv.column(c, width=int(wd * self.sc), anchor="w" if c in ("when", "tag") else "center", stretch=(c == "tag"))
        self.bench_tv.tag_configure("base", foreground=T["BLUE"])
        self.bench_tv.tag_configure("perf", foreground=T["ACCENT_HI"])
        vs = ttk.Scrollbar(tbox, orient="vertical", command=self.bench_tv.yview)
        self.bench_tv.configure(yscrollcommand=vs.set)
        self.bench_tv.pack(side="left", fill="x", expand=True)
        vs.pack(side="right", fill="y")
        self.hist = self._load_history()
        for r in reversed(self.hist[-60:]):
            tagtxt = r["tag"].lower()
            tg = ("base",) if any(k in tagtxt for k in ("baseline", "база", "до", "исход")) else (("perf",) if any(k in tagtxt for k in ("perf", "после", "v2", "v3", "v4", "auto")) else ())
            self.bench_tv.insert("", "end", values=(r["when"], r["tag"], f"{r['fps']:.1f}", f"{r['low']:.1f}",
                                                  r["gpu"] or "—", r["cpu"] or "—", "—"), tags=tg)
        # ---- график
        self.bench_cv = tk.Canvas(hist, height=int(190 * self.sc), bg=T["GRAPH_BG"], highlightthickness=1,
                                  highlightbackground=T["LINE"])
        self.bench_cv.pack(fill="x", padx=14, pady=(0, 12))
        self._graph_job = None

        def _redraw(_e=None):
            if self._graph_job is not None:
                try:
                    self.after_cancel(self._graph_job)
                except tk.TclError:
                    pass
            try:
                self._graph_job = self.after(40, self._draw_bench_graph)
            except tk.TclError:
                pass
        self.bench_cv.bind("<Configure>", _redraw)
        self._draw_bench_graph()

    def _draw_bench_graph(self):
        c = getattr(self, "bench_cv", None)
        if c is None:
            return
        try:
            if not c.winfo_exists():
                return
        except tk.TclError:
            return
        T, lang = self.T, self.lang
        c.delete("all")
        w = max(200, c.winfo_width())
        h = max(120, c.winfo_height())
        data = self.hist[-10:]
        c.create_text(10, 12, text=ui.tr(lang, "bench_graph"), fill=T["MUTED"], font=ui.font("body", 8), anchor="w")
        if not data:
            c.create_text(w // 2, h // 2, text="—", fill=T["MUTED"], font=ui.font("body", 10))
            return
        maxf = max(r["fps"] for r in data) or 1.0
        left, right, top, bottom = 34, 12, 26, 36
        pw, ph = w - left - right, h - top - bottom
        # сетка
        for frac in (0.25, 0.5, 0.75, 1.0):
            y = top + ph - ph * frac
            c.create_line(left, y, w - right, y, fill=T["LINE"], dash=(2, 4))
            c.create_text(left - 6, y, text=f"{maxf * frac:.0f}", fill=T["MUTED"], font=ui.font("body", 7), anchor="e")
        n = len(data)
        slot = pw / max(1, n)
        bw = max(6, min(46, slot * 0.62))
        for i, r in enumerate(data):
            cx = left + slot * i + slot / 2
            bh = max(2, ph * r["fps"] / maxf)
            x0, x1 = cx - bw / 2, cx + bw / 2
            y0 = top + ph - bh
            tagtxt = r["tag"].lower()
            is_base = any(k in tagtxt for k in ("baseline", "база", "до", "исход"))
            is_perf = any(k in tagtxt for k in ("perf", "после", "v2", "v3", "v4", "auto"))
            fill = T["BLUE"] if is_base else (T["ACCENT"] if is_perf else T["LINE2"])
            c.create_rectangle(x0, y0, x1, top + ph, fill=fill, outline="")
            c.create_rectangle(x0, top + ph - min(bh, 5), x1, top + ph, fill=T["ACCENT_HI"] if not is_base else "#8cc4f2", outline="")
            c.create_text(cx, y0 - 8, text=f"{r['fps']:.0f}", fill=T["FG"], font=ui.font("body", 8, bold=True))
            short = r["tag"]
            short = (short[:14] + "…") if len(short) > 15 else short
            c.create_text(cx, top + ph + 5, text=short, fill=T["MUTED"], font=ui.font("body", 7), anchor="n",
                          width=max(40, int(slot - 6)))

    def _write_result(self, tag, secs, stats, proc):
        snap = core.current_snapshot()
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        load = ""
        if stats.get("gpu_ms") is not None:
            load += f"  GPU-время кадра (ср.): {stats['gpu_ms']:.1f} мс"
        if stats.get("cpu_ms") is not None:
            load += f" · CPU (Present, ср.): {stats['cpu_ms']:.2f} мс"
        load = (load + "\n") if load else ""
        text = (f"[{tag}] Замер от {ts} · процесс {proc} · окно {secs} с\n"
                f"  Средний FPS: {stats['avg_fps']:.1f}\n"
                f"  1% low:      {stats['low1']:.1f} FPS (худшие 1% кадров)\n"
                f"  Худший кадр: {stats['worst_ms']:.1f} мс · медианный кадр: {stats['median_ms']:.2f} мс\n"
                f"{load}"
                f"  Кадров: {stats['frames']} за {stats['duration']:.1f} с\n"
                f"  Настройки: {', '.join(f'{k}={v}' for k, v in snap.items())}\n")
        new = not os.path.exists(FPS_RESULTS)
        try:
            os.makedirs(os.path.dirname(FPS_RESULTS) or ".", exist_ok=True)
            with open(FPS_RESULTS, "a", encoding="utf-8", newline="\n") as f:
                if new:
                    f.write("# fps_results — замеры FPS (Intel PresentMon, ToS-safe)\n\n")
                    f.write("Средний FPS и 1% low по кадрам, представленным в DWM. Замеры снимайте в одинаковой сцене.\n\n")
                f.write("```\n" + text + "```\n\n")
        except OSError:
            pass

    def _bench_start(self, mode="manual"):
        # mode: "manual" — обычный замер; "autotune" — шаг мастера «подбор по замерам»
        if mode not in ("manual", "autotune"):
            mode = "manual"
        if self.bench_busy or self.selftest:
            return
        lang = self.lang
        if mode == "autotune" and (self.at is None or self.at.current() is None or self.at.done):
            return
        pid = core.game_pid()
        if pid is None:
            messagebox.showinfo(ui.tr(lang, "bench_run"), ui.tr(lang, "bench_need_game"), parent=self)
            return
        pm = self.find_presentmon()
        if not pm:
            messagebox.showerror(ui.tr(lang, "bench_run"), ui.tr(lang, "bench_no_pm"), parent=self)
            return
        if mode == "autotune":
            secs = self.at.seconds
            tag = "autotune · " + atmod.candidate_title(self.at.current(), lang)
        else:
            self._bench_secs_changed()
            secs = self.bench_secs
            tag = self.var_bench_tag.get().strip() or ui.tr(lang, "bench_run")
            self.user["bench_tag"] = self.var_bench_tag.get().strip()
            core.save_user_settings(self.user)
        self._bench_mode = mode
        self._bench_secs_run = float(secs)
        try:
            import psutil
            proc = psutil.Process(pid).name()
        except Exception:  # noqa: BLE001
            proc = "PathOfExileSteam.exe"
        self.bench_busy = True
        self.btn_bench.set_enabled(False)
        if self.live is not None:
            self.live.pause()
        self._progress_start(None)
        self.lbl_bench_state.configure(text=ui.tr(lang, "bench_running", s=secs), fg=self.T["ACCENT"])
        self._set_status(ui.tr(lang, "bench_running", s=secs), self.T["ACCENT"])
        threading.Thread(target=self._bench_worker, args=(secs, tag, pm, proc), daemon=True).start()
        self.after(120, self._bench_poll)

    def _bench_worker(self, secs, tag, pm, proc):
        tmp = tempfile.mkdtemp(prefix="poe2bench_")
        out = os.path.join(tmp, "presentmon.csv")
        cmd = [pm, "--process_name", proc, "--output_file", out, "--timed", str(secs), "--no_console_stats",
               "--v1_metrics", "--terminate_after_timed", "--stop_existing_session", "--session_name", "PoE2Bench"]
        t0 = time.time()
        stats, err = None, None
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW,
                                 startupinfo=si)
            while p.poll() is None:
                left = max(0, int(round(secs - (time.time() - t0))))
                self.bench_q.put(("tick", left))
                if time.time() - t0 > secs + 40:
                    p.kill()
                    err = "PresentMon не завершился вовремя"
                    break
                time.sleep(0.25)
            if not err:
                stats, err = core.parse_presentmon_csv(out)
        except Exception as e:  # noqa: BLE001
            err = str(e)
        if stats and not err:
            self._write_result(tag, secs, stats, proc)
        self.bench_q.put(("done", stats, err, tag))
        try:
            for fn in os.listdir(tmp):
                os.remove(os.path.join(tmp, fn))
            os.rmdir(tmp)
        except OSError:
            pass

    def _bench_poll(self):
        if not self.bench_busy:
            return
        try:
            while True:
                item = self.bench_q.get_nowait()
                if item[0] == "tick":
                    left = item[1]
                    txt = ui.tr(self.lang, "bench_running", s=left)
                    try:
                        self.lbl_bench_state.configure(text=txt)
                        self._set_status(txt, self.T["ACCENT"])
                    except tk.TclError:
                        pass
                    self._progress_set(1.0 - left / max(1.0, float(getattr(self, "_bench_secs_run", self.bench_secs))))
                elif item[0] == "done":
                    self._bench_done(item[1], item[2], item[3])
                    return
        except queue.Empty:
            pass
        self.after(120, self._bench_poll)

    def _bench_done(self, stats, err, tag):
        self.bench_busy = False
        self._progress_stop()
        lang = self.lang
        if self.live is not None and not self.selftest:
            self.live.unpause()
        try:
            if self.btn_bench.winfo_exists():
                self.btn_bench.set_enabled(True)
        except tk.TclError:
            pass
        if self.selftest:
            return
        if err or not stats:
            self._set_status(ui.tr(lang, "bench_err", err=err or "?"), self.T["BAD"])
            self._sound("err")
            try:
                self.lbl_bench_state.configure(text=ui.tr(lang, "bench_err", err=err or "?"), fg=self.T["BAD"])
            except tk.TclError:
                pass
            return
        gpu = f"{stats['gpu_ms']:.1f}" if stats.get("gpu_ms") is not None else "—"
        mode, self._bench_mode = self._bench_mode, "manual"
        if mode == "autotune" and self.at is not None:
            cand = self.at.current() or {}
            self.at.record(stats)
            self.at.save()
            txt = ui.tr(lang, "at_step_done", title=atmod.candidate_title(cand, lang), fps=f"{stats['avg_fps']:.1f}",
                        low=f"{stats['low1']:.1f}", gpu=gpu)
            self._set_status(txt, self.T["GOOD"])
            self._sound("ok")
            self._reload_config()
            self._refresh_current()
            return
        txt = ui.tr(lang, "bench_done", fps=f"{stats['avg_fps']:.1f}", low=f"{stats['low1']:.1f}", gpu=gpu)
        self._set_status(txt, self.T["GOOD"])
        self._sound("ok")
        self._reload_config()
        self._refresh_current()
        try:
            if hasattr(self, "lbl_bench_state") and self.lbl_bench_state.winfo_exists():
                self.lbl_bench_state.configure(text=txt, fg=self.T["GOOD"])
        except tk.TclError:
            pass

    # ------------------------------------------------------------ ПОДБОР ПО ЗАМЕРАМ
    def _build_autotune_body(self, atc):
        T, lang, sc = self.T, self.lang, self.sc
        if self.at is None:
            cands = atmod.default_candidates(self.hw, lang) if self.hw is not None else []
            txt = ui.tr(lang, "at_intro")
            if cands:
                txt += "  " + ui.tr(lang, "at_plan", names=" → ".join(atmod.candidate_title(c, lang) for c in cands))
            tk.Label(atc, text=txt, bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w", justify="left",
                     wraplength=int(900 * sc)).pack(fill="x", padx=14, pady=(0, 6))
            row = tk.Frame(atc, bg=T["PANEL"])
            row.pack(fill="x", padx=14, pady=(0, 10))
            ui.OrnateButton(row, "◆  " + ui.tr(lang, "at_start"), self._at_start, kind="primary",
                            width=int(230 * sc), height=42, font_spec=ui.font("head", 12, bold=True)).pack(side="left")
            return
        at = self.at
        done_all = at.all_measured()
        best = at.best() if done_all else None
        box = tk.Frame(atc, bg=T["PANEL"])
        box.pack(fill="x", padx=14, pady=(0, 4))
        for r in atmod.summary_rows(at, lang):
            st = r["status"]
            mark = "★" if (r["best"] and done_all) else ("◆" if st == "current" else ("✓" if st == "measured" else "○"))
            col = T["ACCENT_HI"] if st == "current" else (T["GOOD"] if st == "measured" else T["MUTED"])
            if r["avg_fps"] is not None:
                gpu = f"{r['gpu_ms']:.1f}" if r.get("gpu_ms") is not None else "—"
                val = ui.tr(lang, "at_row_done", fps=f"{r['avg_fps']:.1f}", low=f"{r['low1']:.1f}", gpu=gpu)
            else:
                val = ui.tr(lang, "at_row_current") if st == "current" else ui.tr(lang, "at_row_pending")
            line = tk.Frame(box, bg=T["PANEL"])
            line.pack(fill="x", pady=1)
            tk.Label(line, text=f"{mark}  {r['index'] + 1}. {r['title']}", bg=T["PANEL"], fg=col,
                     font=ui.font("body", 10, bold=(st == "current")), anchor="w").pack(side="left")
            tk.Label(line, text="   " + val, bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9),
                     anchor="w").pack(side="left")
        total = len(at.candidates)
        if at.done and best:
            msg = ui.tr(lang, "at_done_state", title=atmod.candidate_title(at.best_candidate() or {}, lang),
                        fps=f"{best['avg_fps']:.1f}")
        elif done_all and best:
            msg = ui.tr(lang, "at_all_measured", title=atmod.candidate_title(at.best_candidate() or {}, lang),
                        fps=f"{best['avg_fps']:.1f}")
        elif at.current_measured():
            msg = ui.tr(lang, "at_switch_hint", n=at.index + 2, total=total)
        else:
            msg = ui.tr(lang, "at_measure_hint", n=at.index + 1, total=total, s=at.seconds)
        tk.Label(atc, text=msg, bg=T["PANEL"], fg=T["ACCENT"], font=ui.font("body", 9), anchor="w", justify="left",
                 wraplength=int(880 * sc)).pack(fill="x", padx=14, pady=(2, 4))
        row = tk.Frame(atc, bg=T["PANEL"])
        row.pack(fill="x", padx=14, pady=(0, 10))
        if not at.done:
            if not at.current_measured():
                ui.OrnateButton(row, "◆  " + ui.tr(lang, "at_measure", s=at.seconds), lambda: self._bench_start("autotune"),
                                kind="primary", width=int(230 * sc), height=42,
                                font_spec=ui.font("head", 12, bold=True)).pack(side="left")
            elif not done_all:
                ui.OrnateButton(row, "→  " + ui.tr(lang, "at_next"), self._at_next, kind="primary",
                                width=int(260 * sc), height=42, font_spec=ui.font("head", 12, bold=True)).pack(side="left")
                ui.OrnateButton(row, ui.tr(lang, "at_remeasure"), lambda: self._bench_start("autotune"), kind="secondary",
                                width=int(190 * sc), height=42).pack(side="left", padx=(8, 0))
            else:
                cand = at.best_candidate() or {}
                ui.OrnateButton(row, "★  " + ui.tr(lang, "at_apply_best", title=atmod.candidate_title(cand, lang)),
                                self._at_finish, kind="primary", width=int(380 * sc), height=42,
                                font_spec=ui.font("head", 12, bold=True)).pack(side="left")
        ui.OrnateButton(row, ui.tr(lang, "at_reset"), self._at_reset, kind="secondary", width=int(170 * sc),
                        height=42).pack(side="left", padx=(8, 0))

    def _at_apply_idx(self, idx, source):
        """Применить кандидата idx (профиль + чёткость + выбранный рендерер) через ядро (с бэкапом)."""
        cand = self.at.candidates[idx]
        return core.apply_values(core.profile_values(cand["profile"], cand.get("clarity"), self._renderer_pending()),
                                 source=source)

    def _at_start(self):
        if self._busy or self.bench_busy:
            return
        lang, T = self.lang, self.T
        if not self.cfg_ok:
            messagebox.showerror(ui.tr(lang, "at_title"), ui.tr(lang, "cfg_missing_hint") + "\n" + core.CONFIG_PATH, parent=self)
            return
        cands = atmod.default_candidates(self.hw or {}, lang)
        names = " → ".join(atmod.candidate_title(c, lang) for c in cands)
        if not messagebox.askyesno(ui.tr(lang, "at_title"),
                                   ui.tr(lang, "at_start_confirm", n=len(cands), names=names, s=atmod.DEFAULT_SECONDS), parent=self):
            return
        if self._game_pids() and not self._ensure_game_closed(True):
            return
        self.at = atmod.AutoTune.new(cands, seconds=atmod.DEFAULT_SECONDS)
        try:
            res = self._at_apply_idx(0, "autotune:start")
            self.at.data["start_backup"] = res.get("backup") or core.last_backup()
            self.at.save()
        except Exception as e:  # noqa: BLE001
            self.at = None
            messagebox.showerror(ui.tr(lang, "at_title"), ui.tr(lang, "apply_error", err=e), parent=self)
            return
        self._reload_everything()
        messagebox.showinfo(ui.tr(lang, "at_title"),
                            ui.tr(lang, "at_started", title=atmod.candidate_title(cands[0], lang),
                                   backup=os.path.basename(self.at.start_backup or "")), parent=self)

    def _at_next(self):
        if self._busy or self.bench_busy or self.at is None or not self.at.current_measured():
            return
        lang = self.lang
        if not self.at.advance():
            return
        if self._game_pids() and not self._ensure_game_closed(True):
            self.at.data["index"] -= 1
            return
        cand = self.at.current()
        self._at_apply_idx(self.at.index, "autotune:next")
        self.at.save()
        self._reload_everything()
        messagebox.showinfo(ui.tr(lang, "at_title"),
                            ui.tr(lang, "at_started", title=atmod.candidate_title(cand, lang),
                                   backup=os.path.basename(core.last_backup() or "")), parent=self)

    def _at_finish(self):
        if self._busy or self.bench_busy or self.at is None or not self.at.all_measured():
            return
        lang, T = self.lang, self.T
        b = self.at.best()
        cand = self.at.best_candidate()
        if not b or not cand:
            return
        title = atmod.candidate_title(cand, lang)
        if not messagebox.askyesno(ui.tr(lang, "at_title"),
                                   ui.tr(lang, "at_finish_confirm", title=title, fps=f"{b['avg_fps']:.1f}",
                                          low=f"{b['low1']:.1f}"), parent=self):
            return
        if self._game_pids() and not self._ensure_game_closed(True):
            return
        self._at_apply_idx(b["index"], "autotune:best")
        self.at.finish()
        self.at.save()
        self._reload_everything()
        messagebox.showinfo(ui.tr(lang, "at_title"),
                            ui.tr(lang, "at_finish_done", title=title, fps=f"{b['avg_fps']:.1f}",
                                   backup=os.path.basename(core.last_backup() or "")), parent=self)

    def _at_reset(self):
        if self._busy or self.bench_busy or self.at is None:
            return
        lang = self.lang
        if not messagebox.askyesno(ui.tr(lang, "at_title"), ui.tr(lang, "at_reset_confirm"), parent=self):
            return
        sb = self.at.start_backup
        atmod.AutoTune.delete()
        self.at = None
        if sb and os.path.exists(sb):
            if self._game_pids() and not self._ensure_game_closed(True):
                self._reload_everything()
                return
            res = core.rollback_to(sb)
            self._set_status(ui.tr(lang, "rollback_ok", ok=res.get("ok")), self.T["GOOD"] if res.get("ok") else self.T["BAD"])
            self._sound("ok" if res.get("ok") else "err")
        self._reload_everything()

    # ------------------------------------------------------------ БЭКАПЫ
    def _build_backups(self, f):
        T, lang = self.T, self.lang
        outer, inner = ui.card(f, T)
        outer.pack(fill="both", expand=True)
        bar = tk.Frame(inner, bg=T["PANEL"])
        bar.pack(fill="x", padx=14, pady=(12, 8))
        ui.section(bar, ui.tr(lang, "p_backups"), T).pack(side="left")
        ui.OrnateButton(bar, ui.tr(lang, "bk_refresh"), lambda: self._bk_refresh(), kind="ghost",
                        width=int(120 * self.sc), height=34).pack(side="right", padx=(6, 0))
        ui.OrnateButton(bar, ui.tr(lang, "bk_open_dir"), self._bk_open_dir, kind="secondary",
                        width=int(160 * self.sc), height=34).pack(side="right", padx=(6, 0))
        ui.OrnateButton(bar, "◆  " + ui.tr(lang, "bk_restore"), self._bk_restore, kind="primary",
                        width=int(230 * self.sc), height=34, font_spec=ui.font("body", 10, bold=True)).pack(side="right", padx=(6, 0))
        self.backups = core.list_backups()
        last = core.last_backup()
        cols = ("when", "size", "name", "state")
        tbox = tk.Frame(inner, bg=T["PANEL"])
        tbox.pack(fill="x", padx=14, pady=(0, 8))
        self.bk_tv = ttk.Treeview(tbox, columns=cols, show="headings", height=9)
        for c, tk_, wd in zip(cols, ("bk_col_when", "bk_col_size", "bk_col_name", "bk_col_state"), (150, 90, 420, 110)):
            self.bk_tv.heading(c, text=ui.tr(lang, tk_))
            self.bk_tv.column(c, width=int(wd * self.sc), anchor="w", stretch=(c == "name"))
        vs = ttk.Scrollbar(tbox, orient="vertical", command=self.bk_tv.yview)
        self.bk_tv.configure(yscrollcommand=vs.set)
        self.bk_tv.pack(side="left", fill="x", expand=True)
        vs.pack(side="right", fill="y")
        names = {b["name"] for b in self.backups}
        last_name = os.path.basename(last) if last else ""
        if last_name not in names and self.backups:
            last_name = self.backups[0]["name"]  # state указывает на другой файл — помечаем самый свежий из списка
        for i, b in enumerate(self.backups):
            st = b.get("stamp") or ""
            if len(st) == 15:
                when = f"{st[0:4]}-{st[4:6]}-{st[6:8]} {st[9:11]}:{st[11:13]}:{st[13:15]}"
            else:
                when = datetime.datetime.fromtimestamp(b["mtime"]).strftime("%Y-%m-%d %H:%M:%S")
            state = ui.tr(lang, "bk_last") if b["name"] == last_name else ""
            self.bk_tv.insert("", "end", iid=str(i), values=(when, f"{b['size'] / 1024:.1f} KB", b["name"], state))
        if self.backups:
            self.bk_tv.selection_set("0")
        self.bk_tv.bind("<Double-1>", lambda e: self._bk_restore())
        ui.section(inner, ui.tr(lang, "bk_log"), T).pack(fill="x", padx=14, pady=(6, 4))
        txt = ""
        try:
            with open(core.LOG_PATH, encoding="utf-8", errors="replace") as fh:
                txt = fh.read()[-7000:]
        except OSError:
            txt = ui.tr(lang, "bk_log_empty")
        self.bk_log = tk.Text(inner, height=12, bg=T["BG2"], fg=T["MUTED"], font=ui.font("mono", 9), relief="flat",
                              wrap="word", padx=8, pady=6, insertbackground=T["FG"])
        self.bk_log.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.bk_log.insert("1.0", txt)
        self.bk_log.see("end")
        self.bk_log.configure(state="disabled")

    def _bk_refresh(self):
        self._reload_config()
        self._refresh_chips()
        self._refresh_current()

    def _bk_open_dir(self):
        d = core.BACKUP_DIR
        try:
            os.makedirs(d, exist_ok=True)
            os.startfile(d)
        except OSError as e:
            self._set_status(str(e), self.T["BAD"])

    def _bk_restore(self):
        tv = getattr(self, "bk_tv", None)
        if tv is None or not tv.selection():
            return
        idx = int(tv.selection()[0])
        if idx >= len(self.backups):
            return
        b = self.backups[idx]
        lang = self.lang
        if not messagebox.askyesno(ui.tr(lang, "bk_restore"), ui.tr(lang, "bk_confirm", name=b["path"]), parent=self):
            return
        if not self._ensure_game_closed(True):
            return
        self._set_status(ui.tr(lang, "status_applying"), self.T["ACCENT"])
        self.update_idletasks()
        res = core.rollback_to(b["path"])
        if res.get("ok"):
            self._sound("ok")
            messagebox.showinfo(ui.tr(lang, "bk_restore"), ui.tr(lang, "bk_restored", name=b["name"], ok=res.get("ok")), parent=self)
            self._set_status(ui.tr(lang, "bk_restored", name=b["name"], ok=res.get("ok")), self.T["GOOD"])
        else:
            self._sound("err")
            messagebox.showerror(ui.tr(lang, "bk_restore"), res.get("reason", "?"), parent=self)
        self._reload_everything()

    # ------------------------------------------------------------ НАСТРОЙКИ
    def _rebuild_ui(self):
        page = self.page
        self._build_style()
        self._build_ui()
        self._invalidate_pages()
        self._refresh_chips()
        self._show_page(page, fade=False, force=True)

    def _change_lang(self, l):
        if l == self.lang:
            return
        self.lang = l
        self.user["lang"] = l
        core.save_user_settings(self.user)
        self.title(f"{ui.tr(self.lang, 'app_title')} {core.APP_VERSION}")
        self._rebuild_ui()
        self._sound("click")

    def _change_theme(self, t):
        if t == self.theme_name:
            return
        self.theme_name = t
        self.T = ui.THEMES[t]
        self.user["theme"] = t
        core.save_user_settings(self.user)
        self.configure(bg=self.T["BG"])
        self._rebuild_ui()
        self._sound("click")

    def _toggle_sound(self):
        self.user["sound"] = not bool(self.user.get("sound", True))
        core.save_user_settings(self.user)
        if self.ovl is not None:
            self.ovl.sound_on = bool(self.user.get("sound", True))
        self._refresh_current()

    def _toggle_overlay_auto(self):
        """Автооверлей: сам показывается при старте игры и прячется при выходе."""
        self.user["overlay_auto"] = not bool(self.user.get("overlay_auto", True))
        core.save_user_settings(self.user)
        self._refresh_current()

    def _pick_game_exe(self):
        cur = (self.hw or {}).get("game_exe") or ""
        init = os.path.dirname(cur) if cur else os.path.expanduser("~")
        path = filedialog.askopenfilename(parent=self, initialdir=init, title=ui.tr(self.lang, "set_game"),
                                          filetypes=[("PathOfExile*.exe", "PathOfExile*.exe"), ("EXE", "*.exe"), ("*", "*.*")])
        if not path:
            return
        if not os.path.exists(path):
            return
        self.user["game_exe"] = path
        core.save_user_settings(self.user)
        if self.hw is None:
            self.hw = {}
        self.hw["game_exe"] = path
        core.GAME_EXE = path
        self._refresh_current()
        self._set_status(ui.tr(self.lang, "st_game") + ": " + path, self.T["GOOD"])

    def _auto_game_exe(self):
        self.user.pop("game_exe", None)
        core.save_user_settings(self.user)
        exe = hwdetect.find_game_exe()
        if self.hw is None:
            self.hw = {}
        self.hw["game_exe"] = exe
        core.GAME_EXE = exe or ""
        self._refresh_current()
        self._set_status(ui.tr(self.lang, "st_game") + ": " + (exe or ui.tr(self.lang, "not_found")), self.T["GOOD"] if exe else self.T["WARN"])

    def _save_hw_report(self):
        """Сохранить отчёт «железо → рекомендация» в папку данных (для проверки автоподбора на разных ПК)."""
        lang = self.lang
        try:
            d = tempfile.mkdtemp(prefix="poe2opt_hw_") if self.selftest else core.DATA_DIR
            p = hwdetect.save_report(d, self.hw)
        except Exception as e:  # noqa: BLE001
            self._set_status(ui.tr(lang, "hw_report_err", err=e), self.T["BAD"])
            if not self.selftest:
                messagebox.showerror(ui.tr(lang, "set_hw_report"), ui.tr(lang, "hw_report_err", err=e), parent=self)
            return None
        if not self.selftest:
            core.log_write(f"## {core.now()} — hardware report\n\n- Сохранён отчёт: `{p}` "
                           f"(профиль: {self._auto_rec()[0]}, рендерер: {self._rec_renderer()[0]})\n\n")
        self._set_status(ui.tr(lang, "hw_report_ok", path=p), self.T["GOOD"])
        self._sound("ok")
        if not self.selftest:
            messagebox.showinfo(ui.tr(lang, "set_hw_report"), ui.tr(lang, "hw_report_saved", path=p), parent=self)
        return p

    def _copy_hw_report(self):
        """Скопировать текстовый отчёт железа в буфер (для багрепорта без сохранения файла)."""
        lang = self.lang
        try:
            hw = self.hw or hwdetect.detect_hardware()
            txt = hwdetect.report_text(hw, lang)
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.update()
        except Exception as e:  # noqa: BLE001
            self._set_status(ui.tr(lang, "hw_report_err", err=e), self.T["BAD"])
            return ""
        self._set_status(ui.tr(lang, "hw_copy_ok"), self.T["GOOD"])
        self._sound("ok")
        return txt

    def _open_path(self, path):
        try:
            if os.path.exists(path):
                os.startfile(path)
        except OSError as e:
            self._set_status(str(e), self.T["BAD"])

    def _check_update(self):
        lang = self.lang
        msg = ui.tr(lang, "set_up_to_date", v=core.APP_VERSION)
        self._set_status(msg, self.T["ACCENT"])
        if self.selftest:
            return
        if messagebox.askyesno(ui.tr(lang, "set_update"), msg + "\n\n" + ui.tr(lang, "set_update_go"), parent=self):
            try:
                webbrowser.open(core.RELEASES_URL)
            except Exception as e:  # noqa: BLE001
                self._set_status(str(e), self.T["BAD"])

    # ---- твики Windows (через tweaks.py, если доступен)
    def _tw_status_async(self):
        if tweaks is None:
            self._tw_show({"error": ui.tr(self.lang, "tw_none")})
            return
        if self.tw_busy:
            return
        self.tw_busy = True

        def work():
            try:
                self.tw_q.put(("status", tweaks.status(self.tw_scenario), None))
            except Exception as e:  # noqa: BLE001
                self.tw_q.put(("status", None, str(e)))
        threading.Thread(target=work, daemon=True).start()
        self.after(100, self._tw_poll)

    def _tw_show(self, item):
        lang, T = self.lang, self.T
        try:
            if item.get("error"):
                txt, col = ui.tr(lang, "tw_err", err=item["error"]), T["BAD"]
            else:
                yn = lambda v: ui.tr(lang, "yes") if v else ui.tr(lang, "no")  # noqa: E731
                gm = item.get("game_mode")
                plan = item.get("power_plan") or "—"
                mm = re.search(r"\(([^()]+)\)\s*$", plan)
                if mm:
                    plan = mm.group(1)
                txt = ui.tr(lang, "tw_status", gm=yn(gm == 1) + ("" if gm is not None else " (—)"),
                            dvr=yn(item.get("game_dvr") == 0), cap=yn(item.get("app_capture") == 0),
                            plan=plan)
                # для сценария «Карбон» показываем, сколько служб уже отключено
                svc = item.get("services") or {}
                if svc.get("total"):
                    txt += " · " + ui.tr(lang, "tw_svc_status", ok=svc.get("ok", 0), total=svc.get("total", 0))
                    if svc.get("changed"):
                        txt += " (" + ", ".join(svc["changed"][:6]) + \
                               (" …" if len(svc["changed"]) > 6 else "") + ")"
                if svc.get("need_admin"):
                    txt += " · " + ui.tr(lang, "tw_no_admin")
                col = T["MUTED"]
            if hasattr(self, "lbl_tw") and self.lbl_tw.winfo_exists():
                self.lbl_tw.configure(text=txt, fg=col)
        except tk.TclError:
            pass

    def _tw_poll(self):
        try:
            while True:
                action, res, err = self.tw_q.get_nowait()
                self.tw_busy = False
                if action == "status":
                    self._tw_show(res if not err else {"error": err})
                else:
                    self._tw_done(action, res, err)
                    return
        except queue.Empty:
            pass
        if self.tw_busy:
            self.after(120, self._tw_poll)

    def _game_running(self):
        """True — процесс игры запущен (твики Windows можно применять без остановки игры)."""
        try:
            return bool(self._game_pids())
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    def _tw_elevate():
        """Перезапуск программы от имени администратора (нужно для сценария «Карбон»)."""
        import ctypes
        import sys as _sys
        if getattr(_sys, "frozen", False):  # PyInstaller onefile
            exe, params = _sys.executable, ""
        else:
            exe = _sys.executable
            params = " ".join('"%s"' % a for a in _sys.argv)
        try:
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
            return int(rc) > 32
        except Exception:  # noqa: BLE001
            return False

    def _tw_action(self, action):
        lang = self.lang
        if tweaks is None:
            messagebox.showerror(ui.tr(lang, "set_tweaks"), ui.tr(lang, "tw_none"), parent=self)
            return
        scen = getattr(self, "tw_scenario", "turbo")
        if action == "apply":
            # подтверждение зависит от сценария (carbon отключает службы)
            key = "tw_confirm_carbon" if scen == "carbon" else "tw_confirm"
            msg = ui.tr(lang, key)
            if self._game_running():
                msg += "\n\n" + ui.tr(lang, "tw_in_game")
            if not messagebox.askyesno(ui.tr(lang, "set_tweaks"), msg, parent=self):
                return
            # «Карбон» пишет в HKLM — без админа ничего не меняем (иначе откат был бы неполным)
            if scen == "carbon" and not tweaks.is_admin():
                if messagebox.askyesno(ui.tr(lang, "set_tweaks"), ui.tr(lang, "tw_admin"), parent=self):
                    if self._tw_elevate():
                        self.destroy()
                    else:
                        messagebox.showwarning(ui.tr(lang, "set_tweaks"),
                                               ui.tr(lang, "tw_no_admin"), parent=self)
                return
        elif action == "rollback":
            if not messagebox.askyesno(ui.tr(lang, "set_tweaks"), ui.tr(lang, "tw_rb_confirm"), parent=self):
                return
        else:
            self._tw_status_async()
            return
        if self.tw_busy:
            return
        self.tw_busy = True
        self._progress_start(None)
        self._set_status(ui.tr(lang, "status_applying"), self.T["ACCENT"])

        def work():
            try:
                res = tweaks.apply_all(scen) if action == "apply" else tweaks.rollback()
                self.tw_q.put((action, res, None))
            except Exception as e:  # noqa: BLE001
                self.tw_q.put((action, None, str(e)))
        threading.Thread(target=work, daemon=True).start()
        self.after(150, self._tw_poll)

    def _tw_done(self, action, res, err):
        self._progress_stop()
        lang = self.lang
        if err or res is None:
            self._sound("err")
            messagebox.showerror(ui.tr(lang, "set_tweaks"), ui.tr(lang, "tw_err", err=err or "?"), parent=self)
            self._tw_status_async()
            return
        if res.get("needs_admin"):
            self._sound("err")
            messagebox.showwarning(ui.tr(lang, "set_tweaks"), ui.tr(lang, "tw_no_admin"), parent=self)
            self._tw_status_async()
            return
        if action == "apply":
            n = len(res.get("changed", []))
            errs = res.get("errors") or []
            txt = ui.tr(lang, "tw_done", n=n) + ("\n" + "\n".join(str(e.get("name", "")) + ": " + str(e.get("error", "")) for e in errs) if errs else "")
            (messagebox.showwarning if errs else messagebox.showinfo)(ui.tr(lang, "set_tweaks"), txt, parent=self)
            self._set_status(ui.tr(lang, "tw_done", n=n), self.T["GOOD"] if not errs else self.T["WARN"])
        else:
            n = len(res.get("restored", []))
            messagebox.showinfo(ui.tr(lang, "set_tweaks"), ui.tr(lang, "tw_rb_done", n=n), parent=self)
            self._set_status(ui.tr(lang, "tw_rb_done", n=n), self.T["GOOD"])
        self._sound("ok")
        self._tw_status_async()

    def _build_settings(self, f):
        T, lang = self.T, self.lang
        sf = ui.ScrollFrame(f, T)
        sf.pack(fill="both", expand=True)
        p = sf.inner
        # ---- Интерфейс
        o, c = ui.card(p, T)
        o.pack(fill="x", pady=(0, 8))
        ui.section(c, ui.tr(lang, "p_settings"), T).pack(fill="x", padx=14, pady=(10, 6))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=4)
        tk.Label(r, text=ui.tr(lang, "set_lang"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28, anchor="w").pack(side="left")
        ui.OrnateButton(r, "RU", lambda: self._change_lang("ru"), kind="primary" if lang == "ru" else "secondary",
                        width=74, height=34).pack(side="left", padx=(0, 6))
        ui.OrnateButton(r, "EN", lambda: self._change_lang("en"), kind="primary" if lang == "en" else "secondary",
                        width=74, height=34).pack(side="left")
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=4)
        tk.Label(r, text=ui.tr(lang, "set_theme"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28, anchor="w").pack(side="left")
        for tname in ui.THEME_ORDER:
            ui.OrnateButton(r, ui.THEMES[tname]["title"].get(lang, tname), lambda t=tname: self._change_theme(t),
                            kind="primary" if self.theme_name == tname else "secondary",
                            width=int(150 * self.sc), height=34).pack(side="left", padx=(0, 6))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(4, 10))
        sound_on = bool(self.user.get("sound", True))
        tk.Label(r, text=ui.tr(lang, "set_sound"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28, anchor="w").pack(side="left")
        ui.OrnateButton(r, ui.tr(lang, "on") if sound_on else ui.tr(lang, "off"), self._toggle_sound,
                        kind="primary" if sound_on else "secondary", width=90, height=34).pack(side="left")
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(0, 10))
        ova = bool(self.user.get("overlay_auto", True))
        tk.Label(r, text=ui.tr(lang, "set_overlay_auto"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28,
                 anchor="w").pack(side="left")
        ui.OrnateButton(r, ui.tr(lang, "on") if ova else ui.tr(lang, "off"), self._toggle_overlay_auto,
                        kind="primary" if ova else "secondary", width=90, height=34).pack(side="left")
        tk.Label(r, text=ui.tr(lang, "set_overlay_auto_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9),
                 anchor="w").pack(side="left", padx=10)
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(0, 10))
        smp = self._simple_mode()
        tk.Label(r, text=ui.tr(lang, "set_simple"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28,
                 anchor="w").pack(side="left")
        ui.OrnateButton(r, ui.tr(lang, "on") if smp else ui.tr(lang, "off"), self._toggle_simple,
                        kind="primary" if smp else "secondary", width=90, height=34).pack(side="left")
        tk.Label(r, text=ui.tr(lang, "set_simple_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9),
                 anchor="w").pack(side="left", padx=10)
        # ---- Горячие клавиши и предупреждение о низком FPS (задачи 3/4)
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=4)
        tk.Label(r, text=ui.tr(lang, "set_hk_ovl"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28,
                 anchor="w").pack(side="left")
        hk_opts = list(ovl.OVL_HOTKEY_OPTS)
        hk_cur = self.user.get("ovl_hotkey")
        hk_var = tk.StringVar(value=hk_cur if hk_cur in hk_opts else hk_opts[0])
        hk_cb = ttk.Combobox(r, textvariable=hk_var, values=hk_opts, state="readonly", width=13,
                             font=ui.font("body", 9))
        hk_cb.pack(side="left", padx=(0, 10))
        hk_cb.bind("<<ComboboxSelected>>", lambda e: self._set_hotkey("ovl_hotkey", hk_var.get()))
        tk.Label(r, text=ui.tr(lang, "set_hk_win"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10),
                 anchor="w").pack(side="left", padx=(0, 6))
        wk_opts = list(ovl.WIN_HOTKEY_OPTS)
        wk_cur = self.user.get("window_hotkey")
        wk_var = tk.StringVar(value=wk_cur if wk_cur in wk_opts else wk_opts[0])
        wk_cb = ttk.Combobox(r, textvariable=wk_var, values=wk_opts, state="readonly", width=13,
                             font=ui.font("body", 9))
        wk_cb.pack(side="left")
        wk_cb.bind("<<ComboboxSelected>>", lambda e: self._set_hotkey("window_hotkey", wk_var.get()))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(4, 10))
        tk.Label(r, text=ui.tr(lang, "set_warn_fps"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10), width=28,
                 anchor="w").pack(side="left")
        warn_vals = [0, 30, 45, 60]
        warn_opts = [ui.tr(lang, "off"), "30 FPS", "45 FPS", "60 FPS"]
        try:
            warn_cur = int(float(self.user.get("warn_below_fps", 0) or 0))
        except (TypeError, ValueError):
            warn_cur = 0
        warn_var = tk.StringVar(value=warn_opts[warn_vals.index(warn_cur)] if warn_cur in warn_vals else warn_opts[0])
        warn_cb = ttk.Combobox(r, textvariable=warn_var, values=warn_opts, state="readonly", width=13,
                               font=ui.font("body", 9))
        warn_cb.pack(side="left", padx=(0, 10))
        warn_cb.bind("<<ComboboxSelected>>", lambda e: self._set_warn_fps(warn_var.get(), warn_opts))
        tk.Label(r, text=ui.tr(lang, "set_warn_fps_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9),
                 anchor="w").pack(side="left")
        # ---- Пути
        o, c = ui.card(p, T)
        o.pack(fill="x", pady=(0, 8))
        ui.section(c, ui.tr(lang, "set_game"), T).pack(fill="x", padx=14, pady=(10, 4))
        exe = (self.hw or {}).get("game_exe") or ""
        tk.Label(c, text=exe or ui.tr(lang, "not_found"), bg=T["PANEL"], fg=T["FG"] if exe else T["WARN"], font=ui.font("mono", 9),
                 anchor="w", justify="left", wraplength=int(860 * self.sc)).pack(fill="x", padx=14)
        tk.Label(c, text=ui.tr(lang, "set_game_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w").pack(fill="x", padx=14, pady=(2, 6))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(0, 6))
        ui.OrnateButton(r, ui.tr(lang, "set_browse"), self._pick_game_exe, kind="secondary", width=150, height=34).pack(side="left", padx=(0, 6))
        ui.OrnateButton(r, ui.tr(lang, "set_auto"), self._auto_game_exe, kind="secondary", width=110, height=34).pack(side="left", padx=(0, 6))
        ui.OrnateButton(r, ui.tr(lang, "set_open_folder"), lambda: self._open_path(os.path.dirname(exe) if exe else ""),
                        kind="ghost", width=170, height=34).pack(side="left")
        tk.Label(c, text=ui.tr(lang, "set_cfg"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w").pack(fill="x", padx=14, pady=(6, 0))
        ui.autowrap(tk.Label(c, text=core.CONFIG_PATH, bg=T["PANEL"], fg=T["FG"], font=ui.font("mono", 9), anchor="w", justify="left",
                             wraplength=int(860 * self.sc)), pad=34).pack(fill="x", padx=14)
        ui.OrnateButton(c, ui.tr(lang, "set_open_folder"), lambda: self._open_path(os.path.dirname(core.CONFIG_PATH)),
                        kind="ghost", width=170, height=34).pack(anchor="w", padx=14, pady=(4, 10))
        # ---- Журналы
        o, c = ui.card(p, T)
        o.pack(fill="x", pady=(0, 8))
        ui.section(c, ui.tr(lang, "set_logs"), T).pack(fill="x", padx=14, pady=(10, 6))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(0, 10))
        ui.OrnateButton(r, ui.tr(lang, "set_open_log"), lambda: self._open_path(core.LOG_PATH), kind="secondary",
                        width=int(230 * self.sc), height=34).pack(side="left", padx=(0, 6))
        ui.OrnateButton(r, ui.tr(lang, "set_open_dir"), lambda: self._open_path(core.DATA_DIR), kind="secondary",
                        width=int(190 * self.sc), height=34).pack(side="left")
        tk.Label(r, text=core.DATA_DIR, bg=T["PANEL"], fg=T["MUTED"], font=ui.font("mono", 8)).pack(side="left", padx=10)
        r2 = tk.Frame(c, bg=T["PANEL"])
        r2.pack(fill="x", padx=14, pady=(0, 10))
        ui.OrnateButton(r2, ui.tr(lang, "set_hw_report"), self._save_hw_report, kind="secondary",
                        width=int(220 * self.sc), height=34).pack(side="left")
        ui.OrnateButton(r2, ui.tr(lang, "hw_copy"), self._copy_hw_report, kind="secondary",
                        width=int(170 * self.sc), height=34).pack(side="left", padx=(6, 0))
        tk.Label(r2, text=ui.tr(lang, "set_hw_report_hint"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9),
                 anchor="w", justify="left", wraplength=int(360 * self.sc)).pack(side="left", padx=10)
        # ---- Обновления
        o, c = ui.card(p, T)
        o.pack(fill="x", pady=(0, 8))
        ui.section(c, ui.tr(lang, "set_update"), T).pack(fill="x", padx=14, pady=(10, 6))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(r, text=f"{ui.tr(lang, 'app_title')} {core.APP_VERSION}", bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 10),
                 width=28, anchor="w").pack(side="left")
        ui.OrnateButton(r, ui.tr(lang, "set_check_update"), self._check_update, kind="secondary",
                        width=int(210 * self.sc), height=34).pack(side="left")
        # ---- Твики Windows
        o, c = ui.card(p, T)
        o.pack(fill="x", pady=(0, 8))
        ui.section(c, ui.tr(lang, "set_tweaks"), T).pack(fill="x", padx=14, pady=(10, 4))
        # выбор сценария: Турбо (80 FPS) / Карбон (максимум)
        rsc = tk.Frame(c, bg=T["PANEL"])
        rsc.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(rsc, text=ui.tr(lang, "tw_scen"), bg=T["PANEL"], fg=T["FG"],
                 font=ui.font("body", 10, bold=True)).pack(side="left", padx=(0, 12))
        self.tw_sc_buttons = {}
        for skey in ("turbo", "carbon"):
            btn = ui.OrnateButton(rsc, ui.tr(lang, "tw_sc_" + skey),
                                  lambda k=skey: self._tw_set_scenario(k),
                                  kind="primary" if self.tw_scenario == skey else "secondary",
                                  width=int(200 * self.sc), height=34)
            btn.pack(side="left", padx=(0, 6))
            self.tw_sc_buttons[skey] = btn
        self.lbl_tw_note = tk.Label(c, text=ui.tr(lang, "tw_sc_" + self.tw_scenario + "_note"),
                                    bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                                    justify="left", wraplength=int(860 * self.sc))
        self.lbl_tw_note.pack(fill="x", padx=14, pady=(2, 6))
        tk.Label(c, text=ui.tr(lang, "tw_desc"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                 justify="left", wraplength=int(860 * self.sc)).pack(fill="x", padx=14)
        self.lbl_tw = tk.Label(c, text="…", bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w",
                               justify="left", wraplength=int(860 * self.sc))
        self.lbl_tw.pack(fill="x", padx=14, pady=(4, 4))
        r = tk.Frame(c, bg=T["PANEL"])
        r.pack(fill="x", padx=14, pady=(0, 10))
        self.btn_tw_apply = ui.OrnateButton(r, ui.tr(lang, "set_tw_apply"), lambda: self._tw_action("apply"),
                                            kind="primary", width=int(180 * self.sc), height=34)
        self.btn_tw_apply.pack(side="left", padx=(0, 6))
        ui.OrnateButton(r, ui.tr(lang, "set_tw_rollback"), lambda: self._tw_action("rollback"), kind="secondary",
                        width=int(190 * self.sc), height=34).pack(side="left", padx=(0, 6))
        ui.OrnateButton(r, ui.tr(lang, "set_tw_refresh"), lambda: self._tw_action("status"), kind="ghost",
                        width=int(110 * self.sc), height=34).pack(side="left")
        if tweaks is None:
            self._tw_show({"error": ui.tr(lang, "tw_none")})
        elif not self.selftest:
            self._tw_status_async()

    def _tw_set_scenario(self, key):
        """Переключает сценарий твиков (turbo|carbon) и перерисовывает кнопки/описание."""
        if key not in ("turbo", "carbon") or key == self.tw_scenario:
            return
        self.tw_scenario = key
        self.user["tw_scenario"] = key
        core.save_user_settings(self.user)
        lang = self.lang
        for k, btn in (getattr(self, "tw_sc_buttons", {}) or {}).items():
            btn.kind = "primary" if k == key else "secondary"
            btn._draw()
        if getattr(self, "lbl_tw_note", None) is not None:
            self.lbl_tw_note.configure(text=ui.tr(lang, "tw_sc_" + key + "_note"))
        self._sound("click")
        self._tw_status_async()

    # ------------------------------------------------------------ ДОНАТ
    def _build_donate(self, f):
        T, lang = self.T, self.lang
        o, c = ui.card(f, T)
        o.pack(fill="x")
        inner = tk.Frame(c, bg=T["PANEL"])
        inner.pack(fill="x", padx=28, pady=22)
        ui.section(inner, ui.tr(lang, "p_donate"), T).pack(fill="x")
        tk.Label(inner, text=ui.tr(lang, "don_text"), bg=T["PANEL"], fg=T["FG"], font=ui.font("body", 11), justify="left",
                 anchor="w", wraplength=int(820 * self.sc)).pack(fill="x", pady=(12, 14))
        o2, card_in = ui.card(inner, T, bg_key="PANEL2")
        o2.pack(fill="x", pady=(0, 10))
        tk.Label(card_in, text=ui.tr(lang, "don_card"), bg=T["PANEL2"], fg=T["MUTED"], font=ui.font("body", 9), anchor="w").pack(
            fill="x", padx=14, pady=(12, 4))
        self.link_var = tk.StringVar(value=core.DONATE_URL)
        ent = tk.Entry(card_in, textvariable=self.link_var, font=ui.font("mono", 11), state="readonly", readonlybackground=T["BG2"],
                       fg=T["ACCENT_HI"], relief="flat", insertbackground=T["FG"], bd=0)
        ent.pack(fill="x", padx=14, ipady=6, pady=(0, 10))
        row = tk.Frame(card_in, bg=T["PANEL2"])
        row.pack(fill="x", padx=14, pady=(0, 12))
        ui.OrnateButton(row, "♥  " + ui.tr(lang, "don_open"), self._open_donate, kind="primary",
                        width=int(250 * self.sc), height=40).pack(side="left")
        ui.OrnateButton(row, ui.tr(lang, "don_copy"), self._copy_donate, kind="secondary",
                        width=int(190 * self.sc), height=40).pack(side="left", padx=(8, 0))
        self.lbl_donate_status = tk.Label(row, text="", bg=T["PANEL2"], fg=T["GOOD"], font=ui.font("body", 9))
        self.lbl_donate_status.pack(side="left", padx=(12, 0))
        tk.Label(inner, text=ui.tr(lang, "don_thanks"), bg=T["PANEL"], fg=T["MUTED"], font=ui.font("body", 9), justify="left",
                 anchor="w", wraplength=int(820 * self.sc)).pack(fill="x")

    def _open_donate(self):
        try:
            webbrowser.open(core.DONATE_URL)
            if hasattr(self, "lbl_donate_status"):
                self.lbl_donate_status.configure(text=ui.tr(self.lang, "don_opened"), fg=self.T["GOOD"])
        except Exception as e:  # noqa: BLE001
            if hasattr(self, "lbl_donate_status"):
                self.lbl_donate_status.configure(text=ui.tr(self.lang, "don_fail", e=e), fg=self.T["BAD"])

    def _copy_donate(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(core.DONATE_URL)
            self.update()
            if hasattr(self, "lbl_donate_status"):
                self.lbl_donate_status.configure(text=ui.tr(self.lang, "don_copied"), fg=self.T["GOOD"])
        except tk.TclError:
            pass

    # ------------------------------------------------------------ ИГРА
    @staticmethod
    def _game_pids():
        pids = []
        for name in core.GAME_PROCESSES:
            try:
                out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                                     capture_output=True, timeout=10, creationflags=CREATE_NO_WINDOW).stdout
            except Exception:  # noqa: BLE001
                continue
            for row in csv.reader(_decode(out).splitlines()):
                if len(row) >= 2 and row[0].strip().lower() == name.lower():
                    try:
                        pids.append(int(row[1]))
                    except ValueError:
                        pass
        return pids

    @staticmethod
    def _close_game():
        for pid in App._game_pids():
            try:
                subprocess.run(["taskkill", "/PID", str(pid)], capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW)
            except Exception:  # noqa: BLE001
                pass
        for _ in range(40):
            if not App._game_pids():
                return True
            time.sleep(0.75)
        return False

    def _ensure_game_closed(self, interactive=True):
        pids = self._game_pids()
        if not pids:
            return True
        if not interactive:
            return False
        lang = self.lang
        ans = messagebox.askyesnocancel(ui.tr(lang, "game_running_q").split("\n")[0],
                                        ui.tr(lang, "game_running_q", pids=", ".join(map(str, pids))), parent=self)
        if ans is None:
            return False
        if ans is False:
            return True
        self._set_status(ui.tr(lang, "closing_game"), self.T["WARN"])
        self._progress_start(None)
        self.update_idletasks()
        ok = self._close_game()
        self._progress_stop()
        if ok:
            self._gpids = []
            self._gpids_ready = False
            self._set_status(ui.tr(lang, "game_closed"), self.T["MUTED"])
            return True
        messagebox.showwarning(ui.tr(lang, "closing_game"), ui.tr(lang, "game_not_closed"), parent=self)
        return False

    def _game_pids_async(self):
        """Фоновый опрос tasklist: результат кладётся в _gpids_q, GUI не подвисает."""
        if self._gpids_busy:
            return
        self._gpids_busy = True

        def work():
            try:
                self._gpids_q.put((self._game_pids(), None))
            except Exception as e:  # noqa: BLE001
                self._gpids_q.put(([], str(e)))
        threading.Thread(target=work, daemon=True).start()

    def _tick_game_status(self):
        # опрос процессов игры идёт в фоне (tasklist на UI-потоке подвешивал окно каждые 3 с)
        delay = 3000
        if not self._gpids_ready:
            self._game_pids_async()
            delay = 350
        try:
            while True:
                pids, _err = self._gpids_q.get_nowait()
                self._gpids_busy = False
                self._gpids = pids or []
                self._gpids_ready = True
        except queue.Empty:
            pass
        try:
            self._refresh_chips()
            if hasattr(self, "lbl_home_warn") and self.lbl_home_warn.winfo_exists():
                if self._gpids:
                    self.lbl_home_warn.configure(text="⚠ " + ui.tr(self.lang, "game_warn"))
                else:
                    self.lbl_home_warn.configure(text="")
            if self._gpids_ready and self.page == "home" and getattr(self, "home_status_lbls", None):
                for key in ("profile", "cfg"):
                    lbl = self.home_status_lbls.get(key)
                    if lbl is not None and lbl.winfo_exists():
                        txt, color = self._status_value(key)
                        lbl.configure(text=txt, fg=color)
        except tk.TclError:
            pass
        # автооверлей: игра запустилась — показать оверлей; вышла — спрятать (если включено в настройках)
        if self._gpids_ready and not self.selftest and bool(self.user.get("overlay_auto", True)):
            try:
                if self._gpids:
                    if not self._auto_ovl_on:
                        o = self._ensure_overlay()
                        if not o.visible:
                            o.show()
                            o.lift()
                        self._auto_ovl_on = True
                        self._set_status(ui.tr(self.lang, "overlay_auto_on"), self.T["GOOD"])
                elif self._auto_ovl_on:
                    self._auto_ovl_on = False
                    if self.ovl is not None and self.ovl.visible:
                        self.ovl.hide()
                        self._set_status(ui.tr(self.lang, "overlay_off"), self.T["MUTED"])
            except Exception as e:  # noqa: BLE001
                self._log_overlay_error("auto", e)
        elif not bool(self.user.get("overlay_auto", True)) and self._auto_ovl_on:
            self._auto_ovl_on = False
        try:
            self.after(delay, self._tick_game_status)
        except tk.TclError:
            pass

    def _launch_game(self):
        if self._game_pids():
            messagebox.showinfo(ui.tr(self.lang, "bench_launch"), ui.tr(self.lang, "game_running", pid=self._game_pids()[0]), parent=self)
            return
        exe = (self.hw or {}).get("game_exe") or core.GAME_EXE
        if not exe or not os.path.exists(exe):
            exe = filedialog.askopenfilename(parent=self, title=ui.tr(self.lang, "set_game"),
                                             filetypes=[("PathOfExile*.exe", "PathOfExile*.exe"), ("EXE", "*.exe")])
            if not exe or not os.path.exists(exe):
                return
            self.user["game_exe"] = exe
            core.save_user_settings(self.user)
            core.GAME_EXE = exe
            if self.hw is not None:
                self.hw["game_exe"] = exe
        try:
            os.startfile(exe)
            self._gpids_ready = False  # быстрее подхватить запуск: чипы и автооверлей обновятся через ~0.4 с
            self._set_status(ui.tr(self.lang, "bench_launch") + "…", self.T["ACCENT"])
        except OSError as e:
            messagebox.showerror(ui.tr(self.lang, "bench_launch"), str(e), parent=self)

    def _launch_game_verified(self, backup_path=None):
        """Запуск после Apply с проверкой старта: core следит за процессом/окном и сам откатывает конфиг при раннем крахе."""
        lang = self.lang
        exe = (self.hw or {}).get("game_exe") or core.GAME_EXE
        if not exe or not os.path.exists(exe):
            self._launch_game()
            return
        self._gpids_ready = False  # быстрее подхватить запуск (чипы/автооверлей)
        self._set_status(ui.tr(lang, "lv_checking"), self.T["ACCENT"])

        def window_present():
            try:
                import ctypes as _ct
                return bool(_ct.windll.user32.FindWindowW(None, "Path of Exile 2"))
            except Exception:  # noqa: BLE001
                return None

        def work():
            try:
                r = core.launch_and_verify(exe, timeout=75, stable=18, poll=1.0,
                                           window=window_present,
                                           backup_path=backup_path, auto_rollback=True)
            except Exception as e:  # noqa: BLE001
                r = {"status": "error", "ok": False, "error": str(e), "rolled_back": False}
            self.after(0, lambda: self._launch_verify_done(r))

        threading.Thread(target=work, daemon=True).start()

    def _launch_verify_done(self, r):
        lang = self.lang
        st = (r or {}).get("status")
        if st in ("ok", "already_running"):
            self._sound("ok")
            self._set_status(ui.tr(lang, "lv_ok"), self.T["GOOD"])
        elif st == "crashed":
            self._sound("err")
            self._set_status(ui.tr(lang, "lv_crashed_rb"), self.T["BAD"])
            messagebox.showerror(ui.tr(lang, "lv_title"), ui.tr(lang, "lv_crashed_rb"), parent=self)
            self._reload_everything()
        elif st == "no_process":
            self._sound("err")
            self._set_status(ui.tr(lang, "lv_no_process_rb"), self.T["BAD"])
            messagebox.showerror(ui.tr(lang, "lv_title"), ui.tr(lang, "lv_no_process_rb"), parent=self)
            self._reload_everything()
        else:  # inconclusive / launch_error / error
            msg = ui.tr(lang, "lv_inconclusive")
            if (r or {}).get("error"):
                msg += "\n" + str(r["error"])
            self._set_status(msg, self.T["WARN"])
            messagebox.showwarning(ui.tr(lang, "lv_title"), msg, parent=self)

    # ------------------------------------------------------------ ДЕЙСТВИЯ
    def _do_apply(self, interactive=True):
        # диалоги можно вызвать и из OrnateButton (передаётся event?) — команда без аргументов
        if interactive is not True:
            interactive = True
        lang, T = self.lang, self.T
        if self._busy:
            return None
        if not self.cfg_ok:
            if interactive and not self.selftest:
                messagebox.showerror(ui.tr(lang, "btn_optimize"), ui.tr(lang, "cfg_missing_hint") + "\n" + core.CONFIG_PATH, parent=self)
            return None
        diff = self._diff_pending()
        if not diff:
            self._set_status(ui.tr(lang, "applied_none"), T["MUTED"])
            if not self.selftest:
                msg = ui.tr(lang, "applied_none")
                exe = (self.hw or {}).get("game_exe") or core.GAME_EXE
                running = self._game_pids()
                if running:
                    messagebox.showinfo(ui.tr(lang, "btn_optimize"), msg + "\n\n" + ui.tr(lang, "game_warn"), parent=self)
                elif exe and os.path.exists(exe):
                    if messagebox.askyesno(ui.tr(lang, "btn_optimize"),
                                           msg + "\n\n" + ui.tr(lang, "applied_launch_q"), parent=self):
                        self._launch_game()
                else:
                    messagebox.showinfo(ui.tr(lang, "btn_optimize"), msg, parent=self)
            return {"applied": [], "unchanged": True}
        changes = [(s["sec"], s["key"], new) for s, _, new in diff]
        eff = self._eff_profile()
        ptitle = core.PROFILES_DATA["profiles"][eff]["title"].get(lang, eff)
        cl_txt = core.CLARITY_PRESETS.get(self.clarity, {}).get("title", {}).get(lang, ui.tr(lang, "clarity_custom"))
        if self.selftest:
            return core.apply_values(changes, source=f"gui:{eff}" + ("" if self.clarity in core.CLARITY_PRESETS else "+custom"))
        if interactive:
            if not messagebox.askyesno(ui.tr(lang, "apply_confirm_title"),
                                       ui.tr(lang, "apply_confirm", profile=ptitle, clarity=cl_txt, n=len(diff)), parent=self):
                return None
            if self._game_pids() and not self._ensure_game_closed(True):
                return None
        self._busy = True
        self._progress_start(None)
        self._set_status(ui.tr(lang, "status_applying"), T["ACCENT"])

        def work():
            try:
                res = core.apply_values(changes, source=f"gui:{eff}" + ("" if self.clarity in core.CLARITY_PRESETS else "+custom"))
                self._apply_q.put((res, None))
            except Exception as e:  # noqa: BLE001
                self._apply_q.put((None, str(e)))
        threading.Thread(target=work, daemon=True).start()
        self.after(100, self._poll_apply_q)
        return None

    def _poll_apply_q(self):
        try:
            res, err = self._apply_q.get_nowait()
        except queue.Empty:
            if self._busy:
                self.after(100, self._poll_apply_q)
            return
        self._busy = False
        self._progress_stop()
        lang = self.lang
        if err or res is None:
            self._sound("err")
            self._set_status(ui.tr(lang, "apply_error", err=err or "?"), self.T["BAD"])
            if not self.selftest:
                messagebox.showerror(ui.tr(lang, "btn_optimize"), ui.tr(lang, "apply_error", err=err or "?"), parent=self)
        elif res.get("unchanged"):
            self._set_status(ui.tr(lang, "applied_none"), self.T["MUTED"])
            if not self.selftest:
                exe = (self.hw or {}).get("game_exe") or core.GAME_EXE
                if exe and os.path.exists(exe) and not self._game_pids():
                    if messagebox.askyesno(ui.tr(lang, "btn_optimize"),
                                           ui.tr(lang, "applied_none") + "\n\n" + ui.tr(lang, "applied_launch_q"),
                                           parent=self):
                        self._launch_game()
        else:
            n = len(res["applied"])
            self._sound("ok")
            self._set_status(ui.tr(lang, "applied_ok", n=n, backup=os.path.basename(res["backup"] or "")), self.T["GOOD"])
            if not self.selftest:
                msg = ui.tr(lang, "applied_ok", n=n, backup=os.path.basename(res["backup"] or "")) + "\n" + ui.tr(lang, "applied_undo_hint")
                exe = (self.hw or {}).get("game_exe") or core.GAME_EXE
                if self._game_pids():
                    msg += "\n\n" + ui.tr(lang, "game_warn")
                    messagebox.showinfo(ui.tr(lang, "btn_optimize"), msg, parent=self)
                elif exe and os.path.exists(exe):
                    if messagebox.askyesno(ui.tr(lang, "btn_optimize"), msg + "\n\n" + ui.tr(lang, "applied_launch_q"),
                                           parent=self):
                        self._launch_game_verified(res.get("backup"))
                else:
                    messagebox.showinfo(ui.tr(lang, "btn_optimize"), msg, parent=self)
        self._reload_everything()

    def _do_rollback(self):
        lang, T = self.lang, self.T
        b = core.last_backup()
        if not b:
            messagebox.showinfo(ui.tr(lang, "btn_rollback"), ui.tr(lang, "rollback_none"), parent=self)
            return
        if not messagebox.askyesno(ui.tr(lang, "btn_rollback"), ui.tr(lang, "rollback_confirm", name=os.path.basename(b)), parent=self):
            return
        if self._game_pids() and not self._ensure_game_closed(True):
            return
        if not os.path.exists(b):
            # state указывает на отсутствующий файл — попробуем самый свежий из списка
            bk = core.list_backups()
            if bk:
                b = bk[0]["path"]
        res = core.rollback_to(b)
        if res.get("ok"):
            self._sound("ok")
            msg = ui.tr(lang, "rollback_ok", ok=True)
            self._set_status(msg, T["GOOD"])
            messagebox.showinfo(ui.tr(lang, "btn_rollback"), msg, parent=self)
        else:
            self._sound("err")
            messagebox.showerror(ui.tr(lang, "btn_rollback"), res.get("reason") or "?", parent=self)
        self._reload_everything()

    def _do_verify(self):
        lang, T = self.lang, self.T
        lines, problems = core.verify_problems()
        if problems == 0:
            msg = ui.tr(lang, "verify_ok") + "\n\n" + "\n".join(lines[-5:])
            self._set_status(ui.tr(lang, "verify_ok"), T["GOOD"])
            self._sound("ok")
        else:
            msg = ui.tr(lang, "verify_bad", n=problems) + "\n\n" + "\n".join(lines[:25])
            self._set_status(ui.tr(lang, "verify_bad", n=problems), T["BAD"])
            self._sound("err")
        if not self.selftest:
            (messagebox.showinfo if problems == 0 else messagebox.showwarning)(ui.tr(lang, "verify_title"), msg, parent=self)
        return lines, problems

    # ------------------------------------------------------------ ОВЕРЛЕЙ / КЛАВИШИ
    def _init_hotkeys(self):
        if self.selftest:
            return
        try:
            defs = ovl.build_hotkey_defs(self.user.get("ovl_hotkey"), self.user.get("window_hotkey"))
            self._hk = ovl.HotkeyManager(defs, self._hkq.put)
            self._hk.start()
            self._hk.ready.wait(1.5)
            if self._hk.failed:
                titles = {d[0]: d[3] for d in defs}
                bad = ", ".join(f"{titles.get(n, n)} ({n})" for n in self._hk.failed)
                self._set_status(ui.tr(self.lang, "hk_fail", bad=bad), self.T["WARN"])
        except Exception as e:  # noqa: BLE001
            self._log_overlay_error("init", e)

    def _log_overlay_error(self, where, e):
        try:
            os.makedirs(core.DATA_DIR, exist_ok=True)
            with open(os.path.join(core.DATA_DIR, "overlay_error.log"), "a", encoding="utf-8") as f:
                f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {where}: {e}\n{traceback.format_exc()}\n")
        except OSError:
            pass

    def _poll_hotkeys(self):
        try:
            while True:
                name = self._hkq.get_nowait()
                try:
                    if name == "overlay":
                        self.toggle_overlay()
                    elif name == "window":
                        self.toggle_window()
                    elif name.startswith("ovl_"):
                        self._ovl_action(name)
                except Exception as e:  # noqa: BLE001
                    self._log_overlay_error(f"hotkey {name}", e)
        except queue.Empty:
            pass
        try:
            self.after(120, self._poll_hotkeys)
        except tk.TclError:
            pass

    def _ovl_action(self, name):
        """Действия оверлея из горячих клавиш (задачи 6/7/9/10/12/13)."""
        o = self._ensure_overlay()
        acts = {"ovl_alpha_up": o.alpha_up, "ovl_alpha_dn": o.alpha_down,
                "ovl_scale_up": o.scale_up, "ovl_scale_dn": o.scale_down,
                "ovl_layout": o.cycle_layout, "ovl_compact": o.toggle_compact,
                "ovl_pause": o.toggle_pause, "ovl_monitor": o.set_monitor,
                "ovl_snap": o.snap_now}
        fn = acts.get(name)
        if fn:
            fn()

    def _rebind_hotkeys(self):
        """Перерегистрация горячих клавиш после смены комбинаций в настройках."""
        if self.selftest or self._hk is None:
            return
        try:
            self._hk.ready.wait(1.5)
            self._hk.stop()
            self._hk.join(1.5)
        except Exception:  # noqa: BLE001
            pass
        self._hk = None
        self._hkq = queue.Queue()
        self._init_hotkeys()

    def _ensure_overlay(self):
        if self.live is None:
            exe = (self.hw or {}).get("game_exe") or core.GAME_EXE
            proc = os.path.basename(exe) if exe else "PathOfExileSteam.exe"
            self.live = ovl.LiveStats(proc=proc, demo=self.selftest)
            if not self.selftest:
                self.live.start()
        if self.ovl is None:
            self.ovl = ovl.OverlayWindow(self, self.live, on_open_menu=self._show_main,
                                         on_close=lambda: self._set_status(ui.tr(self.lang, "overlay_off"), self.T["MUTED"]),
                                         saved=self.user, on_save=self._save_overlay_state)
        return self.ovl

    def _save_overlay_state(self, st):
        """Позиция/прозрачность/масштаб оверлея и флаг подсказки — в user_settings.json."""
        self.user.update(st)
        core.save_user_settings(self.user)

    def toggle_overlay(self):
        o = self._ensure_overlay()
        if o.visible:
            o.hide()
            self._set_status(ui.tr(self.lang, "overlay_off"), self.T["MUTED"])
        else:
            o.show()
            o.lift()
            self._set_status(ui.tr(self.lang, "overlay_on"), self.T["GOOD"])

    def _show_main(self):
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass

    def toggle_window(self):
        if self.state() == "withdrawn" or not self.winfo_viewable():
            self._show_main()
        else:
            o = self._ensure_overlay()
            if not o.visible:
                o.show()
            self.withdraw()

    def _on_close(self):
        try:
            if self.live is not None:
                self.live.stop()
            if self._hk is not None:
                self._hk.stop()
        finally:
            self.destroy()

    # ------------------------------------------------------------ АВТОТЕСТ
    def run_selftest(self):
        log = []
        try:
            assert len(core.SETTINGS) == 29, len(core.SETTINGS)
            for s in core.SETTINGS:
                assert s["label"] and s["label_en"] and s["hint"] and s["hint_en"]
            log.append(f"rows={len(core.SETTINGS)} expected=29")
            lines, problems = core.verify_problems()
            assert problems == 0, lines[:6]
            log.append("verify_before=OK")
            # ---- авто-подбор (синтетические конфигурации)
            tests = [
                ({"gpu": {"name": "NVIDIA GeForce GTX 1050", "vram_mb": 2048, "vendor": "NVIDIA"}, "monitor": {"pixels": 2073600}}, "performance"),
                ({"gpu": {"name": "AMD Radeon RX 580 2048SP", "vram_mb": 8192, "vendor": "AMD"}, "monitor": {"pixels": 2073600}}, "balanced"),
                ({"gpu": {"name": "AMD Radeon RX 580 2048SP", "vram_mb": 8192, "vendor": "AMD"}, "monitor": {"pixels": 3686400}}, "performance"),
                ({"gpu": {"name": "NVIDIA GeForce RTX 4070", "vram_mb": 12288, "vendor": "NVIDIA"}, "monitor": {"pixels": 3686400}}, "quality"),
                ({"gpu": {"name": "NVIDIA GeForce RTX 4060", "vram_mb": 8192, "vendor": "NVIDIA"}, "monitor": {"pixels": 8294400}}, "balanced"),
                ({"gpu": {"name": "NVIDIA GeForce RTX 4080", "vram_mb": 16384, "vendor": "NVIDIA"}, "monitor": {"pixels": 8294400}}, "quality"),
                ({"gpu": None, "monitor": {"pixels": 3686400}}, "balanced"),
                ({"gpu": {"name": "Unknown XYZ", "vram_mb": 4096, "vendor": "Unknown"}, "monitor": {"pixels": 3686400}}, "performance"),
                ({"gpu": {"name": "Intel(R) UHD Graphics 630", "vram_mb": 128, "vendor": "Intel"}, "monitor": {"pixels": 2073600}}, "performance"),
            ]
            for hw, exp in tests:
                got, reason, rid = hwdetect.recommend_profile(hw, "ru")
                assert got == exp, (hw["gpu"], got, exp)
                assert reason, rid
            log.append(f"auto_rules={len(tests)} ok")
            rend, _r = hwdetect.recommend_renderer({"gpu": {"name": "Intel UHD 630", "vendor": "Intel"}, "monitor": {}}, "ru")
            assert rend == "Vulkan"
            rend, _r = hwdetect.recommend_renderer({"gpu": {"name": "AMD Radeon RX 580 2048SP", "vendor": "AMD"}, "monitor": {}}, "ru")
            assert rend == "Vulkan", rend
            rend, _r = hwdetect.recommend_renderer({"gpu": {"name": "AMD Radeon RX 6800 XT", "vendor": "AMD"}, "monitor": {}}, "ru")
            assert rend == "DirectX12", rend
            rend, _r = hwdetect.recommend_renderer({"gpu": {"name": "NVIDIA GeForce RTX 4070", "vendor": "NVIDIA"}, "monitor": {}}, "ru")
            assert rend == "DirectX12", rend
            log.append("renderer_recommend=OK")
            # ---- класс GPU: длинный шаблон точнее короткого
            for gname, exp_tier in (("AMD Radeon RX 580 2048SP", "mid"), ("AMD Radeon RX 6600", "mid"),
                                    ("AMD Radeon RX 6600 XT", "strong"), ("AMD Radeon RX 7600", "mid"),
                                    ("AMD Radeon RX 7600 XT", "strong"), ("AMD Radeon RX 9060 XT", "strong"),
                                    ("AMD Radeon RX 7650 GRE", "mid"), ("AMD Radeon RX 780M Graphics", "weak"),
                                    ("NVIDIA GeForce RTX 5060", "strong"), ("NVIDIA GeForce GTX 1660 SUPER", "mid"),
                                    ("NVIDIA GeForce GTX 1630", "weak"), ("Intel Arc B580", "strong"),
                                    ("Intel Arc A380", "weak"), ("Intel Arc 140V Graphics", "weak"),
                                    ("AMD Radeon 780M Graphics", "weak")):
                got_t, _t = hwdetect.gpu_tier({"gpu": {"name": gname}})
                assert got_t == exp_tier, (gname, got_t, exp_tier)
            log.append("gpu_tier_longest_match=OK")
            # ---- рендерер в профиле и в pending
            rv = {(s, k): v for s, k, v in core.profile_values("performance", "sharp", "Vulkan")}
            assert rv[("DISPLAY", "renderer_type")] == "Vulkan"
            rv2 = {(s, k): v for s, k, v in core.profile_values("performance", "sharp")}
            assert ("DISPLAY", "renderer_type") not in rv2
            rv3 = {(s, k): v for s, k, v in core.profile_values("performance", None, "OpenGL")}
            assert ("DISPLAY", "renderer_type") not in rv3
            keep_pref = self.renderer_pref
            self.renderer_pref = "Vulkan"
            self._reset_pending()
            assert self.pending.get(("DISPLAY", "renderer_type")) == "Vulkan"
            self.renderer_pref = "keep"
            self._reset_pending()
            assert ("DISPLAY", "renderer_type") not in self.pending
            self.renderer_pref = keep_pref
            self._reset_pending()
            log.append("renderer_in_profile=OK")
            # ---- подбор по замерам (логика мастера на синтетических данных)
            cw = atmod.default_candidates({"gpu": {"name": "Intel(R) UHD Graphics 630", "vendor": "Intel", "vram_mb": 128},
                                           "monitor": {"pixels": 2073600}}, "ru")
            assert [c["profile"] for c in cw] == ["performance", "balanced"], cw
            cs = atmod.default_candidates({"gpu": {"name": "NVIDIA GeForce RTX 4070", "vendor": "NVIDIA", "vram_mb": 12288},
                                           "monitor": {"pixels": 3686400}}, "ru")
            assert [c["profile"] for c in cs] == ["quality", "performance", "balanced"], cs
            cm = atmod.default_candidates({"gpu": {"name": "AMD Radeon RX 580 2048SP", "vendor": "AMD", "vram_mb": 8192},
                                           "monitor": {"pixels": 3686400}}, "ru")
            assert [c["profile"] for c in cm] == ["performance", "balanced"], cm
            at_ = atmod.AutoTune.new(cs, seconds=5)
            assert at_.current()["profile"] == "quality" and not at_.current_measured()
            at_.record({"avg_fps": 44.0, "low1": 30.0, "gpu_ms": 22.0})
            assert at_.current_measured() and at_.status(0) == "measured" and not at_.all_measured()
            assert at_.advance() and at_.current()["profile"] == "performance"
            at_.record({"avg_fps": 61.5, "low1": 33.0, "gpu_ms": 15.5})
            assert at_.advance() and at_.current()["profile"] == "balanced"
            at_.record({"avg_fps": 52.0, "low1": 35.0, "gpu_ms": 17.5})
            assert not at_.advance() and at_.all_measured()
            assert at_.best()["profile"] == "performance" and at_.best_candidate()["profile"] == "performance"
            at_.record({"avg_fps": 63.0, "low1": 40.0, "gpu_ms": 16.0})  # перезамер заменяет прежний
            assert sum(1 for r_ in at_.results if r_["index"] == 2) == 1 and at_.best()["profile"] == "balanced"
            at_tmp = tempfile.mkdtemp(prefix="poe2opt_at_")
            atp = os.path.join(at_tmp, "autotune.json")
            at_.save(atp)
            at2 = atmod.AutoTune.load(atp)
            assert at2 and at2.best()["profile"] == "balanced" and len(at2.results) == 3
            rows_ = atmod.summary_rows(at2, "ru")
            assert len(rows_) == 3 and rows_[2]["best"] is True and rows_[1]["best"] is False and rows_[0]["status"] == "measured", rows_
            at2.finish()
            at2.save(atp)
            assert atmod.AutoTune.load(atp).done
            atmod.AutoTune.delete(atp)
            assert atmod.AutoTune.load(atp) is None
            shutil.rmtree(at_tmp, ignore_errors=True)
            log.append("autotune_logic=OK")
            # ---- отчёт о железе
            rep = hwdetect.report_text({"gpu": {"name": "AMD Radeon RX 580 2048SP", "vendor": "AMD", "vram_mb": 8192},
                                        "cpu": {"name": "Test CPU", "cores": 6, "threads": 12}, "ram_gb": 16.0, "os": "Windows 11",
                                        "monitor": {"width": 2560, "height": 1440, "hz": 180, "pixels": 3686400},
                                        "game_exe": "X:/game.exe", "config_path": "X:/cfg.ini", "config_exists": True})
            assert "RX 580" in rep and "performance" in rep and "Vulkan" in rep, rep
            rep_dir = tempfile.mkdtemp(prefix="poe2opt_hw_")
            rp = hwdetect.save_report(rep_dir, {"gpu": {"name": "NVIDIA GeForce RTX 4070", "vendor": "NVIDIA", "vram_mb": 12288},
                                                "monitor": {"pixels": 3686400}})
            with open(rp, encoding="utf-8") as fh_:
                assert "quality" in fh_.read()
            shutil.rmtree(rep_dir, ignore_errors=True)
            log.append("hw_report=OK")
            # ---- чёткость
            sh = {(s, k): v for s, k, v in core.profile_values("performance", "sharp")}
            assert sh[("DISPLAY", "upscale_sharpness")] == "0.6" and sh[("DISPLAY", "dynamic_resolution_fps")] == "45"
            sf_ = {(s, k): v for s, k, v in core.profile_values("performance", "soft")}
            assert sf_[("DISPLAY", "upscale_sharpness")] == "0.25" and sf_[("DISPLAY", "dynamic_resolution_fps")] == "60"
            fs = {(s, k): v for s, k, v in core.profile_values("performance", "balanced")}
            assert fs[("DISPLAY", "upscale")] == "FSR" and fs[("DISPLAY", "upscale_sharpness")] == "0.4"
            log.append("clarity_presets=OK")
            # ---- сценарии твиков Windows (Турбо/Карбон) — на фейковом backend:
            # реестр, службы и план питания НЕ трогаем, бэкап пишем во временный каталог
            if tweaks is not None:
                import tempfile as _tf

                class _FakeTw:
                    """Backend-заглушка: записывает в словарь, ничего не меняет в системе."""
                    def __init__(self):
                        self.reg = {}
                        self.plan = "Power Scheme GUID: 12345678-1234-1234-1234-1234567890ab (Balanced)"
                        self.sets = []

                    def reg_get(self, path, name):
                        k = (path, name)
                        return {"exists": True, "value": self.reg[k]} if k in self.reg \
                            else {"exists": False, "value": None}

                    def reg_set(self, path, name, value, reg_type=None):
                        self.reg[(path, name)] = value
                        self.sets.append((path, name, value))

                    def reg_delete(self, path, name):
                        self.reg.pop((path, name), None)

                    def power_get_active(self):
                        return self.plan

                    def power_set_active(self, guid):
                        self.plan = "Power Scheme GUID: %s (Test)" % guid

                    def clean_dir(self, path):
                        return 0

                _env = {k: os.environ.get(k) for k in
                        ("POE2OPT_TWEAK_BACKUP_DIR", "POE2OPT_TWEAK_STATE", "POE2OPT_TWEAK_LOG")}
                _tmp = _tf.mkdtemp(prefix="tw_selftest_")
                os.environ["POE2OPT_TWEAK_BACKUP_DIR"] = os.path.join(_tmp, "b")
                os.environ["POE2OPT_TWEAK_STATE"] = os.path.join(_tmp, "state.txt")
                os.environ["POE2OPT_TWEAK_LOG"] = os.path.join(_tmp, "log.md")
                _old_b = tweaks.get_backend()
                try:
                    assert tweaks.SCENARIOS == ("turbo", "carbon"), tweaks.SCENARIOS
                    assert tweaks.needs_admin("turbo") is False and tweaks.needs_admin("carbon") is True
                    assert len(tweaks.scenario_reg("turbo")) == 9, tweaks.scenario_reg("turbo")
                    assert len(tweaks.scenario_reg("carbon")) == 11, tweaks.scenario_reg("carbon")
                    assert len(tweaks.scenario_services("carbon")) == 23
                    # «Против мыла»: полное разрешение вместо динамического снижения
                    crisp = {(s, k): v for s, k, v in core.profile_values("performance", "crisp")}
                    assert crisp[("DISPLAY", "use_dynamic_resolution")] == "false", crisp
                    assert crisp[("DISPLAY", "upscale_sharpness")] == "0.6", crisp
                    # «Турбо»: применяется и откатывается на заглушке
                    fb = _FakeTw()
                    tweaks.set_backend(fb)
                    r = tweaks.apply_all("turbo")
                    assert r["ok"] and not r.get("needs_admin"), r
                    keys = [k for k, _o, _n in r["changed"]]
                    assert "game_mode" in keys and "visual_fx" in keys and "power_plan" in keys, keys
                    rb = tweaks.rollback()
                    assert rb["ok"], rb
                    assert "AutoGameModeEnabled" in rb["restored"], rb["restored"]
                    # «Карбон» без прав администратора — НЕ меняет ничего (иначе откат был бы неполным)
                    if not tweaks.is_admin():
                        tweaks.set_backend(_FakeTw())
                        rc = tweaks.apply_all("carbon")
                        assert rc.get("needs_admin") and not rc["changed"], rc
                    tweaks.set_backend(fb)
                    st = tweaks.status("carbon")
                    assert st["scenario"] == "carbon" and "services" in st, st
                    log.append("tweaks_scenarios=OK turbo_reg=9 carbon_reg=9+2 services=23 crisp=OK")
                finally:
                    tweaks.set_backend(_old_b)
                    for _k, _v in _env.items():
                        if _v is None:
                            os.environ.pop(_k, None)
                        else:
                            os.environ[_k] = _v
                    shutil.rmtree(_tmp, ignore_errors=True)
            # ---- применение/откат на временной копии (env от selftest.py)
            before = core.file_hash(core.CONFIG_PATH)
            res = core.apply_values(core.profile_values("performance", "sharp"), source="gui:selftest")
            assert res["applied"] and res["backup"] and os.path.exists(res["backup"]), res
            assert core.last_backup() == res["backup"]
            log.append(f"preset_performance_changes={len(res['applied'])} backup={os.path.basename(res['backup'])}")
            cur = core.parse_ini(core.read_lines())
            for s, k, v in core.profile_values("performance", "sharp"):
                assert _norm_cmp(core.SETTINGS_BY_KEY[(s, k)], cur.get((s, k)), v), (s, k, cur.get((s, k)), v)
            log.append("fields_match_file_after_apply=OK")
            lines, problems = core.verify_problems()
            assert problems == 0
            rb = core.rollback_to(res["backup"])
            assert rb["ok"] and core.file_hash(core.CONFIG_PATH) == before
            log.append("rollback_sha256_match=OK")
            bks = core.list_backups()
            assert bks and bks[0]["path"] == res["backup"]
            log.append(f"backups_list={len(bks)}")
            # ---- парсер PresentMon
            st, err = core.parse_presentmon_csv(os.path.join(SCRIPT_DIR, "__nope__.csv"))
            assert st is None and err
            log.append("presentmon_missing_csv=handled")
            # ---- оверлей (демо-режим): изолируем первый показ от реального/сохранённого
            # состояния и фонового авто-оверлея (живой запущенной игры в т.ч.).
            self.user["overlay_auto"] = False
            self.user["ovl_hint_shown"] = False
            if getattr(self, "ovl", None) is not None:
                try:
                    self.ovl.destroy()
                except Exception:  # noqa: BLE001
                    pass
                self.ovl = None
            self._ensure_overlay()
            self.user["ovl_hint_shown"] = False
            self.ovl._hint_done = False
            for _ in range(6):
                self.live.step_demo()
            self.ovl.show()
            for _ in range(10):
                self.update()
                time.sleep(0.05)
            fps_txt = self.ovl.lbl_fps.cget("text")
            assert fps_txt not in ("—", ""), fps_txt
            hk_names = [d[0] for d in ovl.HOTKEY_DEFS]
            assert hk_names[:2] == ["overlay", "window"] and len(hk_names) == 11, hk_names
            self.ovl.hide()
            log.append(f"overlay_demo_fps={fps_txt} hotkeys={','.join(hk_names)} ok")
            # ---- оверлей: подсказка один раз, память позиции/прозрачности/масштаба между запусками
            ov = self.ovl
            assert self.user.get("ovl_hint_shown") is True, "hint flag not saved on first show"
            assert ov.lbl_hint.cget("text") == ov.HINT_FIRST, ov.lbl_hint.cget("text")
            ev = lambda d: type("E", (), {"delta": d})()
            a0 = ov.alpha
            ov._wheel_alpha(ev(-120))
            assert abs(self.user.get("ovl_alpha", 0) - (a0 - 0.05)) < 1e-6, self.user.get("ovl_alpha")
            ov._pos = [140, 90]
            ov._save_state()
            assert self.user.get("ovl_pos") == [140, 90], self.user.get("ovl_pos")
            ov._set_scale(1.1)
            assert abs(self.user.get("ovl_scale", 0) - 1.1) < 1e-6 and (ov.W, ov.H) == (int(ov.BASE_W * 1.1), int(ov.BASE_H * 1.1)), \
                (self.user.get("ovl_scale"), ov.W, ov.H)
            ov._set_scale(1.0)
            self.ovl.destroy()
            self.ovl = None
            o2 = self._ensure_overlay()   # «новый запуск»: состояние читается из user_settings
            assert o2._pos == [140, 90] and abs(o2.alpha - (a0 - 0.05)) < 1e-6 and o2._hint_done, (o2._pos, o2.alpha, o2._hint_done)
            assert o2.scale == 1.0 and o2.lbl_hint.cget("text") == o2.HINT_NORMAL, o2.scale
            o2.hide()
            log.append(f"overlay_memory=OK pos={o2._pos} alpha={o2.alpha} scale={o2.scale}")
            # ---- блок A: настройка клавиш, компактный режим, раскладка, пауза, магнит, монитор (задачи 3–13)
            defs2 = ovl.build_hotkey_defs("Ctrl+Alt+F12", "Ctrl+Alt+W")
            assert [d[0] for d in defs2][:2] == ["overlay", "window"]
            assert defs2[0][3] == "Ctrl+Alt+F12" and defs2[1][3] == "Ctrl+Alt+W"
            assert ovl._combo_vk("Ctrl+Alt+F12") == (ovl.MOD_CONTROL | ovl.MOD_ALT, 0x7B), ovl._combo_vk("Ctrl+Alt+F12")
            assert ovl.hotkey_text("ovl_pause", defs2) == "Ctrl+Alt+Space"
            assert len(defs2) == 11 and len({d[3] for d in defs2}) == 11, [d[3] for d in defs2]
            o2 = self.ovl
            # компактный режим (задача 7)
            o2.toggle_compact()
            assert o2.compact and o2.lbl_low.winfo_manager() == "" and o2.canvas.winfo_manager() == "", \
                (o2.compact, o2.lbl_low.winfo_manager(), o2.canvas.winfo_manager())
            assert o2.H == int(113 * o2.scale), o2.H
            assert self.user.get("ovl_compact") is True, self.user.get("ovl_compact")
            o2.toggle_compact()
            assert not o2.compact and o2.canvas.winfo_manager() == "pack" and o2.H == int(o2.BASE_H * o2.scale), o2.H
            # раскладки: минимум → график → полная (задача 9)
            o2.cycle_layout()
            assert o2.layout == "min" and o2.canvas.winfo_manager() == "" and o2.H == int(144 * o2.scale), o2.layout
            o2.cycle_layout()
            assert o2.layout == "graph" and o2.lbl_info.winfo_manager() == "" and o2.lbl_low.winfo_manager() == "", \
                (o2.layout, o2.lbl_info.winfo_manager())
            o2.cycle_layout()
            assert o2.layout == "full" and o2.lbl_info.winfo_manager() == "pack" and o2.lbl_low.winfo_manager() == "pack"
            assert self.user.get("ovl_layout") == "full", self.user.get("ovl_layout")
            # пауза сбора статистики (задача 13)
            o2.toggle_pause()
            assert o2.paused and "пауза" in o2.lbl_status.cget("text"), o2.lbl_status.cget("text")
            o2.toggle_pause()
            assert not o2.paused and "пауза" not in o2.lbl_status.cget("text")
            # магнит к краю экрана (задача 10)
            assert o2._snap_pos(3, 500)[0] == 0, o2._snap_pos(3, 500)
            assert o2._snap_pos(400, 400) == (400, 400), o2._snap_pos(400, 400)
            # монитор (задача 12)
            keep_pos = list(o2._pos)
            o2.set_monitor("second")
            assert o2.monitor in ("primary", "second") and isinstance(o2._pos, list), o2.monitor
            o2.set_monitor("primary")
            assert o2.monitor == "primary", o2.monitor
            o2._pos = keep_pos
            # порог низкого FPS (задача 4) и цвет строки GPU (задача 5)
            o2.warn_fps = 9999.0
            o2._render()
            assert o2.lbl_fps.cget("fg") == ovl.RED, o2.lbl_fps.cget("fg")
            assert o2.lbl_info.cget("fg") == ovl.WARN, o2.lbl_info.cget("fg")
            o2.warn_fps = 0.0
            o2._render()
            assert o2.lbl_fps.cget("fg") != ovl.RED, o2.lbl_fps.cget("fg")
            o2._beep_low()   # в демо-режиме — тихо и без ошибок
            # статистика сессии: min/avg/max FPS и длительность (задача 8)
            self.live.step_demo()
            o2._render()
            assert "сессия" in o2.lbl_status.cget("text"), o2.lbl_status.cget("text")
            o2.hide()
            log.append("overlay_blockA=OK hotkeys=11 compact/layout/pause/snap/monitor/warn/session=OK")
            # ---- все страницы строятся без ошибок (в т.ч. «Замеры» с активным мастером подбора)
            keep_at = self.at
            self.at = atmod.AutoTune.new(cm, seconds=10)
            self.at.record({"avg_fps": 50.0, "low1": 30.0, "gpu_ms": 18.0})
            self.at.advance()
            for key, _ in NAV:
                self._show_page(key, fade=False, force=True)
                self.update()
            self.at = keep_at
            self._invalidate_pages()
            log.append(f"pages={len(NAV)} built ok")
            # ---- навигация как пользователь (без force), два круга: возврат на старую страницу не должен падать
            for _rnd in range(2):
                for key, _sk in NAV:
                    self._show_page(key, fade=False)
                    self.update()
                    fr = self.pages.get(key)
                    assert fr is not None and fr.winfo_exists() and fr.winfo_manager() == "pack", key
                    assert fr.winfo_children(), key
            log.append("nav_roundtrip=OK")
            # ---- «Простой режим»: в меню 5 пунктов, «Параметры» и «Замеры» скрыты и ведут на главную
            keep_simple = bool(self.user.get("simple_mode", False))
            self.user["simple_mode"] = True
            self._rebuild_ui()
            self.update()
            vis = list(self.nav_buttons.keys())
            assert vis == [k for k, _ in NAV if k not in SIMPLE_HIDDEN], vis
            self._show_page("params", fade=False)
            assert self.page == "home", self.page
            self._show_page("bench", fade=False)
            assert self.page == "home", self.page
            for key in vis:
                self._show_page(key, fade=False)
                self.update()
                fr = self.pages.get(key)
                assert fr is not None and fr.winfo_exists() and fr.winfo_manager() == "pack" and fr.winfo_children(), key
            assert self.nav_buttons["home"].winfo_exists()
            self.user["simple_mode"] = keep_simple
            self._rebuild_ui()
            self.update()
            assert list(self.nav_buttons.keys()) == [k for k, _ in NAV], list(self.nav_buttons.keys())
            self._show_page("home", fade=False)
            self.update()
            log.append(f"simple_mode=OK nav={len(vis)}/{len(NAV)}")
            # ---- фоновый опрос процессов игры: UI-поток не блокируется tasklist
            self._gpids_ready = False
            self._tick_game_status()
            for _ in range(60):
                if self._gpids_ready:
                    break
                self.update()
                time.sleep(0.05)
            assert self._gpids_ready and isinstance(self._gpids, list), (self._gpids_ready, self._gpids)
            log.append("game_pids_async=OK")
            # ---- метка «последний» в списке бэкапов (даже если state указывает на другой файл)
            bks_now = core.list_backups()
            if bks_now:
                self._show_page("backups", fade=False, force=True)
                self.update()
                assert self.bk_tv.set("0", "state") == ui.tr(self.lang, "bk_last"), self.bk_tv.set("0", "state")
                log.append("backups_latest_marked=OK")
            # ---- отчёт о железе из GUI (без диалогов)
            hw_keep = self.hw
            self.hw = {"gpu": {"name": "AMD Radeon RX 580 2048SP", "vendor": "AMD", "vram_mb": 8192},
                       "monitor": {"width": 2560, "height": 1440, "hz": 180, "pixels": 3686400}}
            rp2 = self._save_hw_report()
            assert rp2 and os.path.exists(rp2) and os.path.exists(os.path.join(os.path.dirname(rp2), "hw_report.json")), rp2
            cptxt = self._copy_hw_report()
            assert cptxt and "RX 580" in cptxt and len(cptxt) > 200, "copy hw report failed"
            _clk = hwdetect.gpu_clock_adl()
            assert _clk is None or (isinstance(_clk, dict) and _clk.get("engine_mhz", 0) > 0), _clk
            assert isinstance(hwdetect.gpu_clock_hint(_clk, "AMD Radeon RX 580 2048SP", "ru"), str)
            shutil.rmtree(os.path.dirname(rp2), ignore_errors=True)
            self.hw = hw_keep
            self._invalidate_pages()
            log.append("gui_hw_report=OK")
            # ---- вкладка доната
            self._show_page("donate", fade=False, force=True)
            self.update()
            assert self.link_var.get() == core.DONATE_URL == "https://donatex.gg/donate/kailonely"
            self._copy_donate()
            assert ui.tr(self.lang, "don_copied") in self.lbl_donate_status.cget("text")
            log.append(f"donate_tab=OK url={core.DONATE_URL}")
            # ---- i18n
            for key in ui.STRINGS["ru"]:
                assert key in ui.STRINGS["en"], key
            log.append(f"i18n_keys={len(ui.STRINGS['ru'])} OK")
            # ---- ошибки Tk-колбэков (report_callback_exception) за весь прогон
            errs = getattr(self, "_selftest_errors", [])
            assert not errs, errs[0][-400:]
            log.append("ui_errors=0 OK")
            log.append("SELFTEST OK")
        except Exception as e:  # noqa: BLE001
            log.append("SELFTEST FAIL: " + repr(e))
            log.append(traceback.format_exc())
        self.selftest_ok = not any("SELFTEST FAIL" in ln for ln in log)
        text = "\n".join(log)
        try:
            with open(os.path.join(core.DATA_DIR, "selftest.log"), "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except OSError:
            pass
        if sys.stdout is not None:
            for ln in log:
                print(ln)
            try:
                sys.stdout.flush()
            except Exception:  # noqa: BLE001
                pass
        try:
            self.destroy()
        except tk.TclError:
            pass


def main():
    try:
        return _main()
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        try:
            os.makedirs(core.DATA_DIR, exist_ok=True)
            with open(os.path.join(core.DATA_DIR, "gui_error.log"), "a", encoding="utf-8") as fh:
                fh.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{tb}\n")
        except OSError:
            pass
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror("PoE 2 Optimizer", "Ошибка запуска:\n\n" + tb[-1200:] +
                                 f"\n\nПодробности: {os.path.join(core.DATA_DIR, 'gui_error.log')}")
            r.destroy()
        except Exception:  # noqa: BLE001
            pass
        return 1


def _main():
    args = sys.argv[1:]
    selftest = "--selftest" in args
    page = theme = lang = None
    pfilter = None
    demo = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--page" and i + 1 < len(args):
            page = args[i + 1]; i += 2; continue
        if a == "--theme" and i + 1 < len(args):
            theme = args[i + 1]; i += 2; continue
        if a == "--lang" and i + 1 < len(args):
            lang = args[i + 1]; i += 2; continue
        if a == "--filter" and i + 1 < len(args):
            pfilter = args[i + 1]; i += 2; continue
        if a == "--demo-overlay":
            demo = True
        i += 1
    if "--navspots" in args:
        # служебный режим для автотеста exe: отдать координаты кнопок меню (относительно окна) в JSON-файл
        app = App(page="home", lang=lang, theme=theme)
        try:
            app.attributes("-alpha", 0.0)
            app.update()
            ox, oy = app.winfo_rootx(), app.winfo_rooty()
            spots = []
            for k, nb in app.nav_buttons.items():
                spots.append([k, nb.winfo_rootx() - ox + nb.winfo_width() // 2,
                              nb.winfo_rooty() - oy + nb.winfo_height() // 2])
            out = {"w": app.winfo_width(), "h": app.winfo_height(), "sc": app.sc, "spots": spots,
                   "title": app.title()}
            dest = os.environ.get("POE2OPT_NAVSPOTS") or os.path.join(core.DATA_DIR, "navspots.json")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False)
        finally:
            app.destroy()
        return 0
    os.environ.setdefault("POE2OPT_TWEAK_BACKUP_DIR", os.path.join(core.DATA_DIR, "tweaks-backups"))
    os.environ.setdefault("POE2OPT_TWEAK_STATE", os.path.join(core.DATA_DIR, "tweaks_state.json"))
    os.environ.setdefault("POE2OPT_TWEAK_LOG", os.path.join(core.DATA_DIR, "windows_tweaks_log.md"))
    app = App(selftest=selftest, page=page, demo_overlay=demo, lang=lang, theme=theme, params_filter=pfilter)
    app.mainloop()
    if selftest:
        return 0 if getattr(app, "selftest_ok", False) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
