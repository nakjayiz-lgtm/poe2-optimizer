# -*- coding: utf-8 -*-
"""Определение железа, поиск игры и автоподбор профиля (данные правил — в data/profiles.json).

Только чтение: WMI/CIM (через PowerShell без окна), реестр, ctypes. Ничего не изменяет.
"""
import json
import os
import platform
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

import poe2opt as core  # noqa: E402


def _run(cmd, timeout=20):
    """Запуск консольной команды без мелькающего окна."""
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW,
                           startupinfo=si)
        out = p.stdout.decode("utf-8", "replace") or p.stdout.decode("cp866", "replace")
        return out
    except Exception:  # noqa: BLE001
        return ""


def _ps(script, timeout=25):
    return _run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-Command", script], timeout=timeout)


def _reg_value(root, path, name):
    if os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(root, path) as k:
            v, _t = winreg.QueryValueEx(k, name)
            return v
    except OSError:
        return None


def _enum_reg_subkeys(root, path):
    if os.name != "nt":
        return []
    import winreg
    out = []
    try:
        with winreg.OpenKey(root, path) as k:
            i = 0
            while True:
                try:
                    out.append(winreg.EnumKey(k, i))
                    i += 1
                except OSError:
                    break
    except OSError:
        pass
    return out


def _vendor(name):
    n = (name or "").lower()
    if "nvidia" in n or "geforce" in n or "rtx" in n or "gtx" in n:
        return "NVIDIA"
    if "amd" in n or "radeon" in n or "ati " in n:
        return "AMD"
    if "intel" in n:
        return "Intel"
    if "microsoft" in n:
        return "Microsoft"
    return "Unknown"


def _registry_vram_by_name():
    """Реальная VRAM (qwMemorySize) из реестра драйверов: {DriverDesc: байты}."""
    import winreg
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    out = {}
    for sub in _enum_reg_subkeys(winreg.HKEY_LOCAL_MACHINE, base):
        if not sub.isdigit():
            continue
        desc = _reg_value(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub, "DriverDesc")
        size = _reg_value(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub, "HardwareInformation.qwMemorySize")
        if desc and isinstance(size, int) and size > 0:
            out[desc] = max(out.get(desc, 0), size)
        # старый ключ для карт <=4 ГБ
        size32 = _reg_value(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub, "HardwareInformation.MemorySize")
        if desc and isinstance(size32, (bytes, bytearray)) and len(size32) >= 4:
            v = int.from_bytes(size32[:4], "little")
            if v > 0:
                out[desc] = max(out.get(desc, 0), v)
    return out


def detect_gpus():
    """Список адаптеров: [{name, vram_mb, vendor, driver, driver_date}] (дискретные первыми)."""
    gpus = []
    raw = _ps("Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion,DriverDate "
              "| ConvertTo-Json -Compress")
    try:
        data = json.loads(raw) if raw.strip() else []
        if isinstance(data, dict):
            data = [data]
    except Exception:  # noqa: BLE001
        data = []
    reg_vram = _registry_vram_by_name()
    for d in data:
        name = (d.get("Name") or "").strip()
        if not name:
            continue
        vram = 0
        for desc, b in reg_vram.items():
            if desc.lower() == name.lower() or desc.lower() in name.lower() or name.lower() in desc.lower():
                vram = max(vram, b)
        if not vram:
            try:
                vram = int(d.get("AdapterRAM") or 0)
            except (TypeError, ValueError):
                vram = 0
        ddate = str(d.get("DriverDate") or "")
        try:
            import re as _re
            m = _re.search(r"/Date\\((-?\\d+)", ddate)
            if m:
                import datetime as _dt
                ddate = _dt.datetime.fromtimestamp(int(m.group(1)) / 1000).strftime("%Y-%m-%d")
            else:
                ddate = ddate[:10]
        except Exception:  # noqa: BLE001
            ddate = ""
        gpus.append({"name": name, "vram_mb": int(vram // (1024 * 1024)) if vram else 0,
                     "vendor": _vendor(name), "driver": str(d.get("DriverVersion") or ""),
                     "driver_date": ddate})
    # дискретные (не Microsoft Basic / не iGPU с малой памятью) — первыми
    gpus.sort(key=lambda g: (-g["vram_mb"], "microsoft" in g["name"].lower(), "intel" in g["vendor"].lower()))
    return gpus


def detect_cpu():
    if os.name == "nt":
        import winreg
        name = _reg_value(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                          "ProcessorNameString")
        if name:
            name = " ".join(str(name).split())
    else:
        name = platform.processor() or "CPU"
    cores = os.cpu_count() or 0
    try:
        import psutil
        phys = psutil.cpu_count(logical=False) or cores
    except Exception:  # noqa: BLE001
        phys = cores
    return {"name": name or "Unknown CPU", "cores": phys, "threads": cores}


def detect_ram_gb():
    try:
        import psutil
        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:  # noqa: BLE001
        return 0.0


def detect_os():
    if os.name == "nt":
        import winreg
        try:
            ver = platform.version()
            build = int(ver.split(".")[-1])
            disp = _reg_value(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
                              "DisplayVersion") or ""
            name = "Windows 11" if build >= 22000 else "Windows 10"
            return f"{name} {disp} (сборка {build}, {platform.machine()})".replace("  ", " ")
        except Exception:  # noqa: BLE001
            pass
    return f"{platform.system()} {platform.release()}"


def detect_monitor():
    """Основной монитор: ширина, высота, герцовка."""
    w, h, hz = 0, 0, 0
    if os.name == "nt":
        try:
            import ctypes
            import ctypes.wintypes as wt
            class DEVMODEW(ctypes.Structure):
                _fields_ = [("dmDeviceName", wt.WCHAR * 32), ("dmSpecVersion", wt.WORD), ("dmDriverVersion", wt.WORD),
                            ("dmSize", wt.WORD), ("dmDriverExtra", wt.WORD), ("dmFields", wt.DWORD),
                            ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long),
                            ("dmDisplayOrientation", wt.DWORD), ("dmDisplayFixedOutput", wt.DWORD),
                            ("dmColor", wt.SHORT), ("dmDuplex", wt.SHORT), ("dmYResolution", wt.SHORT),
                            ("dmTTOption", wt.SHORT), ("dmCollate", wt.SHORT), ("dmFormName", wt.WCHAR * 32),
                            ("dmLogPixels", wt.WORD), ("dmBitsPerPel", wt.DWORD), ("dmPelsWidth", wt.DWORD),
                            ("dmPelsHeight", wt.DWORD), ("dmDisplayFlags", wt.DWORD), ("dmDisplayFrequency", wt.DWORD),
                            ("dmICMMethod", wt.DWORD), ("dmICMIntent", wt.DWORD), ("dmMediaType", wt.DWORD),
                            ("dmDitherType", wt.DWORD), ("dmReserved1", wt.DWORD), ("dmReserved2", wt.DWORD),
                            ("dmPanningWidth", wt.DWORD), ("dmPanningHeight", wt.DWORD)]
            dm = DEVMODEW()
            dm.dmSize = ctypes.sizeof(DEVMODEW)
            if ctypes.windll.user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm)):
                w, h, hz = int(dm.dmPelsWidth), int(dm.dmPelsHeight), int(dm.dmDisplayFrequency)
        except Exception:  # noqa: BLE001
            pass
    if not w:
        try:
            import tkinter as tk
            r = tk.Tk()
            r.withdraw()
            w, h = r.winfo_screenwidth(), r.winfo_screenheight()
            r.destroy()
        except Exception:  # noqa: BLE001
            pass
    return {"width": w, "height": h, "hz": hz, "pixels": w * h}


def _steam_libraries():
    """Папки библиотек Steam из libraryfolders.vdf."""
    libs = []
    if os.name != "nt":
        return libs
    import winreg
    steam = _reg_value(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath")
    if not steam:
        steam = _reg_value(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")
    if not steam:
        for cand in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam", r"D:\Steam", r"D:\SteamLibrary"):
            if os.path.isdir(cand):
                steam = cand
                break
    if not steam:
        return libs
    libs.append(steam)
    vdf = os.path.join(steam, "steamapps", "libraryfolders.vdf")
    try:
        with open(vdf, encoding="utf-8", errors="replace") as f:
            txt = f.read()
        import re
        for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
            p = m.group(1).replace("\\\\", "\\")
            if os.path.isdir(p) and all(os.path.normcase(p) != os.path.normcase(x) for x in libs):
                libs.append(p)
    except OSError:
        pass
    return libs


def find_game_exe():
    """Поиск исполняемого файла PoE2: настройка пользователя -> запущенный процесс -> Steam -> стандартные пути."""
    us = core.load_user_settings()
    manual = us.get("game_exe")
    if manual and os.path.exists(manual):
        return manual
    # запущенный процесс
    try:
        import psutil
        for p in psutil.process_iter(["name", "exe"]):
            if (p.info.get("name") or "").lower() in [g.lower() for g in core.GAME_PROCESSES] and p.info.get("exe"):
                exe = p.info["exe"]
                if os.path.exists(exe):
                    return exe
    except Exception:  # noqa: BLE001
        pass
    names = ("PathOfExileSteam.exe", "PathOfExile.exe", "PathOfExile_x64.exe")
    cands = []
    for lib in _steam_libraries():
        for folder in ("Path of Exile 2", "Path of Exile 2 (Steam)"):
            for n in names:
                cands.append(os.path.join(lib, "steamapps", "common", folder, n))
    for drive in "CDEFGH":
        for base in (rf"{drive}:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2",
                     rf"{drive}:\SteamLibrary\steamapps\common\Path of Exile 2",
                     rf"{drive}:\Games\Path of Exile 2",
                     rf"{drive}:\Program Files\Grinding Gear Games\Path of Exile 2",
                     rf"{drive}:\Program Files (x86)\Grinding Gear Games\Path of Exile 2"):
            for n in names:
                cands.append(os.path.join(base, n))
    for c in cands:
        if os.path.exists(c):
            return c
    return ""


def detect_hardware():
    """Полный снимок (кэшировать в GUI)."""
    gpus = detect_gpus()
    gpu = gpus[0] if gpus else None
    hw = {
        "gpu": gpu,
        "gpus": gpus,
        "cpu": detect_cpu(),
        "ram_gb": detect_ram_gb(),
        "os": detect_os(),
        "monitor": detect_monitor(),
        "game_exe": find_game_exe(),
        "config_path": core.CONFIG_PATH,
        "config_exists": os.path.exists(core.CONFIG_PATH),
    }
    return hw


# ------------------------------------------------------------------ автоподбор профиля
def _cond_ok(when, hw):
    gpu = hw.get("gpu") or {}
    vram = gpu.get("vram_mb") or 0
    mon = hw.get("monitor") or {}
    px = mon.get("pixels") or 0
    hz = mon.get("hz") or 0
    ram = hw.get("ram_gb") or 0
    for k, v in when.items():
        if k == "vram_mb_lte" and not (vram and vram <= v):
            return False
        if k == "vram_mb_lt" and not (vram and vram < v):
            return False
        if k == "vram_mb_gte" and not (vram and vram >= v):
            return False
        if k == "vram_mb_gt" and not (vram and vram > v):
            return False
        if k == "vram_unknown" and (bool(v) != (not vram)):
            return False
        if k == "resolution_pixels_gte" and not (px >= v):
            return False
        if k == "resolution_pixels_lte" and not (px and px <= v):
            return False
        if k == "refresh_hz_gte" and not (hz >= v):
            return False
        if k == "ram_gb_lte" and not (ram and ram <= v):
            return False
        if k == "gpu_vendor_contains" and str(v).lower() not in str(gpu.get("vendor", "")).lower() + " " + str(gpu.get("name", "")).lower():
            return False
    return True


def gpu_tier(hw):
    """Класс GPU по названию модели (data/profiles.json -> auto.gpu_tiers). -> (tier_id|None, title).

    Из всех совпавших шаблонов побеждает самый длинный («rx 6600 xt» точнее, чем «rx 6600»),
    при равной длине — более ранний класс."""
    auto = core.AUTO_RULES
    name = ((hw.get("gpu") or {}).get("name") or "").lower()
    if not name:
        return None, ""
    best = None  # (длина шаблона, -индекс класса, tier)
    for ti, tier in enumerate(auto.get("gpu_tiers", [])):
        for pat in tier.get("patterns", []):
            if pat and pat in name:
                key = (len(pat), -ti)
                if best is None or key > best[0]:
                    best = (key, tier)
    if best is None:
        return None, ""
    tier = best[1]
    return tier["id"], tier.get("title", {}).get("ru", tier["id"])


def recommend_profile(hw=None, lang="ru"):
    """Автоподбор профиля по железу. -> (profile_name, reason_text|None, rule_id).

    Логика (data-driven, data/profiles.json -> auto):
      1) класс GPU по модели: weak / mid / strong;
      2) weak -> performance;
         mid -> performance при разрешении >= порога (1440p+), иначе balanced;
         strong -> quality, но при 4K и VRAM <= 8 ГБ -> balanced;
      3) модель не из таблицы -> fallback по VRAM (<=4 ГБ performance, <=8 ГБ balanced, >8 ГБ quality);
      4) GPU не распознан -> безопасный «Баланс» + предупреждение.
    """
    hw = hw or detect_hardware()
    auto = core.AUTO_RULES
    default = auto.get("default_profile", "balanced")
    reasons = auto.get("reasons", {})

    def _r(key):
        v = reasons.get(key)
        return v.get(lang) if isinstance(v, dict) else (v or "")

    gpu = hw.get("gpu") or {}
    vram = gpu.get("vram_mb") or 0
    px = (hw.get("monitor") or {}).get("pixels") or 0
    if not gpu.get("name"):
        return default, _r("unknown_hw"), "no_gpu"
    tier, _title = gpu_tier(hw)
    dec = auto.get("decision", {})
    if tier == "weak":
        return "performance", _r("weak_gpu"), "tier_weak"
    if tier == "mid":
        thr = (dec.get("mid") or {}).get("min_pixels_performance", 0)
        if thr and px >= thr:
            return "performance", _r("mid_highres"), "tier_mid_highres"
        return "balanced", _r("mid_gpu"), "tier_mid"
    if tier == "strong":
        d = dec.get("strong") or {}
        if px >= d.get("min_pixels_balanced", 10 ** 12) and vram and vram <= (d.get("min_vram_quality") or 8192):
            return "balanced", _r("strong_4k"), "tier_strong_4k"
        return "quality", _r("strong_gpu"), "tier_strong"
    # модель не распознана — по VRAM
    for r in auto.get("fallback_rules", []):
        if _cond_ok(r.get("when", {}), hw):
            return r["profile"], _r(r.get("reason", "")), r.get("id", "")
    if vram and vram <= 4096:
        return "performance", _r("low_vram"), "fallback_vram"
    if vram:
        return "balanced", _r("mid_gpu"), "fallback_vram"
    return default, _r("unknown_hw"), "fallback_unknown"


def recommend_renderer(hw=None, lang="ru"):
    """Рекомендуемый рендерер (DirectX12/Vulkan) + пояснение."""
    hw = hw or detect_hardware()
    rr = (core.AUTO_RULES.get("renderer_recommend") or {})
    for r in rr.get("rules", []):
        if _cond_ok(r.get("when", {}), hw):
            reason = r.get("reason", {})
            return r["renderer"], reason.get(lang) if isinstance(reason, dict) else None
    return rr.get("default", "DirectX12"), ""


def gpu_clock_adl(adapter=0):
    """Живые частоты/загрузка AMD GPU через ADL Overdrive5 (atiadlxx.dll), без прав администратора.

    Только чтение. Возвращает dict с engine_mhz/mem_mhz/activity/vddc/bus или None, если ADL недоступен
    (не-AMD, нет драйвера, ошибка вызова). Единицы ADL: частоты — в сотнях кГц (делим на 100 → МГц).
    """
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        adl = ctypes.windll.LoadLibrary("atiadlxx.dll")
        k32 = ctypes.windll.kernel32
        k32.GetProcessHeap.restype = wintypes.HANDLE
        k32.HeapAlloc.restype = ctypes.c_void_p
        k32.HeapAlloc.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_size_t]

        @ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_int)
        def _malloc(size):
            return k32.HeapAlloc(k32.GetProcessHeap(), 0x00000008, max(size, 1))

        adl.ADL_Main_Control_Create.argtypes = [ctypes.c_void_p, ctypes.c_int]
        adl.ADL_Main_Control_Create.restype = ctypes.c_int
        if adl.ADL_Main_Control_Create(_malloc, 1) != 0:
            return None

        class _PMActivity(ctypes.Structure):
            _fields_ = [
                ("iSize", ctypes.c_int), ("iEngineClock", ctypes.c_int), ("iMemoryClock", ctypes.c_int),
                ("iVddc", ctypes.c_int), ("iActivityPercent", ctypes.c_int), ("iCurrentPerformanceLevel", ctypes.c_int),
                ("iCurrentBusSpeed", ctypes.c_int), ("iCurrentBusLanes", ctypes.c_int),
                ("iMaximumBusLanes", ctypes.c_int), ("iReserved", ctypes.c_int),
            ]

        act = _PMActivity()
        act.iSize = ctypes.sizeof(_PMActivity)
        adl.ADL_Overdrive5_CurrentActivity_Get.argtypes = [ctypes.c_int, ctypes.POINTER(_PMActivity)]
        adl.ADL_Overdrive5_CurrentActivity_Get.restype = ctypes.c_int
        rc = adl.ADL_Overdrive5_CurrentActivity_Get(int(adapter), ctypes.byref(act))
        try:
            adl.ADL_Main_Control_Destroy()
        except Exception:  # noqa: BLE001
            pass
        if rc != 0:
            return None
        return {
            "engine_mhz": round(act.iEngineClock / 100.0),
            "mem_mhz": round(act.iMemoryClock / 100.0),
            "activity": int(act.iActivityPercent),
            "vddc_raw": int(act.iVddc),
            "bus_lanes": int(act.iCurrentBusLanes),
        }
    except Exception:  # noqa: BLE001 — ADL необязателен (NVIDIA/без драйвера/ненаходит DLL)
        return None


def gpu_clock_hint(clk, gpu_name="", lang="ru"):
    """Понятная подсказка про idle/троттлинг по частотам ADL. '' если всё в норме или данных нет."""
    if not clk:
        return ""
    eng, act = clk.get("engine_mhz", 0), clk.get("activity", 0)
    name = (gpu_name or "").lower()
    # RX 580 (Polaris 20/2048SP): база ~1168 МГц, типичная игровая частота 1150–1340; idle-ядро ~300 МГц.
    low_threshold = 500 if ("rx 580" in name or "polaris" in name) else 400
    if act >= 85 and 0 < eng < low_threshold:
        if lang == "en":
            return (f"GPU load {act}% but core clock only ~{eng} MHz (idle power-saving state). "
                     "If FPS is low: set Windows power plan to High performance, close overlays/remote-desktop "
                     "capture, and in AMD Adrenalin set Power Tuning/Anti-Lag off-check; reconnect the monitor to the "
                     "dedicated GPU, then reboot the game.")
        return (f"GPU загружена на {act}%, но частота ядра всего ~{eng} МГц (похоже на энергосберегающий idle/троттлинг). "
                "При низком FPS: включи план «Высокая производительность», закрой оверлеи/захват удалённого рабочего стола "
                "(AniDesk/AnyDesk), проверь, что монитор подключён к дискретной карте, и перезапусти игру; "
                "в Adrenalin проверь Power Limit и температуру.")
    if act >= 95 and eng and eng < 900 and "rx 580" in name:
        if lang == "en":
            return f"At {act}% load the RX 580 core is at ~{eng} MHz - likely power/thermal throttling; check temps and Power Limit in Adrenalin."
        return f"При {act}% загрузки RX 580 держит ~{eng} МГц — вероятен силовой/температурный троттлинг; проверь температуры и Power Limit в Adrenalin."
    return ""


def report_text(hw=None, lang="ru"):
    """Текстовый отчёт «железо → рекомендация» (для проверки таблицы автоподбора на разных ПК)."""
    hw = hw if hw is not None else detect_hardware()
    g = hw.get("gpu") or {}
    c = hw.get("cpu") or {}
    m = hw.get("monitor") or {}
    tier, tier_title = gpu_tier(hw) if g.get("name") else (None, "")
    prof, reason, rule = recommend_profile(hw, lang)
    rend, rwhy = recommend_renderer(hw, lang)
    lines = [
        f"PoE 2 Optimizer {core.APP_VERSION} — отчёт о железе",
        f"Дата: {core.now()}",
        "",
        f"GPU: {g.get('name', '—')}",
        f"  вендор: {g.get('vendor', '—')} · VRAM: {g.get('vram_mb') or '—'} МБ · драйвер: {g.get('driver') or '—'}"
        + (f" ({g.get('driver_date')})" if g.get("driver_date") else ""),
        f"  все видеоадаптеры: {', '.join(x.get('name', '?') for x in (hw.get('gpus') or [])) or '—'}",
        f"CPU: {c.get('name', '—')} ({c.get('cores', '?')} ядер / {c.get('threads', '?')} потоков)",
        f"RAM: {hw.get('ram_gb') or '—'} ГБ",
        f"ОС: {hw.get('os', '—')}",
        f"Монитор: {m.get('width', '—')}×{m.get('height', '—')} @ {m.get('hz', '—')} Гц",
        f"Игра: {hw.get('game_exe') or 'не найдена'}",
        f"Конфиг: {hw.get('config_path', core.CONFIG_PATH)} ({'есть' if hw.get('config_exists', os.path.exists(core.CONFIG_PATH)) else 'нет'})",
        "",
        f"Класс GPU: {tier or 'не определён'}" + (f" — {tier_title}" if tier_title else ""),
        f"Рекомендация профиля: {prof} ({rule})",
        f"  причина: {reason or '—'}",
        f"Рекомендация рендерера: {rend}",
        f"  причина: {rwhy or '—'}",
    ]
    try:
        clk = gpu_clock_adl()
    except Exception:  # noqa: BLE001
        clk = None
    if clk:
        lines.append(
            f"  частоты/загрузка (ADL): ядро ~{clk['engine_mhz']} МГц · память ~{clk['mem_mhz']} МГц · "
            f"активность {clk['activity']}% · PCIe x{clk['bus_lanes']}")
        hint = gpu_clock_hint(clk, g.get("name", ""), lang)
        if hint:
            lines.append(f"  ! {hint}")
    else:
        lines.append("  частоты GPU: ADL недоступен (не AMD или нет драйвера) — проверь частоты в Adrenalin/диспетчере задач")
    return "\n".join(lines)


def save_report(dirpath=None, hw=None, name="hw_report.txt"):
    """Сохранить отчёт о железе в папку данных (или указанную). -> путь."""
    d = dirpath or core.DATA_DIR
    os.makedirs(d, exist_ok=True)
    hw = hw if hw is not None else detect_hardware()
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(report_text(hw))
        f.write("\n\n")
    try:
        with open(os.path.join(d, "hw_report.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(hw, f, ensure_ascii=False, indent=1)
    except (OSError, TypeError, ValueError):
        pass
    return p


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    h = detect_hardware()
    g = h["gpu"] or {}
    print(json.dumps({"gpu": g, "cpu": h["cpu"], "ram_gb": h["ram_gb"], "os": h["os"], "monitor": h["monitor"],
                      "game_exe": h["game_exe"], "config": h["config_path"], "config_exists": h["config_exists"]},
                     ensure_ascii=False, indent=1))
    print("auto profile:", recommend_profile(h)[:2])
    print("renderer:", recommend_renderer(h))
