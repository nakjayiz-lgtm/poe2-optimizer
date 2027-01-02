#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
poe2opt — ядро оптимизатора Path of Exile 2 (только INI-конфиг игры, ToS-safe).

Работает только с poe2_production_Config.ini (обычный INI-файл в Documents\\My Games).
Ничего не делает с памятью, процессами и исполняемыми файлами игры.

CLI:
  list                — показать пресеты и отличия от текущего конфига
  apply <preset>      — применить пресет (performance|balanced|quality) [--dry-run]
  rollback            — восстановить последний бэкап конфига
  status              — текущие значения управляемых ключей
  verify              — проверка читаемости конфига, ключей и допустимости значений
  log                 — показать журнал poe2opt_log.md

GUI-меню: poe2opt_gui.py (или poe2opt_gui.bat).

Пути можно переопределить переменными окружения (используется автотестами):
  POE2OPT_CONFIG, POE2OPT_BACKUP_DIR, POE2OPT_STATE, POE2OPT_LOG
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import time

# Каталог ресурсов: рядом со скриптом (dev) или во временной папке PyInstaller (--onefile).
FROZEN = bool(getattr(sys, "frozen", False))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", SCRIPT_DIR)
APP_NAME = "PoE2Optimizer"
APP_VERSION = "4.8.2"
RENDERER_CHOICES = ("DirectX12", "Vulkan")
DONATE_URL = "https://donatex.gg/donate/kailonely"
RELEASES_URL = "https://github.com/nakjayiz-lgtm/poe2-optimizer/releases/latest"


def resource_path(*parts):
    return os.path.join(RES_DIR, *parts)


def data_dir():
    """Каталог для бэкапов/логов/настроек: портативно рядом с инструментом, для exe — %LOCALAPPDATA%."""
    env = os.environ.get("POE2OPT_DATA_DIR")
    if env:
        return env
    if FROZEN:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, APP_NAME)
    return SCRIPT_DIR


DATA_DIR = data_dir()


def _documents_dirs():
    home = os.path.expanduser("~")
    out = []
    try:
        import ctypes
        import ctypes.wintypes as wt
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_PERSONAL = 5 (Мои документы, учитывает OneDrive/перенос)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
            out.append(buf.value)
    except Exception:  # noqa: BLE001
        pass
    out += [os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents")]
    return out


def default_config_path():
    for d in _documents_dirs():
        p = os.path.join(d, "My Games", "Path of Exile 2", "poe2_production_Config.ini")
        if os.path.exists(p):
            return p
    return os.path.join(os.path.expanduser("~"), "Documents", "My Games", "Path of Exile 2",
                        "poe2_production_Config.ini")


CONFIG_PATH = os.environ.get("POE2OPT_CONFIG") or default_config_path()
BACKUP_DIR = os.environ.get("POE2OPT_BACKUP_DIR", os.path.join(DATA_DIR, "poe2opt-backups"))
BACKUP_DIR_GAME = os.environ.get(
    "POE2OPT_BACKUP_DIR", os.path.join(os.path.dirname(CONFIG_PATH), "poe2opt-backups")
)
STATE_PATH = os.environ.get("POE2OPT_STATE", os.path.join(DATA_DIR, "poe2opt_state.txt"))
LOG_PATH = os.environ.get("POE2OPT_LOG", os.path.join(DATA_DIR, "poe2opt_log.md"))
USER_SETTINGS_PATH = os.environ.get("POE2OPT_USER_SETTINGS", os.path.join(DATA_DIR, "user_settings.json"))

# Имя процесса игры (для поиска запущенной игры / замеров)
GAME_PROCESSES = ("PathOfExileSteam.exe", "PathOfExile.exe", "PathOfExile_x64.exe")
GAME_EXE = ""  # заполняется при старте GUI/CLI через hwdetect.find_game_exe()


def set_config_path(path):
    """Сменить путь к конфигу (ручной выбор в настройках) и пересчитать производные пути."""
    global CONFIG_PATH, BACKUP_DIR_GAME
    CONFIG_PATH = path
    if not os.environ.get("POE2OPT_BACKUP_DIR"):
        BACKUP_DIR_GAME = os.path.join(os.path.dirname(CONFIG_PATH), "poe2opt-backups")


def load_user_settings():
    try:
        with open(USER_SETTINGS_PATH, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def save_user_settings(d):
    try:
        os.makedirs(os.path.dirname(USER_SETTINGS_PATH) or ".", exist_ok=True)
        with open(USER_SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        return True
    except Exception:  # noqa: BLE001
        return False

# ------------------------------------------------------------------ схема настроек и профили (данные в data/*.json)
def _load_json(name):
    with open(resource_path('data', name), encoding='utf-8') as f:
        return json.load(f)


SETTINGS_DATA = _load_json('settings.json')
PROFILES_DATA = _load_json('profiles.json')

# impact: high | medium | low | none
IMPACT_ORDER = {'high': 0, 'medium': 1, 'low': 2, 'none': 3}


def _setting_from_json(d):
    s = dict(d)
    s['label'] = d['label']['ru']
    s['hint'] = d['hint']['ru']
    s['label_en'] = d['label'].get('en', s['label'])
    s['hint_en'] = d['hint'].get('en', s['hint'])
    s['impact_ru'] = {'high': 'высокий', 'medium': 'средний', 'low': 'низкий', 'none': '—'}.get(s.get('impact'), '—')
    return s


SETTINGS = [_setting_from_json(d) for d in SETTINGS_DATA['settings']]
SETTINGS_BY_KEY = {(s['sec'], s['key']): s for s in SETTINGS}
GROUPS = SETTINGS_DATA['groups']
GROUP_TITLES = {g['id']: g['title']['ru'] for g in GROUPS}


def group_title(gid, lang='ru'):
    for g in GROUPS:
        if g['id'] == gid:
            return g['title'].get(lang, g['title']['ru'])
    return gid


def label_of(s, lang='ru'):
    """Название настройки на языке интерфейса."""
    return s.get('label_en', s.get('label', '')) if lang == 'en' else s.get('label', '')


def hint_of(s, lang='ru'):
    """Подсказка к настройке на языке интерфейса."""
    return s.get('hint_en', s.get('hint', '')) if lang == 'en' else s.get('hint', '')


def _kv_to_tuples(values):
    out = {}
    for k, v in values.items():
        sec, key = k.split('.', 1)
        out[(sec, key)] = str(v)
    return out


PRESET_VALUES = {name: _kv_to_tuples(p['values']) for name, p in PROFILES_DATA['profiles'].items()}
PRESET_TITLES = {name: p['title']['ru'] for name, p in PROFILES_DATA['profiles'].items()}
PRESET_DESCS = {name: p['desc']['ru'] for name, p in PROFILES_DATA['profiles'].items()}
PRESETS = {name: [(s, k, v) for (s, k), v in vals.items()] for name, vals in PRESET_VALUES.items()}
CLARITY_PRESETS = PROFILES_DATA.get('clarity_presets', {})
AUTO_RULES = PROFILES_DATA.get('auto', {})
PROFILE_ORDER = sorted(PROFILES_DATA['profiles'], key=lambda n: PROFILES_DATA['profiles'][n].get('order', 99))


def profile_values(name, clarity=None, renderer=None):
    """Значения профиля (sec,key,val); clarity — один из clarity_presets (накладывается сверху);
    renderer — 'DirectX12'/'Vulkan' (добавляется к профилю; None/неизвестное — рендерер не трогаем)."""
    vals = list(PRESETS[name])
    if clarity and clarity in CLARITY_PRESETS:
        over = _kv_to_tuples(CLARITY_PRESETS[clarity]['values'])
        vals = [c for c in vals if (c[0], c[1]) not in over] + [(s, k, v) for (s, k), v in over.items()]
    if renderer in RENDERER_CHOICES:
        vals = [c for c in vals if (c[0], c[1]) != ("DISPLAY", "renderer_type")] + \
               [("DISPLAY", "renderer_type", renderer)]
    return vals


# ------------------------------------------------------------------ INI I/O
def read_lines(path=None):
    with open(path or CONFIG_PATH, "r", encoding="utf-8-sig", newline="") as f:
        return f.readlines()


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_ini(lines):
    """-> dict[(section,key)] = value."""
    d, sec = {}, None
    for line in lines:
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^\[(.+)\]$", s)
        if m:
            sec = m.group(1)
            continue
        if "=" in s and sec is not None:
            k, v = s.split("=", 1)
            d[(sec, k.strip())] = v
    return d


def apply_changes(lines, changes):
    """
    Возвращает (new_lines, applied, missing).
    applied: [(sec,key,old,new)], missing: [(sec,key)] — секция/ключ не найдены.
    Порядок строк и все посторонние секции/ключи сохраняются.
    """
    sections = {}
    cur, start = None, 0
    for i, line in enumerate(lines):
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", line.rstrip("\r\n"))
        if m:
            if cur is not None:
                sections[cur] = (start, i)
            cur, start = m.group(1), i
    if cur is not None:
        sections[cur] = (start, len(lines))

    new_lines = list(lines)
    applied, missing = [], []
    inserts = {}   # секция -> [(pos, text)]
    edits = []     # (idx, text, rec)
    for sec, key, new_val in changes:
        if sec not in sections:
            missing.append((sec, key))
            continue
        s, e = sections[sec]
        found = False
        for i in range(s, e):
            m = re.match(r"^(\s*)" + re.escape(key) + r"(\s*=\s*)(.*?)(\r?\n?)$", new_lines[i])
            if m:
                old = new_lines[i].split("=", 1)[1].strip()
                edits.append((i, f"{m.group(1)}{key}{m.group(2)}{new_val}{m.group(4)}", (sec, key, old, new_val)))
                found = True
                break
        if not found:
            missing.append((sec, key))
            inserts.setdefault(sec, []).append((e, f"{key}={new_val}\n"))
    for i, text, rec in sorted(edits, key=lambda x: -x[0]):
        new_lines[i] = text
    for sec, items in inserts.items():
        for pos, text in sorted(items, key=lambda x: -x[0]):
            new_lines.insert(pos, text)
    applied = [rec for _, _, rec in edits]
    return new_lines, applied, missing


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_write(text):
    os.makedirs(os.path.dirname(LOG_PATH) or ".", exist_ok=True)
    new = not os.path.exists(LOG_PATH)
    with open(LOG_PATH, "a", encoding="utf-8", newline="\n") as f:
        if new:
            f.write("# poe2opt — журнал изменений\n\n")
            f.write("Инструмент: `tools/poe2_optimizer/poe2opt.py` / `poe2opt_gui.py`. Только конфиг PoE2 (INI).\n\n")
        f.write(text)


def backup_config():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"poe2opt-backup-{ts}.ini"
    dst = os.path.join(BACKUP_DIR, name)
    shutil.copy2(CONFIG_PATH, dst)
    try:
        if os.path.normcase(os.path.abspath(BACKUP_DIR_GAME)) != os.path.normcase(os.path.abspath(BACKUP_DIR)):
            os.makedirs(BACKUP_DIR_GAME, exist_ok=True)
            shutil.copy2(dst, os.path.join(BACKUP_DIR_GAME, name))
    except OSError:
        pass
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        f.write(dst)
    return dst


def last_backup():
    if not os.path.exists(STATE_PATH):
        return None
    with open(STATE_PATH, encoding="utf-8") as f:
        p = f.read().strip()
    return p if p and os.path.exists(p) else None


def write_config_lines(new_lines):
    """Запись конфига атомарно, с сохранением BOM и переводов строк исходника."""
    with open(CONFIG_PATH, "rb") as f:
        has_bom = f.read(3) == b"\xef\xbb\xbf"
    tmp = CONFIG_PATH + ".poe2opt.tmp"
    enc = "utf-8-sig" if has_bom else "utf-8"
    with open(tmp, "w", encoding=enc, newline="") as f:
        f.writelines(new_lines)
    os.replace(tmp, CONFIG_PATH)


# ------------------------------------------------------------------ операции
def diff_changes(changes, lines=None):
    """Отфильтровать изменения, совпадающие с текущими значениями.
    -> (cur, effective_changes, unknown_keys)"""
    cur = parse_ini(lines if lines is not None else read_lines())
    eff, unknown = [], []
    for sec, key, val in changes:
        if (sec, key) not in cur:
            unknown.append((sec, key))
            continue
        if cur[(sec, key)] != str(val):
            eff.append((sec, key, str(val)))
    return cur, eff, unknown


def apply_values(changes, dry_run=False, source="cli"):
    """
    Применить список (sec, key, value) к конфигу.
    Возвращает dict: applied [(sec,key,old,new)], missing, backup, unchanged, dry_run, log_entry.
    """
    lines = read_lines()
    cur, eff, missing = diff_changes(changes, lines)
    if not eff:
        return {"applied": [], "missing": missing, "backup": None, "dry_run": dry_run, "unchanged": True}
    new_lines, applied, missing2 = apply_changes(lines, eff)
    missing = missing + missing2
    if dry_run or not applied:
        return {"applied": applied, "missing": missing, "backup": None, "dry_run": dry_run, "unchanged": not applied}
    bpath = backup_config()
    write_config_lines(new_lines)
    entry = f"## {now()} — apply ({source})\n\n"
    entry += f"- Бэкап: `{bpath}` (+ копия в `{BACKUP_DIR_GAME}`)\n"
    entry += f"- SHA256 до: `{file_hash(bpath)}`, после: `{file_hash(CONFIG_PATH)}`\n"
    entry += f"- Изменений: {len(applied)}\n"
    for sec, key, old, new in applied:
        entry += f"  - `[{sec}] {key}`: `{old}` → `{new}`\n"
    if missing:
        entry += "- Пропущены (не найдены в конфиге): " + ", ".join(f"`[{s}] {k}`" for s, k in missing) + "\n"
    entry += "\n"
    log_write(entry)
    return {"applied": applied, "missing": missing, "backup": bpath, "dry_run": dry_run,
            "unchanged": False, "log_entry": entry}


def rollback_last():
    """Восстановить последний бэкап. -> dict(ok, backup, before, after, exists)"""
    bpath = last_backup()
    if not bpath:
        return {"ok": False, "backup": None, "reason": "нет бэкапа (файл poe2opt_state.txt отсутствует)"}
    before = file_hash(CONFIG_PATH) if os.path.exists(CONFIG_PATH) else None
    ref = file_hash(bpath)
    shutil.copy2(bpath, CONFIG_PATH)
    ok = file_hash(CONFIG_PATH) == ref
    entry = f"## {now()} — rollback\n\n"
    entry += f"- Восстановлен из: `{bpath}`\n"
    entry += f"- SHA256 до отката: `{before}`, эталон бэкапа: `{ref}`, совпало: {ok}\n\n"
    log_write(entry)
    return {"ok": ok, "backup": bpath, "before": before, "after": ref, "exists": True}


def restore_backup_file(bpath):
    """Восстановить КОНКРЕТНЫЙ файл-бэкап в CONFIG_PATH (без изменения state). -> bool (SHA совпал)."""
    try:
        if not bpath or not os.path.exists(bpath):
            return False
        ref = file_hash(bpath)
        shutil.copy2(bpath, CONFIG_PATH)
        return file_hash(CONFIG_PATH) == ref
    except OSError:
        return False


def launch_and_verify(exe=None, timeout=75.0, stable=18.0, poll=1.0,
                      starter=None, alive=None, window=None,
                      backup_path=None, auto_rollback=True, do_log=True):
    """Запустить игру и убедиться, что она реально стартовала, с авто-откатом конфига при раннем крахе.

    Параметры запуска/опроса можно подменить для автотеста (starter/alive/window).
      * starter(exe) — как запустить (по умолчанию os.startfile).
      * alive() -> truthy — процесс игры существует (по умолчанию game_pid()).
      * window() -> truthy — у процесса есть главное окно (необязательно).
    Состояния результата: "ok" (процесс прожил stable c + окно/стабильность),
      "already_running", "crashed" (процесс появился и рано исчез),
      "no_process" (процесс не появился за timeout), "inconclusive" (жив, но окно не найдено).
    При crashed/no_process и auto_rollback + существующий backup_path конфиг восстанавливается байт-в-байт.
    """
    starter = starter or (lambda e: os.startfile(e))
    alive = alive or (lambda: game_pid())
    window = window or (lambda: None)
    result = {"status": "unknown", "ok": False, "pid": None, "window_seen": False,
              "lived_s": 0.0, "waited_s": 0.0, "rolled_back": False, "backup": backup_path,
              "error": None}

    try:
        if alive():
            result.update(status="already_running", ok=True)
            return result
    except Exception:  # noqa: BLE001
        pass

    t0 = time.time()
    try:
        starter(exe)
    except Exception as e:  # noqa: BLE001
        result.update(status="launch_error", error=str(e))
        if auto_rollback and backup_path:
            result["rolled_back"] = restore_backup_file(backup_path)
        return result

    seen_at = None
    while time.time() - t0 < timeout:
        time.sleep(poll)
        elapsed = time.time() - t0
        try:
            p = alive()
        except Exception:  # noqa: BLE001
            p = None
        try:
            w = window()
        except Exception:  # noqa: BLE001
            w = None
        if w:
            result["window_seen"] = True
        if p and seen_at is None:
            seen_at = time.time()
            result["pid"] = p if not isinstance(p, bool) else True
        if seen_at is not None:
            lived = time.time() - seen_at
            result["lived_s"] = round(lived, 1)
            # процесс был, но исчез до порога стабильности -> ранний выход/краш
            if not p and lived < stable:
                result["waited_s"] = round(elapsed, 1)
                result["status"] = "crashed"
                if auto_rollback and backup_path:
                    result["rolled_back"] = restore_backup_file(backup_path)
                    if do_log:
                        log_write(f"## {now()} — launch verify: CRASH, auto-rollback\n\n"
                                  f"- Игра завершилась через {lived:.1f} c после запуска; "
                                  f"конфиг откачен из `{backup_path}` (ok={result['rolled_back']}).\n\n")
                return result
            # стабильно живёт stable секунд: старт успешен (окно — бонус)
            if lived >= stable and (result["window_seen"] or window is None or window() is None):
                result["waited_s"] = round(elapsed, 1)
                result["status"] = "ok"
                result["ok"] = True
                return result

    # таймаут
    result["waited_s"] = round(time.time() - t0, 1)
    if seen_at is None:
        result["status"] = "no_process"
        if auto_rollback and backup_path:
            result["rolled_back"] = restore_backup_file(backup_path)
            if do_log:
                log_write(f"## {now()} — launch verify: NO PROCESS, auto-rollback\n\n"
                          f"- Процесс игры не появился за {timeout:.0f} c; конфиг откачен "
                          f"из `{backup_path}` (ok={result['rolled_back']}).\n\n")
    else:
        # процесс жив, но окно/стабильность не подтвердились — возможно, обновление/ласчер;
        # авто-откат здесь ложно-положителен, поэтому не откатываем.
        result["status"] = "inconclusive"
    return result


def validate_value(setting, value):
    """Проверить/нормализовать значение настройки. -> (ok, normalized, error_text)"""
    t = setting["type"]
    if t == "choice":
        return (value in setting["options"]), value, None if value in setting["options"] else \
            f"«{setting['label']}»: допустимо {', '.join(setting['options'])}"
    if t == "bool":
        return (value in ("true", "false")), value, None if value in ("true", "false") else \
            f"«{setting['label']}»: ожидается true/false"
    if t == "int":
        try:
            n = int(str(value).strip())
        except ValueError:
            return False, value, f"«{setting['label']}»: нужно целое число"
        if "min" in setting and n < setting["min"] or "max" in setting and n > setting["max"]:
            return False, value, f"«{setting['label']}»: допустимо {setting.get('min')}..{setting.get('max')}"
        return True, str(n), None
    if t == "float":
        try:
            x = float(str(value).strip().replace(",", "."))
        except ValueError:
            return False, value, f"«{setting['label']}»: нужно число"
        if "min" in setting and x < setting["min"] or "max" in setting and x > setting["max"]:
            return False, value, f"«{setting['label']}»: допустимо {setting.get('min')}..{setting.get('max')}"
        return True, ("%g" % x), None
    return True, value, None


def verify_problems():
    """-> (lines: list[str], problems: int)"""
    lines_out = []
    problems = 0
    try:
        lines = read_lines()
    except Exception as e:  # noqa: BLE001
        return [f"Файл не читается: {e}"], 1
    cur = parse_ini(lines)
    lines_out.append(f"Файл читается: строк {len(lines)}, ключей {len(cur)}.")
    for s in SETTINGS:
        k = (s["sec"], s["key"])
        if k not in cur:
            lines_out.append(f"  !! отсутствует ключ [{s['sec']}] {s['key']}")
            problems += 1
            continue
        ok, _, err = validate_value(s, cur[k])
        if not ok:
            lines_out.append(f"  !! недопустимое значение [{s['sec']}] {s['key']} = {cur[k]!r}: {err}")
            problems += 1
    lines_out.append("Совпадение с пресетами:")
    for name, vals in PRESET_VALUES.items():
        match = sum(1 for (sec, key), v in vals.items() if cur.get((sec, key)) == v)
        lines_out.append(f"  {name}: {match}/{len(vals)}")
    lines_out.append(f"VERIFY: {'OK' if problems == 0 else 'проблем: ' + str(problems)}")
    return lines_out, problems


def current_snapshot():
    """Краткий снимок производительных настроек (для отчётов/замеров FPS)."""
    cur = parse_ini(read_lines())
    keys = [
        ("DISPLAY", "renderer_type"), ("DISPLAY", "texture_quality"), ("DISPLAY", "shadow_type"),
        ("DISPLAY", "global_illumination_detail"), ("DISPLAY", "light_quality"),
        ("DISPLAY", "screenspace_effects"), ("DISPLAY", "upscale"), ("DISPLAY", "vsync_mode"),
        ("DISPLAY", "use_dynamic_resolution"), ("DISPLAY", "framerate_limit_enabled"),
        ("DISPLAY", "framerate_limit"), ("DISPLAY", "bloom_strength"),
        ("GENERAL", "engine_multithreading_mode"), ("SOUND", "channel_count"),
        ("NETWORKING", "networking_type"),
    ]
    return {k[1]: cur.get(k, "?") for k in keys}


def parse_presentmon_csv(csv_path):
    """Разобрать CSV Intel PresentMon (--v1_metrics) -> (stats, error).

    stats: frames, duration, avg_fps, low1 (1% low), worst_ms, median_ms,
           gpu_ms (среднее msGPUActive), cpu_ms (среднее msInPresentAPI).
    """
    if not os.path.exists(csv_path):
        return None, "PresentMon не создал CSV (процесс не найден или нет прав)."
    try:
        with open(csv_path, "r", encoding="utf-8", errors="replace", newline="") as f:
            rows = list(csv.DictReader(f))
    except Exception as e:  # noqa: BLE001
        return None, f"Не удалось прочитать CSV: {e}"
    if not rows:
        return None, "CSV пуст — игра не выводила кадры во время замера (свёрнута/не запущена?)."
    ms_col = None
    for c in ("msBetweenDisplayChange", "msBetweenPresents", "msBetweenDisplayChange (ms)"):
        if c in rows[0]:
            ms_col = c
            break
    if not ms_col:
        return None, f"В CSV нет колонки времени кадра (колонки: {', '.join(list(rows[0].keys())[:8])}…)."
    frames, gpu, cpu = [], [], []
    for r in rows:
        try:
            ms = float(r[ms_col])
        except (TypeError, ValueError):
            continue
        if ms <= 0:
            continue
        frames.append(ms)
        for col, acc in (("msGPUActive", gpu), ("msInPresentAPI", cpu)):
            try:
                v = float(r.get(col, ""))
                if v > 0:
                    acc.append(v)
            except (TypeError, ValueError):
                pass
    if len(frames) < 10:
        return None, "Слишком мало кадров для статистики."
    n = len(frames)
    total_ms = sum(frames)
    avg_fps = 1000.0 * n / total_ms
    srt = sorted(frames, reverse=True)
    k = max(1, int(round(n * 0.01)))
    low1 = 1000.0 / (sum(srt[:k]) / k)
    worst = srt[0]
    med = sorted(frames)[n // 2]
    return {"frames": n, "duration": total_ms / 1000.0, "avg_fps": avg_fps, "low1": low1,
            "worst_ms": worst, "median_ms": med,
            "gpu_ms": (sum(gpu) / len(gpu)) if gpu else None,
            "cpu_ms": (sum(cpu) / len(cpu)) if cpu else None}, None


# ------------------------------------------------------------------ бэкапы, профили, игра
def _backup_stamp(name):
    """Метка времени из имени бэкапа poe2opt-backup-YYYYMMDD-HHMMSS.ini -> строка для сортировки."""
    m = re.search(r"poe2opt-backup-(\d{8})-(\d{6})", name)
    return (m.group(1) + m.group(2)) if m else ""


def list_backups():
    """Список бэкапов (новые первыми, без дублей из папки игры): [{path, name, mtime, size, stamp}]."""
    out, seen = [], set()
    for d in (BACKUP_DIR, BACKUP_DIR_GAME):
        if not d or not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.startswith("poe2opt-backup-") and fn.endswith(".ini") and fn.lower() not in seen:
                full = os.path.join(d, fn)
                try:
                    st = os.stat(full)
                except OSError:
                    continue
                seen.add(fn.lower())
                out.append({"path": full, "name": fn, "mtime": st.st_mtime, "size": st.st_size,
                            "stamp": _backup_stamp(fn)})
    out.sort(key=lambda b: (b["stamp"] or "00000000-000000", b["mtime"]), reverse=True)
    return out


def rollback_to(path):
    """Восстановить конфиг из указанного бэкапа (с проверкой SHA256)."""
    if not path or not os.path.exists(path):
        return {"ok": False, "backup": path, "reason": "файл бэкапа не найден"}
    before = file_hash(CONFIG_PATH) if os.path.exists(CONFIG_PATH) else None
    ref = file_hash(path)
    shutil.copy2(path, CONFIG_PATH)
    ok = file_hash(CONFIG_PATH) == ref
    entry = f"## {now()} — rollback\n\n- Восстановлен из: `{path}`\n- SHA256 до отката: `{before}`, эталон бэкапа: `{ref}`, совпало: {ok}\n\n"
    log_write(entry)
    return {"ok": ok, "backup": path, "before": before, "after": ref, "exists": True}


def profile_match(cur):
    """Насколько текущий конфиг соответствует профилям: {name: (match, total)}."""
    res = {}
    for name, vals in PRESET_VALUES.items():
        res[name] = (sum(1 for (sec, key), v in vals.items() if cur.get((sec, key)) == v), len(vals))
    return res


def detect_profile(cur=None):
    """-> (name|None, match, total). Профиль считается активным, если совпало >= 90% ключей."""
    cur = cur if cur is not None else parse_ini(read_lines())
    best, mt, tot = None, 0, 0
    for name, (m, t) in profile_match(cur).items():
        if m > mt:
            best, mt, tot = name, m, t
    if best and tot and mt / tot >= 0.9:
        return best, mt, tot
    return None, mt, tot


def game_pid():
    """PID запущенной игры (PathOfExileSteam.exe и др.) или None."""
    try:
        import psutil
        for p in psutil.process_iter(["name", "pid"]):
            if (p.info.get("name") or "").lower() in [g.lower() for g in GAME_PROCESSES]:
                return p.info["pid"]
    except Exception:  # noqa: BLE001
        pass
    return None


# ------------------------------------------------------------------ CLI-команды
def cmd_list(args):
    cur = parse_ini(read_lines())
    print(f"Конфиг: {CONFIG_PATH}\n")
    for name, changes in PRESETS.items():
        print(f"== {name} — {PRESET_TITLES.get(name, '')} ==")
        for sec, key, val in changes:
            old = cur.get((sec, key), "<нет ключа>")
            mark = "=" if old == val else "*"
            print(f"  {mark} [{sec}] {key}: {old} -> {val}")
        print()
    print("* — значение изменится при apply; = — уже установлено.")
    return 0


def cmd_apply(args):
    name = args.preset
    renderer = getattr(args, "renderer", None)
    if name == "auto":
        import hwdetect
        name, _why, _rid = hwdetect.recommend_profile()
        print(f"Авто: {name}")
        if renderer is None:
            renderer = "auto"
    if name not in PRESETS:
        print(f"Неизвестный пресет: {args.preset}. Доступны: {', '.join(sorted(PRESETS))}, auto")
        return 1
    if renderer == "auto":
        import hwdetect
        renderer, rwhy = hwdetect.recommend_renderer()
        print(f"Рендерер (авто): {renderer}" + (f" — {rwhy}" if rwhy else ""))
    elif renderer is not None and renderer not in RENDERER_CHOICES:
        print(f"Неизвестный рендерер: {renderer}. Доступны: auto, {', '.join(RENDERER_CHOICES)}")
        return 1
    clarity = getattr(args, "clarity", None)
    res = apply_values(profile_values(name, clarity, renderer), dry_run=args.dry_run,
                       source=f"cli:{name}" + (f"+{clarity}" if clarity else "") +
                              (f"+{renderer}" if renderer else ""))
    print(f"Пресет: {args.preset} (dry-run={bool(args.dry_run)})")
    for sec, key, old, new in res["applied"]:
        print(f"  [{sec}] {key}: {old} -> {new}")
    for sec, key in res["missing"]:
        print(f"  !! ключ не найден: [{sec}] {key} (пропущен)")
    if not res["applied"]:
        print("Нечего менять — все значения уже совпадают с пресетом.")
        return 0
    if res["dry_run"]:
        print("DRY-RUN: файл не изменялся, бэкап не создавался.")
        return 0
    print(f"Применено. Бэкап: {res['backup']}")
    print(f"Журнал: {LOG_PATH}")
    return 0


def cmd_rollback(args):
    res = rollback_last()
    if not res.get("backup"):
        print(f"Нет бэкапа для отката ({res.get('reason')}).")
        return 1
    print(f"Откат из {res['backup']}")
    print(f"SHA256 совпадает с бэкапом: {res['ok']}")
    return 0 if res["ok"] else 1


def cmd_status(args):
    cur = parse_ini(read_lines())
    print(f"Конфиг: {CONFIG_PATH}")
    print(f"SHA256: {file_hash(CONFIG_PATH)}")
    bpath = last_backup()
    print(f"Последний бэкап: {bpath or '<нет>'}")
    print("\nТекущие значения управляемых ключей:")
    for s in SETTINGS:
        k = (s["sec"], s["key"])
        print(f"  [{s['sec']}] {s['key']} = {cur.get(k, '<нет ключа>')}")
    return 0


def cmd_verify(args):
    lines_out, problems = verify_problems()
    print("\n".join(lines_out))
    return 0 if problems == 0 else 1


def cmd_log(args):
    if not os.path.exists(LOG_PATH):
        print("Журнал пуст (файла нет).")
        return 0
    with open(LOG_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()
    tail = lines[-60:] if len(lines) > 60 else lines
    print("\n".join(tail))
    return 0


def cmd_hw(args):
    """Отчёт о железе и рекомендациях (для проверки автоподбора на разных ПК)."""
    import hwdetect
    import sys as _sys
    if hasattr(_sys.stdout, "reconfigure"):
        try:
            _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    print(hwdetect.report_text())
    if getattr(args, "save", False):
        p = hwdetect.save_report()
        print("\nСохранено:", p)
    return 0


def menu():
    print("poe2opt — оптимизатор конфига PoE2 (только INI, ToS-safe)")
    print("  1) list\n  2) apply performance\n  3) apply balanced\n  4) apply quality\n  9) apply turbo (80 FPS)")
    print("  5) rollback\n  6) status\n  7) verify\n  8) log\n  0) выход")
    try:
        choice = input("> ").strip()
    except (EOFError, KeyboardInterrupt):
        return 0
    mapping = {
        "1": ["list"], "2": ["apply", "performance"], "3": ["apply", "balanced"],
        "4": ["apply", "quality"], "5": ["rollback"], "6": ["status"],
        "7": ["verify"], "8": ["log"], "9": ["apply", "turbo", "--clarity", "turbo"],
    }
    return run(mapping[choice]) if choice in mapping else 0


def run(argv):
    p = argparse.ArgumentParser(prog="poe2opt", description="Оптимизатор конфига PoE2 (только INI)")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("list")
    pa = sub.add_parser("apply")
    pa.add_argument("preset", nargs="?", choices=sorted(PRESETS) + ["auto"])
    pa.add_argument("--clarity", choices=sorted(CLARITY_PRESETS) if CLARITY_PRESETS else None)
    pa.add_argument("--renderer", choices=["auto"] + list(RENDERER_CHOICES),
                    help="рендерер: auto (по железу/замеру), DirectX12 или Vulkan")
    pa.add_argument("--dry-run", action="store_true")
    sub.add_parser("rollback")
    sub.add_parser("status")
    sub.add_parser("verify")
    sub.add_parser("log")
    ph = sub.add_parser("hw", help="отчёт о железе и рекомендациях")
    ph.add_argument("--save", action="store_true", help="сохранить отчёт в папку данных")
    args = p.parse_args(argv)
    if args.cmd is None:
        return menu()
    if args.cmd == "apply":
        if not args.preset:
            print("Укажите пресет: " + ", ".join(sorted(PRESETS)))
            return 1
        return cmd_apply(args)
    return {"list": cmd_list, "rollback": cmd_rollback, "status": cmd_status,
            "verify": cmd_verify, "log": cmd_log, "hw": cmd_hw}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
