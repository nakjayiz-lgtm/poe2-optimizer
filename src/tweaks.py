#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tweaks.py — безопасные твики Windows для PoE2 (порт windows_tweaks.ps1 на чистый Python, stdlib).

СЦЕНАРИИ (Settings → «Твики Windows»): turbo | carbon. Как применяется — НАПРЯМУЮ, без PowerShell:
значения реестра пишутся через winreg (ключи), план питания — через powercfg, службы — через запись
Start в HKLM. (powershell в проекте есть только в hwdetect и используется для ЧТЕНИЯ железа.)

  turbo  «Турбо (80 FPS)» — HKCU + powercfg, админ НЕ нужен:
    1) Game Mode ON   : HKCU\\Software\\Microsoft\\GameBar : AutoGameModeEnabled = 1 (DWORD)
    2) GameDVR OFF    : HKCU\\System\\GameConfigStore : GameDVR_Enabled = 0 (DWORD)
    3) AppCapture OFF : HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\GameDVR :
                       AppCaptureEnabled = 0, HistoricalCaptureEnabled = 0 (DWORD)
    4) Фоновые приложения/подсказки OFF : BackgroundAccessApplications.GlobalUserDisabled = 1,
                       ContentDeliveryManager (SystemPaneSuggestions/SilentInstalledApps/…) = 0
    5) План питания   : powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c (High Performance)
    6) Кэш шейдеров   : чистка %LOCALAPPDATA%\\D3DSCache и NVIDIA\\DXCache (пересоздаётся автоматически)

  carbon «Карбон (максимум)» — ВСЁ из turbo + служб, ТРЕБУЕТ прав администратора:
    7) Службы → отключены (Start=4) / печать → Вручную (Start=3): SysMain, WSearch, DiagTrack,
       Xbox-службы, RemoteRegistry, PhoneSvc, PnrpSvc, SharedAccess и др. (см. CARBON_SERVICES).
       Службы, без которых Windows не работает, не трогаются. Оригинальные Start сохраняются
       в бэкап и восстанавливаются откатом.
    8) План питания   : Ultimate Performance (если есть в системе), иначе High Performance.

    Если прав администратора нет — apply_all() НЕ меняет ничего и возвращает needs_admin=True
    (иначе часть настроек примется, часть нет, и откат будет неполным).

    Перед изменениями сохраняется JSON-бэкап (tweaks-backups/tweaks-backup-<ts>.json),
    путь к последнему бэкапу пишется в tweaks_state.json, всё логируется в windows_tweaks_log.md.

Чего модуль НЕ делает:
  * не трогает HAGS (HwSchMode), Defender, системные службы, необходимые для работы Windows;
  * не требует прав администратора для сценария turbo (status() — только чтение HKCU + powercfg);
  * не чистит кэши шейдеров сам по себе при status(): очистка выполняется в apply_all() и
    НЕ восстанавливается откатом, поэтому вынесена и в отдельную функцию clean_shader_caches();
  * не показывает консольных окон: все subprocess запускаются с CREATE_NO_WINDOW.

Формат бэкапа и state-файла совместим с windows_tweaks.ps1 (пути реестра в виде HKCU:\\...),
плюс поле "services" для сценария carbon.
Пути по умолчанию лежат рядом с модулем; переопределяются env-переменными:
  POE2OPT_TWEAK_BACKUP_DIR, POE2OPT_TWEAK_STATE, POE2OPT_TWEAK_LOG.

Ключи changed / errors:
  changed = [(key, old, new), ...], key in {"game_mode", "game_dvr", "app_capture",
             "historical_capture", "bg_apps", "cdm_*", "power_plan", "svc:<имя службы>"};
             old = None, если значения не было.
  errors  = [{"name": key, "path": "...", "error": "PermissionError: ..."}, ...]

CLI:  python tweaks.py status|apply|rollback [turbo|carbon]
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

try:
    import winreg
except ImportError:  # не Windows
    winreg = None

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
_GUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")

# (key, путь в формате PS1, имя значения, целевое значение)
REG_TWEAKS = [
    ("game_mode", r"HKCU:\Software\Microsoft\GameBar", "AutoGameModeEnabled", 1),
    ("game_dvr", r"HKCU:\System\GameConfigStore", "GameDVR_Enabled", 0),
    ("app_capture", r"HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", 0),
    ("historical_capture", r"HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR", "HistoricalCaptureEnabled", 0),
]
CACHE_DIRS = ("D3DSCache", r"NVIDIA\DXCache")

# ----------------------------------------------------------------- сценарии
# Как применяется: ВСЕ сценарии пишут напрямую через winreg (ключи реестра) и powercfg,
# PowerShell НЕ используется (powershell в проекте только читает железо в hwdetect).
#
#   turbo  — «Турбо (80 FPS)»: базовые твики + меньше фоновой активности. Только HKCU + powercfg,
#            прав администратора НЕ требует. Цель — убрать фоновую нагрузку, чтобы держать ~80 FPS.
#   carbon — «Карбон (максимум)»: всё из turbo + отключение неessentialных служб (HKLM).
#            Требует прав администратора; оригинальные типы запуска служб сохраняются в бэкап
#            и восстанавливаются откатом.
SCENARIOS = ("turbo", "carbon")

# Дополнительные HKCU-ключи сценария «Турбо»: фоновые приложения и подсказки/тихая установка off.
# Это реальное снижение фоновой активности (CPU/диск в фоне), а не «магия FPS».
TURBO_REG = [
    ("bg_apps", r"HKCU:\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
     "GlobalUserDisabled", 1),
    ("cdm_suggest", r"HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SystemPaneSuggestionsEnabled", 0),
    ("cdm_silent", r"HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SilentInstalledAppsEnabled", 0),
    ("cdm_spotlight", r"HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SubscribedContent-338388Enabled", 0),
    # встроенные визуальные эффекты Windows → «Обеспечить наилучшую работу»:
    # меньше работы у композитора (DWM) во время игры. Чисто HKCU, откат возвращает исходное.
    ("visual_fx", r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
     "VisualFXSetting", 2),
]

# Дополнительные HKLM-ключи только для «Карбон» (нужен админ): профиль мультимедиа Windows.
# Стандартные параметры ОС (SystemProfile), а не сторонние утилиты.
CARBON_REG = [
    # NetworkThrottlingIndex: по умолчанию 10 (0xa) — Windows держит резерв для сетевого мультимедиа;
    # 0xffffffff снимает это ограничение. SystemResponsiveness: по умолчанию 20 (% резерва для
    # «не-мультимедийных» задач), 0 отдаёт ресурс приоритетным приложениям.
    ("net_throttle", r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
     "NetworkThrottlingIndex", 0xFFFFFFFF),
    ("sys_resp", r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
     "SystemResponsiveness", 0),
]

# Службы сценария «Карбон»: (key, имя службы, целевой Start).
# Start: 2=Авто, 3=Вручную, 4=Отключено. Службы, без которых Windows не работает
# (RPC, DcomLaunch, EventLog, PlugPlay, Themes, Audiosrv, wuauserv, BITS, Defender и т.п.) НЕ трогаем.
CARBON_SERVICES = [
    ("sysmain", "SysMain", 4),              # Superfetch — фоновое предзагрузка/индексация
    ("wsearch", "WSearch", 4),              # индексация Windows Search
    ("diagtrack", "DiagTrack", 4),          # телеметрия/телеметрические задачи
    ("dmwappush", "dmwappushservice", 4),   # маршрутизация WAP-push
    ("retaildemo", "RetailDemo", 4),
    ("fax", "Fax", 4),
    ("wmpnet", "WMPNetworkSvc", 4),         # общая медиатека
    ("xblauth", "XblAuthManager", 4),       # Xbox Live (нет на Win11 — пропускается)
    ("xblsave", "XblGameSave", 4),
    ("xboxnet", "XboxNetApiSvc", 4),
    ("xboxgip", "XboxGipSvc", 4),
    ("mapsbroker", "MapsBroker", 4),        # загрузчик офлайн-карт
    ("lfsvc", "lfsvc", 4),                  # геолокация
    ("remotereg", "RemoteRegistry", 4),
    ("wisvc", "wisvc", 4),                  # Windows Insider
    ("phonesvc", "PhoneSvc", 4),            # телефония/связь с телефоном
    ("pnrp", "PnrpSvc", 4),                 # одноранговое разрешение имён
    ("icssvc", "icssvc", 4),                # мобильный хот-спот
    ("sharedaccess", "SharedAccess", 4),    # общий доступ к интернету (ICS)
    ("scardsvr", "SCardSvr", 4),            # смарт-карты
    ("segrmgr", "SEMgrSvc", 4),             # NFC/Secure Enclave
    ("wpcmon", "WpcMonSvc", 4),             # родительский контроль
    ("spooler", "Spooler", 3),              # печать → «Вручную» (запускается по запросу)
]
SERVICE_PATH = r"HKLM:\SYSTEM\CurrentControlSet\Services\%s"

# План питания: High Performance есть всегда; Ultimate Performance — только на некоторых редакциях.
ULTIMATE_GUID = "e9a42b02-d5df-448d-aa00-03f14749eb61"


def is_admin():
    """True — процесс запущен с правами администратора (нужно для сценария carbon)."""
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def needs_admin(scenario):
    """Сценарий требует прав администратора? (carbon пишет в HKLM)."""
    return scenario == "carbon"


def _ultimate_available():
    """Есть ли в системе схема Ultimate Performance (powercfg /list)."""
    try:
        return ULTIMATE_GUID.lower() in (_powercfg("/list") or "").lower()
    except Exception:  # noqa: BLE001
        return False


def scenario_reg(scenario):
    """[(key, path, name, new)] — реестр для сценария (база + дополнения)."""
    out = list(REG_TWEAKS)
    if scenario in SCENARIOS:
        out += TURBO_REG
    if scenario == "carbon":
        out += CARBON_REG
    return out


def scenario_services(scenario):
    """[(key, имя службы, Start)] — службы для сценария (сейчас только carbon)."""
    return list(CARBON_SERVICES) if scenario == "carbon" else []


def scenario_power_guid(scenario):
    """Целевой GUID плана питания для сценария."""
    if scenario == "carbon" and _ultimate_available():
        return ULTIMATE_GUID
    return HIGH_PERF_GUID


def scenario_label(scenario):
    return {"turbo": "Турбо (80 FPS)", "carbon": "Карбон (максимум)"}.get(scenario, scenario)

LOG_HEADER = (
    "# windows_tweaks — журнал\n\n"
    "Безопасные твики Windows (реестр HKCU/план питания/кэши). "
    "Откат: `windows_tweaks.ps1 -Command rollback` / `python tweaks.py rollback`.\n\n"
)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ----------------------------------------------------------------- пути (env-override)
def get_backup_dir():
    return os.environ.get("POE2OPT_TWEAK_BACKUP_DIR") or os.path.join(SCRIPT_DIR, "tweaks-backups")


def get_state_path():
    return os.environ.get("POE2OPT_TWEAK_STATE") or os.path.join(SCRIPT_DIR, "tweaks_state.json")


def get_log_path():
    return os.environ.get("POE2OPT_TWEAK_LOG") or os.path.join(SCRIPT_DIR, "windows_tweaks_log.md")


# ----------------------------------------------------------------- журнал
def _log(text):
    """Дописывает строку в журнал (UTF-8). Ошибки записи журнала не срывают твики."""
    path = get_log_path()
    entry = "- %s | %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), text)
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        new = not os.path.exists(path)
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            if new:
                f.write(LOG_HEADER)
            f.write(entry + "\n")
    except OSError:
        pass
    return entry


def _err_text(exc):
    return "%s: %s" % (type(exc).__name__, exc)


# ----------------------------------------------------------------- backend: реестр + powercfg
if winreg is not None:
    _HIVES = {
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKCR": winreg.HKEY_CLASSES_ROOT,
        "HKU": winreg.HKEY_USERS,
        "HKCC": winreg.HKEY_CURRENT_CONFIG,
    }
else:  # pragma: no cover
    _HIVES = {}


def _split_reg_path(path):
    """'HKCU:\\Software\\...' -> (hive, 'Software\\...')"""
    p = str(path).replace("/", "\\").strip()
    root, _, sub = p.partition(":")
    hive = _HIVES.get(root.upper())
    if hive is None:
        raise ValueError("неизвестный корень реестра: %r" % (path,))
    return hive, sub.lstrip("\\")


def _decode_console(data):
    if not data:
        return ""
    for enc in ("oem", "mbcs", "utf-8"):
        try:
            return data.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", "replace")


def _powercfg(*args):
    """Запуск powercfg без окна консоли. Возвращает stdout; при ошибке бросает RuntimeError."""
    proc = subprocess.run(
        ["powercfg", *args],
        capture_output=True,
        creationflags=_NO_WINDOW,
    )
    out = _decode_console(proc.stdout)
    if proc.returncode != 0:
        err = _decode_console(proc.stderr).strip() or out.strip()
        raise RuntimeError(
            "powercfg %s: код %d%s" % (" ".join(args), proc.returncode, (": " + err) if err else "")
        )
    return out


def _extract_guid(text):
    m = _GUID_RE.search(text or "")
    return m.group(0) if m else None


def _json_safe(value):
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    return value


class WindowsBackend:
    """Реальный backend: winreg (HKCU/HKLM) + powercfg + очистка каталогов кэша."""

    # --- реестр
    def reg_get(self, path, name):
        if winreg is None:
            return {"exists": False, "value": None}
        try:
            hive, sub = _split_reg_path(path)
            with winreg.OpenKey(hive, sub, 0, winreg.KEY_READ) as key:
                value, _typ = winreg.QueryValueEx(key, name)
            return {"exists": True, "value": _json_safe(value)}
        except (OSError, ValueError):
            return {"exists": False, "value": None}

    def reg_set(self, path, name, value, reg_type=None):
        """Создаёт ключ при необходимости и пишет значение. PermissionError пробрасывается."""
        hive, sub = _split_reg_path(path)
        if reg_type is None:
            if isinstance(value, int) and not isinstance(value, bool):
                reg_type = winreg.REG_DWORD
            else:
                reg_type = winreg.REG_SZ
        with winreg.CreateKeyEx(hive, sub, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, reg_type, value)

    def reg_delete(self, path, name):
        """Удаляет значение; если ключа/значения нет — не ошибка. PermissionError пробрасывается."""
        hive, sub = _split_reg_path(path)
        try:
            with winreg.OpenKey(hive, sub, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass

    # --- план питания
    def power_get_active(self):
        return _powercfg("/getactivescheme")

    def power_set_active(self, guid):
        _powercfg("/setactive", guid)

    # --- кэши
    def clean_dir(self, path):
        """Удаляет содержимое каталога. None — каталога нет; иначе число удалённых объектов."""
        if not os.path.isdir(path):
            return None
        try:
            names = os.listdir(path)
        except OSError:
            return 0
        removed = 0
        for n in names:
            full = os.path.join(path, n)
            try:
                if os.path.isdir(full) and not os.path.islink(full):
                    shutil.rmtree(full)
                else:
                    os.remove(full)
                removed += 1
            except OSError:
                pass
        return removed


_BACKEND = None


def get_backend():
    return _BACKEND if _BACKEND is not None else WindowsBackend()


def set_backend(backend):
    """Подменить backend (для тестов). None — вернуть реальный WindowsBackend."""
    global _BACKEND
    _BACKEND = backend


def reset_backend():
    set_backend(None)


# ----------------------------------------------------------------- status / backup helpers
def _reg_value(backend, path, name):
    try:
        r = backend.reg_get(path, name)
        if isinstance(r, dict) and r.get("exists"):
            return r.get("value")
        return None
    except Exception:
        return None


def _active_plan(backend):
    """(нормализованная строка вывода powercfg, guid или None). Исключения пробрасываются."""
    raw = " ".join(str(backend.power_get_active() or "").split())
    return raw, _extract_guid(raw)


def _fmt_val(v):
    return "не задано" if v is None else v


def _write_state(path):
    st = get_state_path()
    os.makedirs(os.path.dirname(st) or ".", exist_ok=True)
    with open(st, "w", encoding="utf-8", newline="\n") as f:
        f.write(path)


def _read_state():
    st = get_state_path()
    if not os.path.exists(st):
        return None
    try:
        with open(st, "r", encoding="utf-8-sig") as f:
            p = f.read().strip()
    except OSError:
        return None
    return p or None


def _last_backup():
    p = _read_state()
    return p if p and os.path.exists(p) else None


def _save_backup(backup, ts=None):
    """Пишет JSON-бэкап в backup_dir и обновляет state-файл. Возвращает путь бэкапа."""
    bdir = get_backup_dir()
    os.makedirs(bdir, exist_ok=True)
    ts = ts or backup.get("timestamp") or datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = os.path.join(bdir, "tweaks-backup-%s.json" % ts)
    path, n = base, 1
    while os.path.exists(path):
        path = base[:-5] + "-%d.json" % n
        n += 1
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(backup, f, ensure_ascii=False, indent=4)
    _write_state(path)
    return path


# ----------------------------------------------------------------- status
def status(scenario="turbo"):
    """Текущее состояние (только чтение, без прав администратора).

    {"game_mode": 0/1/None, "game_dvr": 0/1/None, "app_capture": 0/1/None,
     "power_plan": "Power Scheme GUID: <guid> (<имя>)", "high_performance_active": bool,
     "scenario": ..., "services": {"ok": n, "total": n, "changed": [имя, ...], "need_admin": bool}}
    None — значение в реестре не задано.
    """
    b = get_backend()
    values = {key: _reg_value(b, path, name) for key, path, name, _new in scenario_reg(scenario)}
    plan_line, guid = "", None
    try:
        plan_line, guid = _active_plan(b)
    except Exception:
        plan_line, guid = "", None
    return {
        "game_mode": values.get("game_mode"),
        "game_dvr": values.get("game_dvr"),
        "app_capture": values.get("app_capture"),
        "power_plan": plan_line,
        "high_performance_active": bool(guid and guid.lower() == HIGH_PERF_GUID),
        "scenario": scenario,
        "services": services_status(scenario),
    }


def services_status(scenario="carbon"):
    """Сколько служб сценария уже в целевом состоянии. Без прав администратора — только чтение
    (HKLM читается и обычным пользователем)."""
    b = get_backend()
    out = {"ok": 0, "total": 0, "changed": [], "missing": [], "need_admin": needs_admin(scenario) and not is_admin()}
    for _key, name, want in scenario_services(scenario):
        out["total"] += 1
        try:
            r = b.reg_get(SERVICE_PATH % name, "Start")
        except Exception:  # noqa: BLE001
            r = None
        if not isinstance(r, dict) or not r.get("exists"):
            out["missing"].append(name)   # службы нет в системе (например, Xbox на Win11)
            out["total"] -= 1
            continue
        if r.get("value") == want:
            out["ok"] += 1
        else:
            out["changed"].append(name)
    return out


# ----------------------------------------------------------------- apply
def apply_all(scenario="turbo"):
    """Применяет сценарий твиков.

    Сценарий применяется НАПРЯМУЮ: значения реестра пишутся через winreg (ключи), план питания —
    через powercfg, службы — через запись Start в HKLM. PowerShell не используется.

      turbo  — базовые твики + меньше фоновой активности (HKCU + powercfg), админ не нужен.
      carbon — всё из turbo + отключение служб (HKLM) → требует прав администратора.

    Возвращает {"ok": bool, "scenario": str, "changed": [(key, old, new), ...], "backup": path|None,
                "errors": [...], "needs_admin": bool, "cache_cleaned": [...]}.
    Бэкап сохраняется ДО изменений (реестр + план питания + типы запуска служб);
    если менять нечего — ok=True, changed=[], новый бэкап не создаётся.
    """
    if scenario not in SCENARIOS:
        scenario = "turbo"
    if needs_admin(scenario) and not is_admin():
        # Ничего не меняем: иначе часть настроек примется, а часть — нет, и откат будет неполным.
        _log("Сценарий %s: нужны права администратора — изменения не применялись" % scenario_label(scenario))
        return {"ok": False, "scenario": scenario, "changed": [], "backup": None, "errors": [],
                "needs_admin": True, "cache_cleaned": []}

    b = get_backend()
    errors = []
    changed = []
    planned = []  # (key, path, name, old, new)

    # 1) какие значения реестра реально надо менять
    for key, path, name, new in scenario_reg(scenario):
        try:
            old = b.reg_get(path, name)
        except Exception as ex:
            errors.append({"name": key, "path": path, "error": _err_text(ex)})
            _log("ОШИБКА чтения %s\\%s: %s" % (path, name, _err_text(ex)))
            continue
        if not isinstance(old, dict):
            old = {"exists": False, "value": None}
        exists = bool(old.get("exists"))
        value = old.get("value")
        if exists and value == new and type(value) is type(new):
            continue
        planned.append((key, path, name, {"exists": exists, "value": value}, new))

    # 2) службы (только сценарии, где они есть; отсутствующие в системе — пропуск, не ошибка)
    svc_planned = []  # (key, name, path, old_start, new_start)
    for key, name, want in scenario_services(scenario):
        path = SERVICE_PATH % name
        try:
            r = b.reg_get(path, "Start")
        except Exception as ex:
            errors.append({"name": key, "path": path, "error": _err_text(ex)})
            _log("ОШИБКА чтения службы %s: %s" % (name, _err_text(ex)))
            continue
        if not isinstance(r, dict) or not r.get("exists"):
            _log("Служба %s отсутствует в системе — пропущено" % name)
            continue
        old_start = r.get("value")
        if old_start == want:
            continue
        svc_planned.append((key, name, path, old_start, want))

    # 3) план питания
    target_guid = scenario_power_guid(scenario)
    old_guid, new_raw = None, ""
    try:
        old_raw, old_guid = _active_plan(b)
        del old_raw
    except Exception as ex:
        _log("План питания: не удалось определить активный GUID, пропущено (%s)" % _err_text(ex))
        old_guid = None
    plan_change = bool(old_guid) and old_guid.lower() != target_guid

    if not planned and not plan_change and not svc_planned:
        _log("Изменений нет (%s): реестр, план питания и службы уже в нужном состоянии"
             % scenario_label(scenario))
        return {"ok": not errors, "scenario": scenario, "changed": [], "backup": _last_backup(),
                "errors": errors, "needs_admin": False, "cache_cleaned": []}

    # 4) бэкап ДО любых изменений (формат совместим с windows_tweaks.ps1 + services)
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = {
        "timestamp": ts,
        "scenario": scenario,
        "registry": [{"path": path, "name": name, "old": old} for _k, path, name, old, _n in planned],
        "powerplan": old_guid if plan_change else None,
        "services": [{"key": k, "name": n, "path": p, "old": o, "new": w}
                     for k, n, p, o, w in svc_planned],
        "cacheclean": [],
        "hags": None,
    }
    try:
        backup_path = _save_backup(backup, ts)
    except OSError as ex:
        msg = _err_text(ex)
        _log("ОШИБКА: не удалось сохранить бэкап (%s) — изменения не применялись" % msg)
        errors.append({"name": "backup", "path": get_backup_dir(), "error": msg})
        return {"ok": False, "scenario": scenario, "changed": [], "backup": None, "errors": errors,
                "needs_admin": False, "cache_cleaned": []}
    _log("Бэкап сохранён: %s (сценарий %s)" % (backup_path, scenario_label(scenario)))

    # 5) применяем значения реестра
    for key, path, name, old, new in planned:
        old_disp = _fmt_val(old["value"] if old.get("exists") else None)
        try:
            b.reg_set(path, name, new)
            changed.append((key, old["value"] if old.get("exists") else None, new))
            if key == "game_mode":
                _log("Game Mode: AutoGameModeEnabled %s (старое: %s)" % (new, old_disp))
            else:
                _log("Реестр: %s\\%s = %s (старое: %s)" % (path, name, new, old_disp))
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": key, "path": path, "error": msg})
            _log("ОШИБКА: %s\\%s = %s: %s" % (path, name, new, msg))

    # 6) службы (HKLM; без админа сюда не доходим — проверка в начале)
    for key, name, path, old_start, new_start in svc_planned:
        try:
            b.reg_set(path, "Start", new_start)
            changed.append(("svc:" + name, old_start, new_start))
            _log("Служба %s: Start %s → %s" % (name, _fmt_val(old_start), new_start))
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": key, "path": path, "error": msg})
            _log("ОШИБКА службы %s: %s" % (name, msg))

    # 7) план питания
    if plan_change:
        try:
            b.power_set_active(target_guid)
            new_raw, new_guid = _active_plan(b)
            if not new_guid or new_guid.lower() != target_guid:
                raise RuntimeError("после setactive активен другой план: %s" % (new_raw or "<не определено>"))
            changed.append(("power_plan", old_guid, target_guid))
            _log("План питания: был %s -> %s (сейчас: %s)"
                 % (old_guid, "Ultimate Performance" if target_guid == ULTIMATE_GUID else "High Performance", new_raw))
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": "power_plan", "path": "powercfg", "error": msg})
            _log("ОШИБКА: план питания не переключён: %s" % msg)

    # 8) кэш шейдеров — чистится в рамках сценария (не восстанавливается откатом, пересоздаётся
    #    игрой/драйвером): убирает подвисания на первых заходах в зону.
    cache_cleaned = []
    try:
        cache_cleaned = clean_shader_caches(b)
    except Exception as ex:  # noqa: BLE001
        _log("Кэш шейдеров: ошибка (%s) — пропущено" % _err_text(ex))

    return {"ok": not errors, "scenario": scenario, "changed": changed, "backup": backup_path,
            "errors": errors, "needs_admin": False, "cache_cleaned": cache_cleaned}


# ----------------------------------------------------------------- rollback
def rollback():
    """Откат последнего бэкапа (путь берётся из state-файла) с проверкой результата.

    Возвращает {"ok": bool, "restored": [имя значения | "power_plan", ...],
                "backup": path|None, "errors": [...]}.
    """
    b = get_backend()
    errors = []
    restored = []

    state = get_state_path()
    if not os.path.exists(state):
        _log("ROLLBACK: бэкап не найден (%s), откат невозможен" % state)
        return {
            "ok": False, "restored": [], "backup": None,
            "errors": [{"name": "state", "path": state, "error": "файл состояния не найден"}],
        }
    try:
        with open(state, "r", encoding="utf-8-sig") as f:
            bpath = f.read().strip()
    except OSError as ex:
        msg = _err_text(ex)
        _log("ROLLBACK: не удалось прочитать %s: %s" % (state, msg))
        return {"ok": False, "restored": [], "backup": None,
                "errors": [{"name": "state", "path": state, "error": msg}]}
    if not bpath or not os.path.exists(bpath):
        _log("ROLLBACK: файл бэкапа отсутствует: %s" % bpath)
        return {"ok": False, "restored": [], "backup": bpath or None,
                "errors": [{"name": "backup", "path": bpath, "error": "файл бэкапа отсутствует"}]}
    try:
        with open(bpath, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("бэкап не является JSON-объектом")
    except (OSError, ValueError) as ex:
        msg = _err_text(ex)
        _log("ROLLBACK: не удалось прочитать бэкап %s: %s" % (bpath, msg))
        return {"ok": False, "restored": [], "backup": bpath,
                "errors": [{"name": "backup", "path": bpath, "error": msg}]}

    # 1) значения реестра
    for e in data.get("registry") or []:
        if not isinstance(e, dict):
            continue
        path, name = e.get("path"), e.get("name")
        old = e.get("old") if isinstance(e.get("old"), dict) else {}
        try:
            if not path or not name:
                raise ValueError("в записи бэкапа нет path/name")
            if old.get("exists"):
                val = old.get("value")
                b.reg_set(path, name, val)
                now = b.reg_get(path, name)
                if not (isinstance(now, dict) and now.get("exists") and now.get("value") == val):
                    raise RuntimeError("проверка не прошла: сейчас %r" % (now,))
                restored.append(name)
                _log("ROLLBACK: %s\\%s = %s" % (path, name, val))
            else:
                b.reg_delete(path, name)
                now = b.reg_get(path, name)
                if isinstance(now, dict) and now.get("exists"):
                    raise RuntimeError("проверка не прошла: значение всё ещё существует (%r)" % (now.get("value"),))
                restored.append(name)
                _log("ROLLBACK: %s\\%s удалён (ключа не было)" % (path, name))
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": name or "?", "path": path or "?", "error": msg})
            _log("ROLLBACK ОШИБКА: %s\\%s: %s" % (path, name, msg))

    # 1b) службы (сценарий «Карбон»): восстанавливаем прежний тип запуска
    for s in data.get("services") or []:
        if not isinstance(s, dict):
            continue
        name, path = s.get("name"), s.get("path")
        old = s.get("old")
        try:
            if not path or not name:
                raise ValueError("в записи бэкапа нет path/name")
            if old is None:
                # значения не было — удаляем Start (служба вернётся к поведению по умолчанию)
                b.reg_delete(path, "Start")
                restored.append("svc:" + name)
                _log("ROLLBACK: служба %s — Start удалён (ключа не было)" % name)
                continue
            b.reg_set(path, "Start", old)
            now = b.reg_get(path, "Start")
            if not (isinstance(now, dict) and now.get("exists") and now.get("value") == old):
                raise RuntimeError("проверка не прошла: сейчас %r" % (now,))
            restored.append("svc:" + name)
            _log("ROLLBACK: служба %s: Start = %s" % (name, old))
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": "svc:" + str(name), "path": path or "?", "error": msg})
            _log("ROLLBACK ОШИБКА службы %s: %s" % (name, msg))

    # 2) план питания
    old_plan = data.get("powerplan")
    if old_plan:
        try:
            b.power_set_active(str(old_plan))
            new_raw, new_guid = _active_plan(b)
            if not new_guid or new_guid.lower() != str(old_plan).lower():
                raise RuntimeError("проверка не прошла: активен %s" % (new_raw or "<не определено>"))
            restored.append("power_plan")
            _log("ROLLBACK: план питания восстановлен: %s" % old_plan)
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": "power_plan", "path": "powercfg", "error": msg})
            _log("ROLLBACK ОШИБКА: план питания %s: %s" % (old_plan, msg))

    # 3) HAGS — только если он был в бэкапе (бэкап от PS1 с флагом -EnableHAGS/-DisableHAGS)
    hags = data.get("hags")
    if isinstance(hags, dict) and isinstance(hags.get("old"), dict):
        hp, hn, hv = hags.get("path"), hags.get("name") or "HwSchMode", hags["old"].get("value")
        try:
            if not hp:
                raise ValueError("в записи hags нет path")
            b.reg_set(hp, hn, hv)
            now = b.reg_get(hp, hn)
            if not (isinstance(now, dict) and now.get("exists") and now.get("value") == hv):
                raise RuntimeError("проверка не прошла: сейчас %r" % (now,))
            restored.append(hn)
            _log("ROLLBACK: HAGS %s = %s" % (hn, hv))
        except Exception as ex:
            msg = _err_text(ex)
            errors.append({"name": hn, "path": hp or "?", "error": msg})
            _log("ROLLBACK HAGS ошибка (нужны права админа): %s" % msg)

    # 4) кэши не восстанавливаются — только запись в журнал
    for c in data.get("cacheclean") or []:
        if isinstance(c, dict):
            _log("ROLLBACK: кэш %s не восстанавливается (%s файлов удалено ранее) — пересоздаётся автоматически"
                 % (c.get("dir"), c.get("files")))

    _log("ROLLBACK завершён из %s" % bpath)
    return {"ok": not errors, "restored": restored, "backup": bpath, "errors": errors}


# ----------------------------------------------------------------- очистка кэшей шейдеров (отдельно!)
def clean_shader_caches(backend=None):
    """Аналог шага 5 PS1: очищает %LOCALAPPDATA%\\D3DSCache и %LOCALAPPDATA%\\NVIDIA\\DXCache.

    НЕ вызывается из apply_all() и НЕ восстанавливается откатом (кэш пересоздаётся игрой/драйвером).
    Возвращает список записей [{"dir": path, "files": n}, ...] (формат поля cacheclean бэкапа).
    """
    b = backend or get_backend()
    local = os.environ.get("LOCALAPPDATA") or ""
    records = []
    if not local:
        _log("Кэш шейдеров: LOCALAPPDATA не задан, пропущено")
        return records
    for rel in CACHE_DIRS:
        d = os.path.join(local, rel)
        try:
            n = b.clean_dir(d)
        except Exception as ex:
            msg = _err_text(ex)
            _log("Кэш шейдеров: ошибка очистки %s: %s" % (d, msg))
            records.append({"dir": d, "files": 0, "error": msg})
            continue
        if n is None:
            _log("Кэш шейдеров: каталог отсутствует: %s" % d)
        else:
            records.append({"dir": d, "files": n})
            _log("Кэш шейдеров очищен: %s (%d объектов) — НЕ восстанавливается откатом, пересоздаётся автоматически"
                 % (d, n))
    return records


# ----------------------------------------------------------------- CLI
def _cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = (argv[0] if argv else "status").lower()
    # необязательный второй аргумент — сценарий (turbo|carbon), по умолчанию turbo
    scen = (argv[1].lower() if len(argv) > 1 else "turbo")
    if scen not in SCENARIOS:
        print("Неизвестный сценарий: %s (доступны: %s)" % (scen, ", ".join(SCENARIOS)))
        return 2

    if cmd == "status":
        st = status(scen)
        print("Сценарий: %s" % scenario_label(scen))
        print("Game Mode (AutoGameModeEnabled): %s" % _fmt_val(st["game_mode"]))
        print("GameDVR_Enabled: %s" % _fmt_val(st["game_dvr"]))
        print("AppCaptureEnabled: %s" % _fmt_val(st["app_capture"]))
        print("Активный план питания: %s" % (st["power_plan"] or "не определено"))
        print("High Performance активен: %s" % ("да" if st["high_performance_active"] else "нет"))
        svc = st.get("services") or {}
        if scen == "carbon":
            print("Службы: %d из %d в целевом состоянии; не отключены: %s"
                  % (svc.get("ok", 0), svc.get("total", 0), ", ".join(svc.get("changed") or []) or "—"))
            if svc.get("need_admin"):
                print("  (для отключения служб нужны права администратора)")
        return 0

    if cmd == "apply":
        r = apply_all(scen)
        if r.get("needs_admin"):
            print("Сценарий %s требует прав администратора: запустите от имени администратора."
                  % scenario_label(scen))
            return 1
        if r["changed"]:
            for key, old, new in r["changed"]:
                print("  %s: %s -> %s" % (key, _fmt_val(old), new))
        else:
            print("Изменений нет")
        if r.get("cache_cleaned"):
            print("Кэш шейдеров очищен: %d каталог(ов) — восстанавливается автоматически"
                  % len(r["cache_cleaned"]))
        print("Бэкап: %s" % (r.get("backup") or "нет"))
        for e in r.get("errors") or []:
            print("ОШИБКА: %s (%s): %s" % (e.get("name"), e.get("path"), e.get("error")))
        print("Готово." if r["ok"] else "Завершено с ошибками.")
        return 0 if r["ok"] else 1

    if cmd == "rollback":
        r = rollback()
        for n in r.get("restored") or []:
            print("  восстановлено: %s" % n)
        print("Бэкап: %s" % (r.get("backup") or "нет"))
        for e in r.get("errors") or []:
            print("ОШИБКА: %s (%s): %s" % (e.get("name"), e.get("path"), e.get("error")))
        print("Откат завершён." if r["ok"] else "Откат завершён с ошибками.")
        return 0 if r["ok"] else 1

    print("Использование: python tweaks.py status|apply|rollback [turbo|carbon]")
    return 2


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(_cli())
