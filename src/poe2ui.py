# -*- coding: utf-8 -*-
"""UI-тема, переводы (RU/EN) и виджеты в стиле тёмного фэнтези PoE2 для PoE 2 Optimizer."""
import ctypes
import os
import sys
import tkinter as tk
import tkinter.font as tkfont

import poe2opt as core

# ------------------------------------------------------------------ палитры
THEMES = {
    "gold": {
        "title": {"ru": "Тёмное золото", "en": "Dark Gold"},
        "BG": "#12100d", "BG2": "#0b0a08", "PANEL": "#1a1510", "PANEL2": "#241c14", "PANEL3": "#2e2418",
        "LINE": "#4a3b22", "LINE2": "#6b552f", "FG": "#e8dcc2", "MUTED": "#a3957c",
        "ACCENT": "#c8a24a", "ACCENT_HI": "#e6c56a", "ACCENT_DK": "#15120e",
        "GOOD": "#8fb86a", "WARN": "#d6953c", "BAD": "#c9584d", "BLUE": "#5aa7e6", "RED": "#d9634f",
        "SEL": "#3a2c14", "GRAPH_BG": "#0b0a08",
    },
    "blood": {
        "title": {"ru": "Кровавая луна", "en": "Blood Moon"},
        "BG": "#110c0c", "BG2": "#090606", "PANEL": "#1b1212", "PANEL2": "#261818", "PANEL3": "#32201e",
        "LINE": "#4f2a24", "LINE2": "#7a3d32", "FG": "#ecdccf", "MUTED": "#a88e84",
        "ACCENT": "#cc6a4f", "ACCENT_HI": "#e88b6c", "ACCENT_DK": "#160b09",
        "GOOD": "#8fb86a", "WARN": "#d6953c", "BAD": "#d04f45", "BLUE": "#5a92c9", "RED": "#d9634f",
        "SEL": "#3a1c16", "GRAPH_BG": "#0a0606",
    },
    "steel": {
        "title": {"ru": "Холодная сталь", "en": "Cold Steel"},
        "BG": "#0e1014", "BG2": "#08090c", "PANEL": "#151a21", "PANEL2": "#1d242e", "PANEL3": "#273140",
        "LINE": "#344255", "LINE2": "#4c5f78", "FG": "#dfe6ee", "MUTED": "#8f9bab",
        "ACCENT": "#a3bdd6", "ACCENT_HI": "#cfe2f5", "ACCENT_DK": "#0c1016",
        "GOOD": "#7fbf8a", "WARN": "#d6a13c", "BAD": "#cf5d55", "BLUE": "#5aa7e6", "RED": "#d9634f",
        "SEL": "#22303f", "GRAPH_BG": "#07090c",
    },
}
THEME_ORDER = ["gold", "blood", "steel"]

# ------------------------------------------------------------------ шрифты
_FONT_FAMILIES = {}


def load_fonts():
    """Подключить TTF из assets/fonts приватно (без установки в Windows) и выбрать семейства."""
    fdir = core.resource_path("assets", "fonts")
    if os.name == "nt" and os.path.isdir(fdir):
        try:
            FR_PRIVATE = 0x10
            for fn in sorted(os.listdir(fdir)):
                if fn.lower().endswith((".ttf", ".otf")):
                    ctypes.windll.gdi32.AddFontResourceExW(os.path.join(fdir, fn), FR_PRIVATE, 0)
        except Exception:  # noqa: BLE001
            pass
    try:
        fams = set(tkfont.families())
    except tk.TclError:
        fams = set()
    # точные имена семейств из файлов (заполняются при наличии fontTools-метаданных в SOURCES.txt)
    names_file = os.path.join(fdir, "FAMILIES.txt")
    wanted = []
    if os.path.exists(names_file):
        try:
            with open(names_file, encoding="utf-8") as f:
                wanted = [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
        except OSError:
            wanted = []
    head_c = wanted + ["Alegreya", "Cormorant Garamond", "Cormorant", "Cinzel", "Georgia", "Times New Roman"]
    body_c = wanted + ["PT Sans", "Alegreya Sans", "Segoe UI", "Arial"]
    head = next((f for f in head_c if f in fams), "Georgia")
    body = next((f for f in body_c if f in fams and f != head), "Segoe UI")
    mono = next((f for f in ("Consolas", "Cascadia Mono", "Courier New") if f in fams), "Courier New")
    _FONT_FAMILIES.update({"head": head, "body": body, "mono": mono})
    return _FONT_FAMILIES


def font(kind="body", size=10, bold=False, italic=False):
    fam = _FONT_FAMILIES.get(kind, "Segoe UI")
    style = ""
    if bold and italic:
        style = "bold italic"
    elif bold:
        style = "bold"
    elif italic:
        style = "italic"
    return (fam, size, style) if style else (fam, size)


# ------------------------------------------------------------------ переводы
STRINGS = {
    "ru": {
        "app_title": "PoE 2 Optimizer",
        "app_tag": "Path of Exile 2 · безопасная оптимизация",
        "nav_home": "Главная", "nav_profiles": "Профили", "nav_params": "Параметры",
        "nav_bench": "Замеры", "nav_backups": "Бэкапы", "nav_settings": "Настройки", "nav_donate": "Поддержать автора",
        "p_home": "Главная", "p_home_sub": "Статус, рекомендация и быстрые действия",
        "p_profiles": "Профили", "p_profiles_sub": "Выберите профиль и уровень чёткости",
        "p_params": "Параметры", "p_params_sub": "Что меняется: текущее значение → предлагаемое",
        "p_bench": "Замеры FPS", "p_bench_sub": "Замер через Intel PresentMon и история результатов",
        "p_backups": "Бэкапы и откат", "p_backups_sub": "Каждое изменение сохраняется в бэкап",
        "p_settings": "Настройки", "p_settings_sub": "Язык, тема, пути, звук, твики Windows",
        "p_donate": "Поддержать автора", "p_donate_sub": "Спасибо, что пользуетесь модом!",
        "game_running": "● Игра запущена (PID {pid})", "game_stopped": "○ Игра не запущена",
        "status_ready": "Готово", "status_detecting": "Определяю железо…", "status_applying": "Применяю…",
        "profile": "Профиль", "profile_custom": "пользовательский",
        "st_game": "Игра", "st_gpu": "Видеокарта", "st_cpu": "Процессор", "st_ram": "Память",
        "st_os": "Система", "st_mon": "Монитор", "st_cfg": "Конфиг игры", "st_profile": "Текущий профиль",
        "not_found": "не найдена", "not_found_hint": "не найдена — запустите игру один раз или укажите папку в Настройках",
        "not_detected": "определяется…", "cfg_ok": "читается · ключей: {n}", "cfg_missing": "не найден",
        "cfg_missing_hint": "не найден — запустите игру один раз, чтобы она создала файл настроек",
        "driver": "драйвер", "vram": "VRAM", "hz": "Гц", "change_path": "Указать папку…",
        "btn_optimize": "Оптимизировать", "btn_rollback": "Откатить", "btn_verify": "Проверить",
        "btn_open_overlay": "Оверлей поверх игры", "btn_tests": "Замерить FPS",
        "rec_title": "Рекомендация для вашего железа",
        "rec_auto": "Авто (по железу)", "rec_will_change": "Будет изменено параметров: {n}",
        "rec_nothing": "Всё уже соответствует выбранному профилю.",
        "rec_clarity": "Чёткость", "rec_profile": "Профиль",
        "game_warn": "Игра запущена — изменения вступят в силу после её перезапуска.",
        "apply_confirm_title": "Применить изменения?",
        "apply_confirm": "Профиль: {profile}\nЧёткость: {clarity}\nБудет изменено параметров: {n}\n\nПеред изменением будет создан бэкап конфига.\nПродолжить?",
        "game_running_q": "Path of Exile 2 сейчас запущена (PID {pids}).\n\nНастройки подхватываются только при запуске игры, а при выходе игра перезаписывает конфиг.\n\n«Да» — закрыть игру и продолжить.\n«Нет» — применить без закрытия (вступит в силу после перезапуска).\n«Отмена» — вернуться.",
        "closing_game": "Закрываю игру…", "game_closed": "Игра закрыта.",
        "game_not_closed": "Игра не закрылась за 30 секунд. Закройте её вручную и повторите.",
        "applied_ok": "Готово: применено параметров: {n} · бэкап: {backup}",
        "applied_none": "Нечего применять: всё уже совпадает с конфигом.",
        "apply_error": "Не удалось применить: {err}",
        "rollback_confirm": "Восстановить конфиг из последнего бэкапа?\n{name}\n\nТекущие значения будут заменены.",
        "rollback_ok": "Конфиг восстановлен из бэкапа (SHA256 совпадает: {ok}).",
        "rollback_none": "Бэкапов пока нет.",
        "verify_title": "Проверка конфига", "verify_ok": "Проверка пройдена: конфиг читается, все ключи на месте и допустимы.",
        "verify_bad": "Найдено проблем: {n}",
        "overlay_on": "Оверлей показан (Ctrl+Alt+O — скрыть, Ctrl+Alt+M — окно мода).",
        "overlay_off": "Оверлей скрыт (Ctrl+Alt+O — показать).",
        "overlay_auto_on": "Игра запущена — оверлей показан автоматически (Ctrl+Alt+O — скрыть).",
        "applied_launch_q": "Настройки применены. Запустить Path of Exile 2 сейчас?",
        "hk_fail": "Горячие клавиши заняты другой программой: {bad}. Оверлей можно открыть кнопкой.",
        # профили
        "profiles_auto_desc": "Подбирает профиль по видеокарте и разрешению экрана. Если железо не распознано — безопасный «Баланс».",
        "profiles_auto_what": "Для вашего ПК рекомендуется: {profile} — {reason}",
        "selected": "Выбран", "apply_profile": "Применить профиль",
        "clarity_title": "Чёткость картинки (FSR)",
        "sharp_label": "Сила резкости FSR (0…1)", "sharp_hint": "0.4 — рекомендовано: без «мыла» и без перешарпа. 0.6 — максимум чёткости; выше 0.7 — могут появиться ореолы.",
        "clarity_custom": "Своя",
        "table_title": "Таблица автоподбора: железо → профиль",
        "col_class": "Железо", "col_profile": "Профиль", "col_what": "Что меняется",
        "profiles_note": "Профили — это данные (data/profiles.json): новые GPU и пороги добавляются без изменения кода.",
        # параметры
        "params_filter": "Показать:", "filter_changed": "Только отличия", "filter_all": "Все",
        "col_param": "Параметр", "col_now": "Сейчас", "col_new": "Предлагается",
        "tag_fps": "FPS: {v}", "tag_img_good": "чёткость ↑", "tag_img_warn": "чёткость ↓", "tag_img": "картинка",
        "tag_lat": "задержка", "tag_none": "", "impact_high": "высокое", "impact_medium": "среднее", "impact_low": "низкое", "impact_none": "—",
        "on": "вкл", "off": "выкл",
        "params_apply": "Применить изменения", "params_reset": "Сбросить к профилю",
        "params_no_cfg": "Конфиг не найден — изменения недоступны.",
        "params_unchanged": "= совпадает", "params_changed": "● изменено",
        # замеры
        "bench_sec": "Длительность", "bench_run": "Замерить", "bench_tag": "Метка (например, «до» / «после»)",
        "bench_running": "Идёт замер… осталось ~{s} с (не переключайте игру)",
        "bench_need_game": "Запустите Path of Exile 2 и держите её в фокусе во время замера.",
        "bench_done": "Замер готов: {fps} FPS, 1% low {low}, GPU {gpu} мс",
        "bench_err": "Замер не удался: {err}",
        "bench_history": "Результаты (fps_results.md)", "bench_clear": "Обновить список",
        "bench_graph": "Средний FPS по замерам", "bench_no_pm": "Intel PresentMon не найден — установите: winget install Intel.PresentMon.Console",
        "bench_overlay": "Оверлей в игре (Ctrl+Alt+O)", "bench_launch": "Запустить игру",
        "col_when": "Когда", "col_series": "Серия", "col_fps": "FPS ср.", "col_low": "1% low", "col_gpu": "GPU мс", "col_cpu": "CPU мс", "col_vram": "VRAM",
        "f1_hint": "Для сверки нажмите в игре F1 — встроенная статистика PoE2 (FPS, FRAME ms, GPU ms, VRAM); цифры должны совпадать с оверлеем и замером.",
        # бэкапы
        "bk_col_when": "Дата и время", "bk_col_size": "Размер", "bk_col_name": "Файл", "bk_col_state": "Статус",
        "bk_last": "последний", "bk_restore": "Восстановить выбранный", "bk_open_dir": "Открыть папку", "bk_refresh": "Обновить",
        "bk_confirm": "Восстановить конфиг из выбранного бэкапа?\n{name}\n\nТекущие значения будут заменены.",
        "bk_restored": "Восстановлено из {name} (SHA256 совпадает: {ok}).",
        "bk_log": "Журнал изменений (последние записи)",
        # настройки
        "set_lang": "Язык интерфейса", "set_theme": "Тема оформления", "set_sound": "Звуки интерфейса (тихие)",
        "set_overlay_auto": "Автооверлей при запуске игры",
        "set_overlay_auto_hint": "сам показывается, когда игра запущена, и прячется при выходе",
        "set_simple": "Простой режим (для новичков)",
        "set_simple_hint": "скрывает «Параметры» и «Замеры» — для старта достаточно главной",
        "set_hk_ovl": "Клавиша оверлея",
        "set_hk_win": "Клавиша окна:",
        "set_warn_fps": "Порог низкого FPS",
        "set_warn_fps_hint": "FPS покрасится в красный + звук (если звук включён)",
        "warn_fps_set": "Порог низкого FPS: {fps}",
        "hk_set": "Горячая клавиша: {combo}",
        "set_game": "Папка с игрой", "set_game_hint": "Автопоиск: Steam, реестр, стандартные пути. Можно указать вручную.",
        "set_browse": "Обзор…", "set_auto": "Авто", "set_cfg": "Файл конфига игры",
        "set_logs": "Журналы и папка данных", "set_open_log": "Открыть журнал изменений", "set_open_dir": "Открыть папку данных",
        "set_update": "Обновления", "set_check_update": "Проверить обновления",
        "set_up_to_date": "Установлена версия {v} — это последняя известная версия. Новые версии публикуются на GitHub.",
        "set_tweaks": "Безопасные твики Windows", "set_tw_apply": "Применить твики", "set_tw_rollback": "Откатить твики", "set_tw_refresh": "Статус",
        "tw_scen": "Сценарий", "tw_sc_turbo": "Турбо (80 FPS)", "tw_sc_carbon": "Карбон (максимум)",
        "tw_sc_turbo_note": "Турбо (80 FPS): игровые твики (Game Mode вкл., Game DVR и запись в фоне выкл.) + меньше фоновой активности Windows (фоновые приложения, подсказки и визуальные эффекты окон — «наилучшая работа») + план «Высокая производительность» + очистка кэша шейдеров. Только реестр HKCU и powercfg — права администратора не нужны.",
        "tw_sc_carbon_note": "Карбон (максимум): всё из «Турбо» + профиль мультимедиа Windows (NetworkThrottlingIndex, SystemResponsiveness) + отключение необязательных служб Windows (Superfetch, индексация, телеметрия, Xbox, Peer-to-peer и др.) и план «Ultimate Performance», если он есть. Требует прав администратора; оригинальные типы запуска сохраняются в бэкап и возвращает откат.",
        "tw_desc": "Применяется напрямую, без PowerShell: значения реестра пишутся как ключи (winreg), план питания — через powercfg, службы — через ключ Start. Перед изменением — бэкап; откат возвращает всё исходное.",
        "tw_confirm": "Применить сценарий «Турбо (80 FPS)»?\n\n• Игровой режим (Game Mode) — включить\n• Game DVR и фоновая запись — выключить\n• Фоновые приложения и подсказки — выключить\n• План питания — «Высокая производительность»\n• Кэш шейдеров — очистить (пересоздаётся автоматически)\n\nПрава администратора не нужны. Перед изменением будет создан бэкап. Продолжить?",
        "tw_confirm_carbon": "Применить сценарий «Карбон (максимум)»?\n\nВсё из «Турбо» ПЛЮС:\n• Отключение необязательных служб Windows (Superfetch, индексация, телеметрия, Xbox, ICS и др.)\n• План питания — «Ultimate Performance» (если есть)\n\n⚠ Нужны права администратора. Службы отключаются — это сильнее, чем «Турбо»; печать и Xbox-функции перестанут работать до отката. Оригинальные значения сохраняются в бэкап. Продолжить?",
        "tw_admin": "Сценарий «Карбон» отключает службы Windows и может писать в HKLM — нужны права администратора.\n\nЗапустить программу от имени администратора? Изменения применятся после перезапуска.",
        "tw_admin_btn": "Запустить от админа",
        "tw_no_admin": "Нет прав администратора — изменения не применялись.",
        "tw_svc_status": "Службы: {ok} из {total} уже отключены",
        "tw_in_game": "Игра запущена: твики Windows применяются без остановки игры (службы только откладываются до следующей перезагрузки, ничего не останавливается).",
        "tw_rb_confirm": "Откатить твики Windows к состоянию до применения?",
        "tw_done": "Твики применены. Изменено: {n}.",
        "tw_rb_done": "Твики откачены. Восстановлено: {n}.",
        "tw_err": "Твики: {err}",
        "tw_status": "Игровой режим включён: {gm} · Game DVR выключен: {dvr} · Фоновая запись выключена: {cap} · План питания: {plan}",
        "tw_none": "модуль твиков недоступен",
        "yes": "да", "no": "нет",
        # донат
        "don_text": "PoE 2 Optimizer — бесплатный инструмент: меню настроек, профили, внутриигровой оверлей и замеры FPS.\nЕсли он помог вам поднять FPS и играть комфортнее — вы можете поддержать автора донатом.\nЛюбая сумма добровольна и приятна; донат не открывает дополнительных функций и не влияет на работу мода.",
        "don_card": "Страница для поддержки (donatex.gg):", "don_open": "Открыть страницу доната", "don_copy": "Скопировать ссылку",
        "don_copied": "Ссылка скопирована", "don_opened": "Открыто в браузере", "don_fail": "Не удалось открыть: {e}",
        "don_thanks": "Спасибо, что пользуетесь модом! Ссылка открывается в браузере по умолчанию; мод ничего не отправляет и не требует данных от вас.",
        # рендерер
        "rec_renderer": "Рендерер (API)", "rec_renderer_keep": "не менять",
        "rec_renderer_rec": "рекомендуется для вашей видеокарты", "rec_renderer_manual": "выбран вручную",
        "rec_renderer_advice": "рекомендуется {r}",
        "rend_title": "Рендерер (API): DirectX12 или Vulkan",
        "rend_auto": "Авто (по замеру)", "rend_keep": "Не менять",
        "rend_rec_line": "Рекомендуется: {r}",
        "rend_hint": "Рендерер применяется вместе с профилем. Если Vulkan нестабилен (вылеты, артефакты) — выберите DirectX12. «Авто» следует рекомендации для вашей видеокарты; «Не менять» оставляет текущий.",
        # подбор по замерам
        "at_title": "Подбор по замерам",
        "at_sub": "Мастер: применить профиль → замерить → сравнить → оставить лучший",
        "at_intro": "Если автоподбору не доверяете — измерьте 2–3 профиля в лагере (PresentMon, 15 с на профиль). Профиль применяется с бэкапом, между шагами игра перезапускается; в конце остаётся лучший по среднему FPS (при равенстве — по 1% low).",
        "at_plan": "План: {names}.",
        "at_start": "Начать подбор", "at_measure": "Замерить шаг ({s} с)", "at_remeasure": "Перемерить",
        "at_next": "Следующий профиль", "at_apply_best": "Оставить «{title}»", "at_reset": "Сбросить",
        "at_row_done": "{fps} FPS · 1% low {low} · GPU {gpu} мс",
        "at_row_current": "текущий шаг — замерьте", "at_row_pending": "ещё не замерялся",
        "at_done_state": "Готово: оставлен профиль «{title}» ({fps} FPS).",
        "at_all_measured": "Все профили замерены. Лучший: «{title}» — {fps} FPS.",
        "at_switch_hint": "Профиль замерен. Нажмите «Следующий профиль» (шаг {n} из {total}): игра закроется, применится новый профиль — затем запустите игру и замерьте.",
        "at_measure_hint": "Шаг {n} из {total}: запустите игру, войдите в лагерь и нажмите «Замерить шаг» ({s} с).",
        "at_start_confirm": "Подобрать профиль по замерам?\n\nБудут проверены: {names}.\nДля каждого профиля — замер {s} с в лагере; между шагами игра перезапускается.\n\nСейчас будет применён первый профиль (с бэкапом). Продолжить?",
        "at_started": "Применён профиль «{title}» (бэкап: {backup}).\n\nЗапустите Path of Exile 2, войдите в лагерь, нажмите F1 для сверки и вернитесь в программу — затем «Замерить шаг».",
        "at_step_done": "Замер «{title}»: {fps} FPS, 1% low {low}, GPU {gpu} мс.",
        "at_finish_confirm": "Оставить лучший профиль «{title}»?\n\nСредний FPS: {fps} · 1% low: {low}.\nПрофиль и выбранный рендерер будут применены к конфигу (с бэкапом).",
        "at_finish_done": "Готово: применён профиль «{title}» ({fps} FPS). Бэкап: {backup}.",
        "at_reset_confirm": "Сбросить подбор по замерам?\n\nЕсли подбор уже начинался — конфиг вернётся к бэкапу, сделанному до его начала.",
        # отчёт о железе
        "set_hw_report": "Сохранить отчёт о железе",
        "set_hw_report_hint": "текст + JSON: GPU, драйвер, экран, рекомендации — пришлите автору, если автоподбор ошибся",
        "hw_report_ok": "Отчёт о железе сохранён: {path}",
        "hw_report_saved": "Отчёт сохранён:\n{path}\n\nhw_report.txt и hw_report.json — пришлите их автору, если профиль подобран неверно: так таблица GPU станет точнее.",
        "hw_report_err": "Не удалось сохранить отчёт: {err}",
        "hw_copy": "Копировать отчёт",
        "hw_copy_ok": "Отчёт скопирован в буфер обмена — вставьте в багрепорт (Ctrl+V).",
        "lv_checking": "Проверяю запуск игры (до ~75 с)…",
        "lv_ok": "Игра запустилась, конфиг применён и проверен.",
        "lv_crashed_rb": "Игра завершилась сразу после запуска — похоже, новые настройки ей не подошли. Конфиг автоматически откачен к резервной копии. Запустите игру вручную; если проблема повторится — нажмите «Откатить».",
        "lv_no_process_rb": "Игра не запустилась за отведённое время. Конфиг автоматически откачен к резервной копии. Проверьте путь к игре (Настройки → путь) и запустите её вручную.",
        "lv_inconclusive": "Процесс игры найден, но окно не появилось — возможно, идёт обновление или запустился лаунчер. Авто-откат не выполнялся (чтобы не откатить рабочий запуск). Если игра не открылась — откатите настройки вручную.",
        "lv_title": "Проверка запуска",
        "footer_keys": "Ctrl+Alt+O — оверлей\nCtrl+Alt+M — окно мода",
        "howto_title": "Как пользоваться",
        "howto_1": "1. Закройте игру и нажмите «Оптимизировать». Настройки применятся сами, а старые сохранятся в «Бэкапах» — их можно вернуть кнопкой «Откатить».",
        "howto_2": "2. На вопрос «Запустить Path of Exile 2?» ответьте «Да» — игра откроется уже с новыми настройками.",
        "howto_3": "3. Пока игра запущена, поверх неё сам появится оверлей с FPS. Спрятать или показать его — Ctrl+Alt+O.",
        "howto_note": "Больше ничего делать не нужно: остальные вкладки — для тонкой настройки.",
        "err_title": "Ошибка интерфейса",
        "err_body": "Что-то пошло не так в окне программы.\n\nНастройки игры при этом не тронуты. Текст ошибки сохранён в файл:\n{path}\n\nЕсли ошибка повторяется — пришлите этот файл автору.",
        "applied_undo_hint": "Если что-то не понравится — кнопка «Откатить» на главной вернёт настройки как были.",
        "set_update_go": "Открыть страницу релизов в браузере?",
        "set_update_open": "Открыть страницу релизов",
        "bk_log_empty": "Записей пока нет — история появится здесь после первого применения или отката.",
        "set_open_folder": "Открыть папку",
        "selftest": "Автотест",
    },
    "en": {
        "app_title": "PoE 2 Optimizer",
        "app_tag": "Path of Exile 2 · safe optimization",
        "nav_home": "Home", "nav_profiles": "Profiles", "nav_params": "Parameters",
        "nav_bench": "Benchmarks", "nav_backups": "Backups", "nav_settings": "Settings", "nav_donate": "Support author",
        "p_home": "Home", "p_home_sub": "Status, recommendation and quick actions",
        "p_profiles": "Profiles", "p_profiles_sub": "Pick a profile and a clarity level",
        "p_params": "Parameters", "p_params_sub": "What changes: current value → proposed value",
        "p_bench": "FPS benchmarks", "p_bench_sub": "Intel PresentMon measurement and result history",
        "p_backups": "Backups and rollback", "p_backups_sub": "Every change is saved to a backup",
        "p_settings": "Settings", "p_settings_sub": "Language, theme, paths, sound, Windows tweaks",
        "p_donate": "Support author", "p_donate_sub": "Thanks for using the mod!",
        "game_running": "● Game running (PID {pid})", "game_stopped": "○ Game not running",
        "status_ready": "Ready", "status_detecting": "Detecting hardware…", "status_applying": "Applying…",
        "profile": "Profile", "profile_custom": "custom",
        "st_game": "Game", "st_gpu": "GPU", "st_cpu": "CPU", "st_ram": "Memory",
        "st_os": "OS", "st_mon": "Monitor", "st_cfg": "Game config", "st_profile": "Current profile",
        "not_found": "not found", "not_found_hint": "not found - launch the game once or pick the folder in Settings",
        "not_detected": "detecting…", "cfg_ok": "readable · keys: {n}", "cfg_missing": "not found",
        "cfg_missing_hint": "not found - launch the game once so it creates the settings file",
        "driver": "driver", "vram": "VRAM", "hz": "Hz", "change_path": "Choose folder…",
        "btn_optimize": "Optimize", "btn_rollback": "Rollback", "btn_verify": "Verify",
        "btn_open_overlay": "In-game overlay", "btn_tests": "Measure FPS",
        "rec_title": "Recommendation for your hardware",
        "rec_auto": "Auto (by hardware)", "rec_will_change": "Parameters to change: {n}",
        "rec_nothing": "Everything already matches the selected profile.",
        "rec_clarity": "Clarity", "rec_profile": "Profile",
        "game_warn": "The game is running - changes take effect after a restart.",
        "apply_confirm_title": "Apply changes?",
        "apply_confirm": "Profile: {profile}\nClarity: {clarity}\nParameters to change: {n}\n\nA config backup will be created first.\nContinue?",
        "game_running_q": "Path of Exile 2 is running (PID {pids}).\n\nSettings are picked up only at game start, and the game rewrites the config on exit.\n\nYes - close the game and continue.\nNo - apply without closing (takes effect after restart).\nCancel - go back.",
        "closing_game": "Closing the game…", "game_closed": "Game closed.",
        "game_not_closed": "The game did not close within 30 seconds. Close it manually and retry.",
        "applied_ok": "Done: {n} parameter(s) applied · backup: {backup}",
        "applied_none": "Nothing to apply: the config already matches.",
        "apply_error": "Failed to apply: {err}",
        "rollback_confirm": "Restore the config from the last backup?\n{name}\n\nCurrent values will be replaced.",
        "rollback_ok": "Config restored from backup (SHA256 match: {ok}).",
        "rollback_none": "No backups yet.",
        "verify_title": "Config check", "verify_ok": "Check passed: config is readable, all keys exist and values are valid.",
        "verify_bad": "Problems found: {n}",
        "overlay_on": "Overlay shown (Ctrl+Alt+O - hide, Ctrl+Alt+M - mod window).",
        "overlay_off": "Overlay hidden (Ctrl+Alt+O - show).",
        "overlay_auto_on": "Game is running - overlay shown automatically (Ctrl+Alt+O - hide).",
        "applied_launch_q": "Settings applied. Launch Path of Exile 2 now?",
        "hk_fail": "Hotkeys are taken by another app: {bad}. Use the overlay button instead.",
        "profiles_auto_desc": "Picks a profile by GPU model and screen resolution. If hardware is unknown - safe Balanced.",
        "profiles_auto_what": "Recommended for your PC: {profile} - {reason}",
        "selected": "Selected", "apply_profile": "Apply profile",
        "clarity_title": "Picture clarity (FSR)",
        "sharp_label": "FSR sharpness (0…1)", "sharp_hint": "0.4 - recommended: no blur, no halo. 0.6 - maximum crispness; above 0.7 may cause halos.",
        "clarity_custom": "Custom",
        "table_title": "Auto-selection table: hardware → profile",
        "col_class": "Hardware", "col_profile": "Profile", "col_what": "What changes",
        "profiles_note": "Profiles are data (data/profiles.json): new GPUs and thresholds are added without code changes.",
        "params_filter": "Show:", "filter_changed": "Changes only", "filter_all": "All",
        "col_param": "Parameter", "col_now": "Now", "col_new": "Proposed",
        "tag_fps": "FPS: {v}", "tag_img_good": "clarity ↑", "tag_img_warn": "clarity ↓", "tag_img": "image",
        "tag_lat": "latency", "tag_none": "", "impact_high": "high", "impact_medium": "medium", "impact_low": "low", "impact_none": "—",
        "on": "on", "off": "off",
        "params_apply": "Apply changes", "params_reset": "Reset to profile",
        "params_no_cfg": "Config not found - changes unavailable.",
        "params_unchanged": "= same", "params_changed": "● changed",
        "bench_sec": "Duration", "bench_run": "Measure", "bench_tag": "Tag (e.g. “before” / “after”)",
        "bench_running": "Measuring… ~{s} s left (keep the game focused)",
        "bench_need_game": "Launch Path of Exile 2 and keep it focused during the measurement.",
        "bench_done": "Done: {fps} FPS, 1% low {low}, GPU {gpu} ms",
        "bench_err": "Measurement failed: {err}",
        "bench_history": "Results (fps_results.md)", "bench_clear": "Refresh list",
        "bench_graph": "Average FPS per run", "bench_no_pm": "Intel PresentMon not found - install: winget install Intel.PresentMon.Console",
        "bench_overlay": "In-game overlay (Ctrl+Alt+O)", "bench_launch": "Launch game",
        "col_when": "When", "col_series": "Series", "col_fps": "Avg FPS", "col_low": "1% low", "col_gpu": "GPU ms", "col_cpu": "CPU ms", "col_vram": "VRAM",
        "f1_hint": "Press F1 in game to compare with the built-in PoE2 stats (FPS, FRAME ms, GPU ms, VRAM); numbers should match the overlay and the benchmark.",
        "bk_col_when": "Date and time", "bk_col_size": "Size", "bk_col_name": "File", "bk_col_state": "Status",
        "bk_last": "latest", "bk_restore": "Restore selected", "bk_open_dir": "Open folder", "bk_refresh": "Refresh",
        "bk_confirm": "Restore the config from the selected backup?\n{name}\n\nCurrent values will be replaced.",
        "bk_restored": "Restored from {name} (SHA256 match: {ok}).",
        "bk_log": "Change log (latest entries)",
        "set_lang": "Interface language", "set_theme": "Theme", "set_sound": "Interface sounds (quiet)",
        "set_overlay_auto": "Auto-overlay when the game starts",
        "set_overlay_auto_hint": "shows itself while the game is running and hides on exit",
        "set_simple": "Simple mode (for beginners)",
        "set_simple_hint": "hides Parameters and Benchmarks — Home is enough to start",
        "set_hk_ovl": "Overlay hotkey",
        "set_hk_win": "Window hotkey:",
        "set_warn_fps": "Low-FPS warning",
        "set_warn_fps_hint": "FPS turns red + beeps (when sound is on)",
        "warn_fps_set": "Low-FPS threshold: {fps}",
        "hk_set": "Hotkey: {combo}",
        "set_game": "Game folder", "set_game_hint": "Auto-search: Steam, registry, standard paths. You can set it manually.",
        "set_browse": "Browse…", "set_auto": "Auto", "set_cfg": "Game config file",
        "set_logs": "Logs and data folder", "set_open_log": "Open change log", "set_open_dir": "Open data folder",
        "set_update": "Updates", "set_check_update": "Check for updates",
        "set_up_to_date": "Version {v} installed — this is the latest known version. New releases are published on GitHub.",
        "set_tweaks": "Safe Windows tweaks", "set_tw_apply": "Apply tweaks", "set_tw_rollback": "Rollback tweaks", "set_tw_refresh": "Status",
        "tw_scen": "Scenario", "tw_sc_turbo": "Turbo (80 FPS)", "tw_sc_carbon": "Carbon (maximum)",
        "tw_sc_turbo_note": "Turbo (80 FPS): gaming tweaks (Game Mode on, Game DVR / background recording off) + less Windows background activity (background apps and suggestions off) + High Performance power plan + shader cache clean. Registry (HKCU) and powercfg only - no administrator rights required.",
        "tw_sc_carbon_note": "Carbon (maximum): everything in Turbo + disabling non-essential Windows services (Superfetch, indexing, telemetry, Xbox, peer-to-peer etc.) and the Ultimate Performance power plan when available. Requires administrator rights; original start types are stored in the backup and restored by rollback.",
        "tw_desc": "Applied directly, no PowerShell: registry values are written as keys (winreg), the power plan via powercfg, services via the Start key. A backup is made first; rollback restores everything.",
        "tw_confirm": "Apply the \"Turbo (80 FPS)\" scenario?\n\n• Game Mode - on\n• Game DVR and background recording - off\n• Background apps and suggestions - off\n• Power plan - High Performance\n• Shader cache - clean (recreated automatically)\n\nNo administrator rights required. A backup will be created first. Continue?",
        "tw_confirm_carbon": "Apply the \"Carbon (maximum)\" scenario?\n\nEverything in Turbo PLUS:\n• Disabling non-essential Windows services (Superfetch, indexing, telemetry, Xbox, ICS etc.)\n• Power plan - Ultimate Performance (if available)\n\n⚠ Administrator rights required. Services will be disabled - this is stronger than Turbo; printing and Xbox features stop working until rollback. Original values are stored in the backup. Continue?",
        "tw_admin": "The \"Carbon\" scenario disables Windows services and may write to HKLM - administrator rights are required.\n\nRestart the program as administrator? Changes will be applied after the restart.",
        "tw_admin_btn": "Run as admin",
        "tw_no_admin": "No administrator rights - nothing was changed.",
        "tw_svc_status": "Services: {ok} of {total} already disabled",
        "tw_in_game": "The game is running: Windows tweaks are applied without stopping the game (services only take effect after the next reboot, nothing is stopped).",
        "tw_rb_confirm": "Rollback Windows tweaks to the state before applying?",
        "tw_done": "Tweaks applied. Changed: {n}.",
        "tw_rb_done": "Tweaks rolled back. Restored: {n}.",
        "tw_err": "Tweaks: {err}",
        "tw_status": "Game Mode enabled: {gm} · Game DVR off: {dvr} · Background capture off: {cap} · Power plan: {plan}",
        "tw_none": "tweaks module unavailable",
        "yes": "yes", "no": "no",
        "don_text": "PoE 2 Optimizer is a free tool: settings menu, profiles, in-game overlay and FPS benchmarks.\nIf it helped you get more FPS and a smoother game, you can support the author with a donation.\nAny amount is voluntary and appreciated; donations do not unlock features or affect how the mod works.",
        "don_card": "Support page (donatex.gg):", "don_open": "Open donation page", "don_copy": "Copy link",
        "don_copied": "Link copied", "don_opened": "Opened in browser", "don_fail": "Could not open: {e}",
        "don_thanks": "Thank you for using the mod! The link opens in your default browser; the mod sends nothing and asks for no data.",
        "rec_renderer": "Renderer (API)", "rec_renderer_keep": "keep",
        "rec_renderer_rec": "recommended for your GPU", "rec_renderer_manual": "chosen manually",
        "rec_renderer_advice": "{r} is recommended",
        "rend_title": "Renderer (API): DirectX12 or Vulkan",
        "rend_auto": "Auto (by benchmark)", "rend_keep": "Keep",
        "rend_rec_line": "Recommended: {r}",
        "rend_hint": "The renderer is applied together with the profile. If Vulkan is unstable (crashes, artifacts), pick DirectX12. “Auto” follows the recommendation for your GPU; “Keep” leaves the current one.",
        "at_title": "Pick by benchmark",
        "at_sub": "Wizard: apply profile → measure → compare → keep the best",
        "at_intro": "Do not trust auto-selection? Measure 2–3 profiles in the camp (PresentMon, 15 s each). Each profile is applied with a backup, the game is restarted between steps; the best average FPS wins (ties broken by 1% low).",
        "at_plan": "Plan: {names}.",
        "at_start": "Start", "at_measure": "Measure step ({s} s)", "at_remeasure": "Re-measure",
        "at_next": "Next profile", "at_apply_best": "Keep “{title}”", "at_reset": "Reset",
        "at_row_done": "{fps} FPS · 1% low {low} · GPU {gpu} ms",
        "at_row_current": "current step - measure it", "at_row_pending": "not measured yet",
        "at_done_state": "Done: kept “{title}” ({fps} FPS).",
        "at_all_measured": "All profiles measured. Best: “{title}” - {fps} FPS.",
        "at_switch_hint": "Measured. Click “Next profile” (step {n} of {total}): the game closes, the next profile is applied - then launch the game and measure.",
        "at_measure_hint": "Step {n} of {total}: launch the game, enter the camp and click “Measure step” ({s} s).",
        "at_start_confirm": "Pick a profile by benchmarks?\n\nWill be tested: {names}.\nEach profile is measured for {s} s in the camp; the game restarts between steps.\n\nThe first profile will be applied now (with a backup). Continue?",
        "at_started": "Applied “{title}” (backup: {backup}).\n\nLaunch Path of Exile 2, enter the camp, press F1 to compare and return to the app - then “Measure step”.",
        "at_step_done": "“{title}”: {fps} FPS, 1% low {low}, GPU {gpu} ms.",
        "at_finish_confirm": "Keep the best profile “{title}”?\n\nAverage FPS: {fps} · 1% low: {low}.\nThe profile and the chosen renderer will be applied to the config (with a backup).",
        "at_finish_done": "Done: applied “{title}” ({fps} FPS). Backup: {backup}.",
        "at_reset_confirm": "Reset the benchmark picker?\n\nIf it has already started, the config will be restored from the backup made before it began.",
        "set_hw_report": "Save hardware report",
        "set_hw_report_hint": "text + JSON: GPU, driver, display, recommendations - send it to the author if auto-selection is wrong",
        "hw_report_ok": "Hardware report saved: {path}",
        "hw_report_saved": "Report saved:\n{path}\n\nhw_report.txt and hw_report.json - send them to the author if the profile was picked wrongly: it makes the GPU table more accurate.",
        "hw_report_err": "Could not save the report: {err}",
        "hw_copy": "Copy report",
        "hw_copy_ok": "Report copied to clipboard - paste it into the bug report (Ctrl+V).",
        "lv_checking": "Verifying game launch (up to ~75 s)…",
        "lv_ok": "Game started; config applied and verified.",
        "lv_crashed_rb": "The game exited right after launch - the new settings may be incompatible. The config was automatically restored from backup. Launch the game manually; if it happens again, use Roll back.",
        "lv_no_process_rb": "The game did not start within the timeout. The config was automatically restored from backup. Check the game path (Settings → path) and launch it manually.",
        "lv_inconclusive": "A game process exists but no window appeared - an update or the launcher may be running. Auto-rollback was skipped (to avoid reverting a working launch). If the game did not open, roll back manually.",
        "lv_title": "Launch check",
        "footer_keys": "Ctrl+Alt+O - overlay\nCtrl+Alt+M - mod window",
        "howto_title": "How to use",
        "howto_1": "1. Close the game and click Optimize. Settings are applied automatically, and the old ones are kept in Backups — the Roll back button restores them.",
        "howto_2": "2. When asked \"Launch Path of Exile 2?\", click Yes — the game starts with the new settings.",
        "howto_3": "3. While the game runs, the FPS overlay appears over it by itself. Hide or show it with Ctrl+Alt+O.",
        "howto_note": "That's all you need to do; the other tabs are for fine-tuning.",
        "err_title": "Interface error",
        "err_body": "Something went wrong in the program window.\n\nYour game settings were not touched. The error text was saved to:\n{path}\n\nIf it happens again, send this file to the author.",
        "applied_undo_hint": "If you don't like the result, the Roll back button on Home restores the previous settings.",
        "set_update_go": "Open the releases page in your browser?",
        "set_update_open": "Open releases page",
        "bk_log_empty": "No records yet — history will appear here after the first apply or rollback.",
        "set_open_folder": "Open folder",
        "selftest": "Self-test",
    },
}


def tr(lang, key, **kw):
    s = STRINGS.get(lang, STRINGS["ru"]).get(key)
    if s is None:
        s = STRINGS["ru"].get(key, key)
    if kw:
        try:
            return s.format(**kw)
        except Exception:  # noqa: BLE001
            return s
    return s


# ------------------------------------------------------------------ виджеты
class OrnateButton(tk.Canvas):
    """Кнопка в стиле PoE2: скошенные углы, золотая рамка, подсветка при наведении."""

    def __init__(self, parent, text, command, kind="secondary", width=200, height=44, font_spec=None,
                 bg=None, tip=None, icon=None):
        self.T = parent.winfo_toplevel().T if hasattr(parent.winfo_toplevel(), "T") else THEMES["gold"]
        super().__init__(parent, width=width, height=height, bg=bg or parent.cget("bg"),
                         highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.text, self.command, self.kind = text, command, kind
        self._font = font_spec or font("body", 10, bold=True)
        self._enabled = True
        self._hover = False
        self._icon = icon
        if tip:
            Tooltip(self, lambda: tip)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Return>", self._click)
        self.bind("<space>", self._click)
        self._draw()

    def _set_hover(self, v):
        self._hover = v
        self._draw()

    def _click(self, _e=None):
        if self._enabled and self.command:
            self.command()

    def set_enabled(self, v):
        self._enabled = bool(v)
        self.configure(cursor="hand2" if v else "arrow")
        self._draw()

    def set_text(self, text):
        self.text = text
        self._draw()

    def _draw(self):
        c = self.delete
        c("all")
        T = self.T
        w = int(self.cget("width"))
        h = int(self.cget("height"))
        ch = max(4, min(10, h // 5))
        pts = [ch, 0, w - ch, 0, w, ch, w, h - ch, w - ch, h, ch, h, 0, h - ch, 0, ch]
        if not self._enabled:
            fill, outline, fg = T["PANEL"], T["LINE"], T["MUTED"]
        elif self.kind == "primary":
            fill = T["ACCENT_HI"] if self._hover else T["ACCENT"]
            outline = T["ACCENT_HI"]
            fg = T["ACCENT_DK"]
        elif self.kind == "danger":
            fill = T["BAD"] if self._hover else T["PANEL2"]
            outline = T["BAD"]
            fg = T["ACCENT_DK"] if self._hover else T["FG"]
        elif self.kind == "ghost":
            fill = T["PANEL2"] if self._hover else T["PANEL"]
            outline = T["LINE2"] if self._hover else T["LINE"]
            fg = T["FG"]
        else:
            fill = T["PANEL3"] if self._hover else T["PANEL2"]
            outline = T["ACCENT"] if self._hover else T["LINE2"]
            fg = T["FG"]
        self.create_polygon(pts, fill=fill, outline=outline, width=1.4 if (self._hover and self._enabled) else 1.0)
        # тонкая внутренняя линия-орнамент
        if self.kind == "primary" and self._enabled:
            self.create_line(ch + 2, 3, w - ch - 2, 3, fill=T["ACCENT_HI"], width=1)
            self.create_line(ch + 2, h - 3, w - ch - 2, h - 3, fill=T["LINE2"], width=1)
        self.create_text(w // 2, h // 2, text=self.text, fill=fg, font=self._font)


class Tooltip:
    """Всплывающая подсказка при наведении."""

    def __init__(self, widget, text_getter, delay=450):
        self.widget, self.text_getter, self.delay = widget, text_getter, delay
        self.tip = None
        self._job = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._cancel()
        try:
            self._job = self.widget.after(self.delay, self._show)
        except tk.TclError:
            pass

    def _cancel(self):
        if self._job:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _show(self):
        text = self.text_getter() if callable(self.text_getter) else self.text_getter
        if not text:
            return
        T = getattr(self.widget.winfo_toplevel(), "T", THEMES["gold"])
        self._hide()
        try:
            x = self.widget.winfo_rootx() + 14
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self.tip = tk.Toplevel(self.widget)
            self.tip.overrideredirect(True)
            self.tip.configure(bg=T["LINE2"])
            lbl = tk.Label(self.tip, text=text, bg=T["PANEL3"], fg=T["FG"], font=font("body", 9),
                           justify="left", wraplength=420, padx=8, pady=5)
            lbl.pack(padx=1, pady=1)
            self.tip.update_idletasks()
            sw = self.tip.winfo_screenwidth()
            if x + self.tip.winfo_reqwidth() > sw - 8:
                x = sw - self.tip.winfo_reqwidth() - 8
            self.tip.geometry(f"+{x}+{y}")
            self.tip.attributes("-topmost", True)
        except tk.TclError:
            self.tip = None

    def _hide(self, _e=None):
        self._cancel()
        if self.tip is not None:
            try:
                self.tip.destroy()
            except tk.TclError:
                pass
            self.tip = None


class NavButton(tk.Frame):
    """Пункт бокового меню с золотой полоской у выбранного."""

    def __init__(self, parent, text, command, T, icon=""):
        super().__init__(parent, bg=T["PANEL"], cursor="hand2")
        self.T, self.command, self.text, self.icon = T, command, text, icon
        self.bar = tk.Frame(self, bg=T["PANEL"], width=3)
        self.bar.pack(side="left", fill="y")
        self.lbl = tk.Label(self, text=f" {icon}  {text}" if icon else f"  {text}", bg=T["PANEL"], fg=T["MUTED"],
                            font=font("body", 11), anchor="w", padx=10, pady=9)
        self.lbl.pack(side="left", fill="x", expand=True)
        self._active = False
        for w in (self, self.lbl, self.bar):
            w.bind("<Button-1>", lambda e: self.command())
            w.bind("<Enter>", lambda e: self._hover(True))
            w.bind("<Leave>", lambda e: self._hover(False))

    def _hover(self, on):
        if self._active:
            return
        bg = self.T["PANEL2"] if on else self.T["PANEL"]
        self.configure(bg=bg)
        self.lbl.configure(bg=bg, fg=self.T["FG"] if on else self.T["MUTED"])

    def set_active(self, on):
        self._active = on
        bg = self.T["PANEL2"] if on else self.T["PANEL"]
        self.configure(bg=bg)
        self.lbl.configure(bg=bg, fg=self.T["ACCENT"] if on else self.T["MUTED"],
                           font=font("body", 11, bold=on))
        self.bar.configure(bg=self.T["ACCENT"] if on else self.T["PANEL"])


class ScrollFrame(tk.Frame):
    """Прокручиваемый контейнер (колесо мыши работает по наведению)."""

    def __init__(self, parent, T):
        super().__init__(parent, bg=T["BG"])
        self.T = T
        self.canvas = tk.Canvas(self, bg=T["BG"], highlightthickness=0, bd=0)
        self.vs = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview, width=10)
        self.inner = tk.Frame(self.canvas, bg=T["BG"])
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vs.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vs.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self._bind_wheel(True))
        self.canvas.bind("<Leave>", lambda e: self._bind_wheel(False))

    def _bind_wheel(self, on):
        if on:
            self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        else:
            self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, event):
        try:
            if self.inner.winfo_height() > self.canvas.winfo_height():
                self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except tk.TclError:
            pass

    def scroll_top(self):
        self.canvas.yview_moveto(0)


def autowrap(widget, pad=0):
    """Держать wraplength метки равным её реальной ширине, чтобы текст не обрезался."""
    def _on_cfg(ev):
        try:
            w = max(40, ev.width - pad)
            if int(widget.cget("wraplength") or 0) != w:
                widget.configure(wraplength=w)
        except tk.TclError:
            pass
    widget.bind("<Configure>", _on_cfg, add="+")
    return widget


def card(parent, T, bg_key="PANEL", pad=0):
    """Карточка: тонкая рамка + внутренний фрейм. -> (outer, inner)."""
    outer = tk.Frame(parent, bg=T["LINE"], padx=1, pady=1)
    inner = tk.Frame(outer, bg=T[bg_key])
    inner.pack(fill="both", expand=True)
    return outer, inner


def section(parent, text, T, sub=None):
    """Заголовок секции с золотым ромбом."""
    row = tk.Frame(parent, bg=parent.cget("bg"))
    cv = tk.Canvas(row, width=14, height=14, bg=parent.cget("bg"), highlightthickness=0, bd=0)
    cv.create_polygon(7, 1, 13, 7, 7, 13, 1, 7, fill=T["ACCENT"], outline=T["ACCENT_HI"])
    cv.pack(side="left", padx=(0, 6))
    tk.Label(row, text=text, bg=parent.cget("bg"), fg=T["ACCENT"], font=font("head", 13, bold=True)).pack(side="left")
    if sub:
        tk.Label(row, text="  " + sub, bg=parent.cget("bg"), fg=T["MUTED"], font=font("body", 9)).pack(side="left")
    return row
