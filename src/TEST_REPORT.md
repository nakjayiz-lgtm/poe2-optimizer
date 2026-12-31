# TEST_REPORT — PoE 2 Optimizer (`tools/poe2_optimizer/`)

Дата: 2026-12-30. Окружение: Windows 11 (сессия без прав администратора), Python 3.12.10, PowerShell 5.1,
GPU AMD Radeon RX 580 2048SP, монитор 2560×1440, PoE2 1.0.1 (Steam, `PathOfExileSteam.exe`).
Конфиг: `%USERPROFILE%\Documents\My Games\Path of Exile 2\poe2_production_Config.ini` (521 строка, 507 ключей, UTF-8 с BOM).

## 1. Что изменилось в версии 2 (после первого прототипа)

| Изменение | Зачем |
|---|---|
| Добавлено GUI-меню `poe2opt_gui.py` (tkinter, тёмная тема, 5 вкладок) | «Отдельная менюшка» с настройкой каждого параметра под себя |
| Ядро `poe2opt.py` переписано: схема из **28 настроек** с подписями/подсказками/влиянием на FPS, пресеты как dict, `apply_values()`, `rollback_last()`, `verify_problems()`, `validate_value()` | Единая логика для GUI и CLI, валидация значений |
| `apply` теперь пропускает ключи, значение которых уже совпадает; в лог пишутся только реальные изменения | Меньше шума в журнале |
| Пресеты больше не трогают `renderer_type`, `networking_type`, `fullscreen/borderless`, `mute_in_background`, `reduce_user_interface_animations` | Это личные настройки, а не «производительность» |
| **`screenspace_effects` исключён из управляемых** | Проверено: игра возвращает значение `1` при выходе, `0` не сохраняется |
| Ключи `upscale_quality`, `upscale_resolution` убраны из пресетов | Непонятная семантика, нулевой вклад при Bilinear — не трогаем |
| Вкладка «Тест FPS» + `bench.py` (Intel PresentMon 2.6.1) | Реальные замеры FPS до/после |
| `selftest.py` (детерминированный, на временной копии конфига) | Проверка CLI+GUI без изменения реального конфига |
| `poe2opt_gui.bat` + ярлык «PoE 2 Optimizer» на рабочем столе | Удобный запуск двойным кликом |
| Исправлен баг вёрстки: описание на вкладке «Тест FPS» не было упаковано (`.pack()`), из-за чего не отображалось | Найдено при визуальной проверке скриншотами |
| PresentMon: добавлены `--terminate_after_timed --stop_existing_session` | Без первого флага PresentMon не завершался после `--timed` (таймаут 140 с) |

## 2. Автотест `python selftest.py` (реальный конфиг НЕ трогается)

```
=== GUI --selftest ===
rows=28 expected=28
verify_before=OK
preset_performance_changes=14
applied=14 backup=poe2opt-backup-20261230-171849.ini
fields_match_file_after_apply=OK
rollback_sha256_match=OK
presentmon_parse_avg=71.4 low1=20.0
SELFTEST OK
GUI selftest: OK
=== CLI ===
  [OK] list / apply --dry-run / apply / повтор apply («Нечего менять») / verify / status / rollback
  dry-run не изменил файл: True
  apply изменил файл:      True
  rollback байт-в-байт:    True
SELFTEST OK
```
Тест детерминирован: копия реального конфига приводится к «дооптимизационному» состоянию (15 ключей), поэтому не зависит от того, какой пресет применён сейчас. В GUI-тесте дополнительно проверяются: отлов `abc` в числовом поле, отлов пустого поля, совпадение всех полей с файлом после apply, синтетический CSV PresentMon, откат с совпадением SHA256.

## 3. Проверка GUI (скриншоты)

Окно `1080×800`, скриншоты сняты через PowerShell `CopyFromScreen` и просмотрены:
- вкладка «Графика и FPS» — 21 строка настроек, скролл, маркеры «● изменено»;
- вкладка «Звук и сеть» (с подставленным пресетом «Производительность»: `low`, «Реверберация выключено ● изменено»);
- вкладка «Windows-твики» — статус: Game Mode 0, GameDVR 0, AppCapture 0, HAGS 2 (on), план питания 8c5e7fda (High Performance);
- вкладка «Тест FPS» — после исправления `.pack()` описание отображается;
- запуск через `poe2opt_gui.bat`: процесс `pythonw` с окном «PoE 2 Optimizer — настройки производительности» найден.

## 4. Боевой тест на реальном конфиге

1. `taskkill /PID` (мягко, без `/F`) закрыл игру; хеш конфига при закрытии не изменился.
2. `python poe2opt.py apply performance` → 7 изменений, бэкап `poe2opt-backup-20261230-170846.ini`, `verify` → OK.
3. Запуск игры → pid 17868, `Responding=True`, окно «Path of Exile 2».
4. `rollback` → SHA256 совпал с бэкапом; `verify` → OK (balanced 22/23).
5. Запуск игры в baseline-состоянии, замеры (см. п. 5).
6. `apply performance` (бэкап `poe2opt-backup-20261230-171538.ini`), запуск игры → pid 5812, `Responding=True`; после выхода игра перезаписала конфиг — **все ключи пресета сохранились, кроме `screenspace_effects`** (игра вернула `1`).
7. Отдельный эксперимент: ручная установка `screenspace_effects=0` → запуск → выход → в файле снова `1`. **Вывод: ключ не управляется, исключён из схемы и пресетов.**
8. Текущее состояние реального конфига: пресет `performance` применён (`verify`: performance 22/22, balanced 17/22, quality 12/22, VERIFY OK).

## 5. Замеры FPS (Intel PresentMon 2.6.1, ETW)

Сцена: экран логина PoE2 (анимированный 3D-фон, дождь). Окно замера 15–20 с. PoE2 имеет
`background_framerate_limit_enabled=true, background_framerate_limit=30`, поэтому перед каждым замером
окну PoE2 возвращался фокус и временно выставлялся topmost (`POE2_KNOWLEDGE/_tools/focus_poe.ps1`), в лог писался
признак `foreground_is_poe`. В фоне периодически работала другая игра пользователя (общая нагрузка на GPU).
Полные записи — в `fps_results.md`.

| Серия (foreground=True) | Средний FPS | 1% low | GPU-время кадра (ср.) | Медианный кадр |
|---|---|---|---|---|
| BASELINE (до), 3 прогона | 31.1 / 30.5 / 30.1 | 14.5 / 13.4 / 13.4 | 29.9 / 30.2 / 30.1 мс | 33.3 мс |
| PERFORMANCE (после), 3 прогона | 37.9 / 33.8 / 55.7 | 16.4 / 16.4 / 28.2 | 22.5 / 25.1 / 15.8 мс | 27.8 / 33.3 / 16.7 мс |

**Итог по медианам:** средний FPS 30.5 → 37.9 (+24%), 1% low 13.9 → 16.4 (+18%), GPU-время кадра 29.9 → 22.5 мс (−25%).
Третий прогон performance (55.7 FPS) снят после ~1.5 мин работы динамического разрешения (цель 60 FPS) — верхняя граница эффекта на этой сцене.

Честные оговорки:
- Замеры «до» стабильны (разброс 1 FPS), «после» — нет: динамическое разрешение снижает внутреннее разрешение постепенно, плюс фоновая игра пользователя.
- Сцена — экран логина, не геймплей; на игровых локациях абсолютные значения будут другими.
- Шумные прогоны, снятые без фокуса (27.5 / 25.4 / 21.9 FPS — действовал фоновый лимит 30 FPS), в выводы не берутся, но оставлены в `fps_results.md` для истории.
- Эффект достигнут ключами: `texture_quality Low`, `bloom_strength 0`, `use_dynamic_resolution true`, `dynamic_resolution_fps 60`, `vsync_mode Off`, `reverb_enabled2 false` (плюс несохраняемый игрой `screenspace_effects`).

## 6. Windows-твики (`windows_tweaks.ps1`)

Проверено ранее в этот же день: `status → apply → rollback → status` — реестр (Game Mode, GameDVR, AppCapture) и план питания
вернулись к исходным значениям; `D3DSCache` очищен (24 объекта, пересоздаётся), HAGS не трогалась.
Итоговое состояние после отката (вкладка «Windows-твики»): Game Mode 0, GameDVR 0, AppCapture 0, HAGS 2 (on), план питания High Performance (8c5e7fda).
Твики **не применены** поверх системы (оставлены в исходном состоянии) — применить можно одной кнопкой в меню.

## 7. Ограничения

- Только INI-конфиг и настройки ОС; запрещённых методов (инжекторы, DLL-хуки, чтение/запись памяти игры, изменение её файлов, боты, макросы) нет.
- `upscale` FSR/XeSS/DLSS — не проверялись на этой машине (RX 580); рекомендуется Bilinear/FSR.
- `renderer_type=Vulkan`, `networking_type=predictive`, `fullscreen` — доступны в меню вручную, в пресеты не входят и не тестировались.
- HAGS меняется только вручную флагом `-EnableHAGS`/`-DisableHAGS` (нужны права администратора).

## 8. Версия 3 (вечер 2026-12-30): оверлей в игре, горячие клавиши, стиль PoE2, вкладка доната, «не мыльная картинка»

**Новое в коде:**
- `overlay.py` — внутриигровой оверлей (ToS-safe, отдельное topmost-окно, в игру не внедряется): FPS, время кадра, 1% low,
  GPU-время кадра, CPU Present, RAM игры, график кадра, текущий пресет из конфига, PID; данные — PresentMon окнами по 3 с.
  В игре окно прозрачно для мыши (`WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_LAYERED`), периодически поднимается над topmost-окном игры;
  на рабочем столе интерактивно (перетаскивание, кнопки «Меню»/«Скрыть»). Найдено при тесте: окно игры в borderless-режиме тоже topmost,
  поэтому без повторного `SetWindowPos(HWND_TOPMOST)` оверлей оказывался под игрой; клики по оверлею раньше крали фокус игры → сделан click-through.
- Горячие клавиши через Win32 `RegisterHotKey` (без хуков): **Ctrl+Alt+O** — оверлей вкл/выкл, **Ctrl+Alt+M** — свернуть/показать окно мода.
  Проверено: `hk_test.py` — обе клавиши зарегистрированы и срабатывают (`got: ['overlay', 'window']`), в игре оверлей открывается по Ctrl+Alt+O.
- Палитра меню и оверлея — тёмное фэнтези PoE2 (уголь #12100d, бронза #4a3b22, золото #c8a24a, пергамент #e8dcc2), заголовки Georgia.
- Новая вкладка **«Поддержать автора»**: ссылка https://donatex.gg/donate/kailonely, кнопки «Открыть страницу доната» и «Скопировать ссылку» (+ автотест).
- Вкладка «Тест FPS и оверлей»: блок оверлея, подсказка по горячим клавишам, кнопка «Свернуть в оверлей».
- «Не мыльная картинка»: добавлена настройка `upscale_sharpness` (резкость, 0…1; в игре отображается как «Резкость 15% → 40%»), пресеты переведены
  на `upscale=FSR` + `upscale_sharpness=0.4`, цель динамического разрешения снижена 60 → 50, `texture_filtering=1`. В игре проверено:
  панель настроек показывает «Режим масштабирования: FSR», «Резкость 40%», «Динамическое разрешение: Включено», и после выхода ключи сохраняются.
- `poe2opt.py`: функция `parse_presentmon_csv` вынесена в ядро (используется GUI и оверлеем); в схеме 29 настроек; `PRESET_DESCS`.
- Автотест: `rows=29`, `preset_performance_changes=16`, `overlay_demo_fps=29`, `donate_tab=OK` — SELFTEST OK.

**Замеры (лагерь, PoE2 1.0.1, RX 580 2048SP, 2560×1440; F1 игры + PresentMon 20 с):**
| Серия | F1 игры | PresentMon средний | 1% low | GPU-кадр |
|---|---|---|---|---|
| BASELINE | 36 FPS / 28 мс / GPU 25.0 мс | 33.7 / 36.0 | 24.2 / 34.5 | 25.0 / 25.3 мс |
| PERFORMANCE v2 | 47 FPS / 21 мс / GPU 19.0 мс | 48.7 / 50.2 | 34.3 / 31.5 | 19.2 / 18.5 мс |
Лагерь: 34.9 → 49.5 FPS (+42%), 1% low 24.2 → 34.3, GPU 25.1 → 18.8 мс (−25%). F1 и PresentMon совпадают.
Экран логина (Stockholm), PRESET v2: F1 = 29 FPS / 34 мс / GPU 22.9 мс; оверлей мода = 29 FPS / 34.0 мс / GPU 22.9 мс — совпадение.
После выхода из игры конфиг: performance 23/23, VERIFY OK; последний бэкап для отката — `poe2opt-backups/poe2opt-backup-20261230-175914.ini` (исходный конфиг).
Скриншоты: `%TEMP%\opencode\final_full.png` (F1 + оверлей на экране логина), `final_ovl.png`, `base_f1*.png`, `perf_f1*.png`, `ui_main.png`, `ui_donate.png`, `ui_fps.png`.

## 9. Версия 4.0.0 (вечер 2026-12-30): публичный продукт — exe, автоподбор, чёткость, 7 страниц, твики на Python

**Что сделано:**
- Данные вынесены в `data/settings.json` (29 настроек: ru/en подписи, подсказки, влияние на GPU/картинку, флаг чёткости) и
  `data/profiles.json` (3 профиля, 3 пресета чёткости + «Своя», правила `auto`: классы GPU, пороги разрешения/VRAM, fallback,
  причины, рекомендация рендерера).
- `hwdetect.py` — железо без сторонних утилит (CIM/реестр/psutil/EnumDisplaySettings), поиск игры (настройка → процесс →
  Steam `libraryfolders.vdf` → стандартные пути C–H), `recommend_profile` / `recommend_renderer`.
- `tweaks.py` — Python-порт `windows_tweaks.ps1` (59 юнит-тестов в `POE2_KNOWLEDGE/_tools/test_tweaks.py`), исправлен баг
  восстановления плана питания; совместимый JSON-бэкап/лог.
- `poe2ui.py` — 3 темы, шрифты Cormorant Garamond + PT Sans (OFL, подключаются из памяти), RU/EN (184 ключа), виджеты.
- `poe2opt_gui.py` переписан: 7 страниц (Главная, Профили, Детали, Тест/замеры, Бэкапы/откат, Настройки, Поддержать),
  автоопределение в фоне, модель отложенных изменений, подтверждения, прогресс-бар, график замеров, опциональные звуки.
- `build.py` — PyInstaller `--windowed --onefile`, иконка, версия Windows, релизная папка и zip.
- Рендерер по замеру: правило `RX 580 → Vulkan` (см. п. 10), автотест рендерера расширен (RX 580 → Vulkan, RX 6800 XT → DX12, RTX 4070 → DX12).
- Порог `strong.min_vram_quality` 6144 → 8192 МБ: 4K и VRAM ≤ 8 ГБ → «Баланс» (как в ТЗ); `auto_rules=9`.

**Автотесты:**
- `python selftest.py` → `rows=29`, `auto_rules=9 ok`, `renderer_recommend=OK`, `clarity_presets=OK`,
  `preset_performance_changes=15`, `fields_match_file_after_apply=OK`, `rollback_sha256_match=OK`, `backups_list=1`,
  `presentmon_missing_csv=handled`, `overlay_demo_fps=29 hotkeys=overlay,window ok`, `pages=7 built ok`, `donate_tab=OK`,
  `i18n_keys=184 OK`, `SELFTEST OK`; CLI-часть — OK, откат байт-в-байт, реальный конфиг не тронут.
- **exe в чистом профиле** (`_tools/clean_test.ps1`: PATH без Python, свой LOCALAPPDATA/USERPROFILE, копия конфига):
  `PoE2Optimizer.exe --selftest` → exit code 0, тот же вывод в `%LOCALAPPDATA%\PoE2Optimizer\selftest.log`, копия конфига не изменена;
  обычный запуск → окно «PoE 2 Optimizer 4.0.0» отрисовано (`screenshots/exe_clean_profile_home.png`), консольных окон нет.
- Метаданные exe: ProductName, FileDescription, 4.0.0.0, Kailonely, MIT; zip `PoE2Optimizer-4.0.0-win64.zip` — 11 файлов, ~11.9 МБ.

**Визуальная проверка:** скриншоты всех 7 страниц (RU/золото), EN + «Кровавая луна» — в `screenshots/gui_*.png`; замечания
исправлены (график при resize, время бэкапов из имени файла, длинные строки твиков/звука, кнопки главной, фильтр «Все»).

## 10. Замеры v4 (лагерь, та же машина; сырые данные — `fps_results.md`)

| Серия (20 с, foreground) | Средний FPS | 1% low | GPU-кадр | Примечание |
|---|---|---|---|---|
| DX12, performance + clarity balanced (0.4/50) | 48.9 / 48.0 | 26.6 / 31.2 | 18.8 / 19.1 мс | другая точка лагеря |
| DX12, performance + clarity sharp (0.6/45) | 48.4 | 15.6 (кадр 149.9 мс) | 18.8 мс | чёткость +32 % |
| **Vulkan**, performance + clarity balanced, точка B | **60.2 / 60.4** | 33.6 / 32.1 | 15.6 / 15.5 мс | 1201/1204 кадра |
| DX12, performance + clarity balanced, точка B (прогрев) | 35.2 → 53.2 / 52.1 / 52.0 | 24.2 → 28.4–31.6 | 15.0 → 17.8 мс | первый прогон — компиляция шейдеров |

Вывод: на RX 580 Vulkan быстрее DX12 на той же точке (+16 % FPS, −12 % GPU-время). Конфиг после эксперимента возвращён на
DX12 + performance + clarity balanced (23/23, VERIFY OK); бэкапы v4 — `poe2opt-backup-20261230-184639/184833.ini`.
Скриншоты игры: `game_cmp_sharp_040_vs_060.png` (чёткость), `game_dx12_spotB_full.jpg` / `game_vulkan_spotB_full.jpg` (рендереры).

## 11. Проверки v4.1.0 (2026-12-30)

* `python selftest.py` → `SELFTEST OK`:
  `rows=29`, `verify_before=OK`, `auto_rules=9 ok`, `renderer_recommend=OK`, `gpu_tier_longest_match=OK` (15 названий GPU),
  `renderer_in_profile=OK` (`profile_values` + pending: Vulkan / keep / неизвестный рендерер), `autotune_logic=OK` (кандидаты для слабого/среднего/сильного ПК,
  record / advance / best / перезамер / save-load / summary_rows / finish / delete), `hw_report=OK`, `clarity_presets=OK`,
  `fields_match_file_after_apply=OK`, `rollback_sha256_match=OK`, `overlay_demo_fps=29`, `pages=7 built ok` (в т.ч. «Замеры» с активным мастером),
  `gui_hw_report=OK`, `donate_tab=OK`, `i18n_keys=222 OK`.
  CLI: `apply performance --clarity sharp --renderer Vulkan` → `renderer_type = Vulkan`, verify OK, rollback байт-в-байт;
  `apply auto --renderer auto --dry-run` → «Рендерер (авто)»; `hw --save` → `hw_report.txt` с рекомендацией профиля.
* Сборка: `python build.py` → `dist/PoE2Optimizer.exe` 11.7 МБ; `dist/PoE2Optimizer-4.1.0-win64.zip` 11.5 МБ (11 файлов; README 4.1.0 и presets с новыми правилами внутри).
  Версия exe: ProductName «PoE 2 Optimizer», FileVersion 4.1.0.0, Kailonely, MIT.
* **Чистый профиль** (`clean_test.ps1`, exe из релизной папки, PATH без Python, свой LOCALAPPDATA, копия конфига): `--selftest` → exit 0,
  `selftest.log` в чистом `%LOCALAPPDATA%\PoE2Optimizer`, конфиг-копия не изменена (SHA256); GUI → окно «PoE 2 Optimizer 4.1.0»
  (`screenshots/exe_clean_profile_home.png`), окон консоли нет, лишних процессов нет.
* Live-конфиг не изменялся: `renderer_type = DirectX12`, `VERIFY: OK`.
* Скриншоты v4.1: `gui41_home.png`, `gui41_home_en.png` (EN, тема «Холодная сталь»), `gui41_profiles_scroll.png` (рендерер), `gui41_bench_empty.png`,
  `gui41_bench_at.png` (мастер: 1 шаг замерен 60.2 FPS / 33.6 / 15.6 мс, 2-й текущий), `gui41_settings_scroll.png` (отчёт о железе).
* Не проверялось физически: прохождение мастера подбора с реальным перезапуском игры (логика и отрисовка состояний — синтетические данные);
  реальные замеры на NVIDIA/Intel GPU (только таблица gpu_tiers и отчёт о железе).

## 12. v4.2.0 — поток «в один клик» и автооверлей

* GUI, после применения (`_poll_apply_q`): если игра закрыта и exe игры найден — вопрос «Настройки применены. Запустить Path of Exile 2 сейчас?»;
  «Да» → `_launch_game()`. Тот же вопрос задаётся, когда применять нечего (конфиг уже совпадает). Если игра запущена — предупреждение, как раньше.
* Автооверлей (`_tick_game_status`, каждые 3 с): пока игра запущена, оверлей показывается сам (`_ensure_overlay().show()`), при выходе — прячется.
  Переключатель «Автооверлей при запуске игры» в «Настройках» (`user["overlay_auto"]`, по умолчанию вкл); после ручного скрытия по `Ctrl+Alt+O`
  в течение сессии игры оверлей не навязывается.
* i18n: +4 ключа (226): `overlay_auto_on`, `applied_launch_q`, `set_overlay_auto`, `set_overlay_auto_hint`.
* Версия 4.2.0 (`APP_VERSION`, FileVersion 4.2.0.0).
* Тесты: `python selftest.py` → SELFTEST OK (`i18n_keys=226`); `clean_test.ps1 -Mode selftest` для exe 4.2.0 в чистом профиле → exit 0,
  `SELFTEST OK`, конфиг-копия не изменена; `clean_test.ps1 -Mode gui -Page home` → окно «PoE 2 Optimizer 4.2.0»,
  скриншот `screenshots/exe_clean_profile_home.png`.
* Сборка: `dist/PoE2Optimizer.exe` (11.7 МБ) + `dist/PoE2Optimizer-4.2.0-win64/` + `dist/PoE2Optimizer-4.2.0-win64.zip` (11.5 МБ, README 4.2.0 внутри).
* Не проверялось физически: авто-показ оверлея при реальном запуске игры (игра была закрыта) и клик «Да» в диалоге запуска — логика проверена по коду.

## 13. v4.3.0 — иконка, читаемость текстов, отзывчивость окна

* Иконка (`assets/make_icon.py`, тот же мотив): скруглённый квадрат (стиль аватара) с прозрачными углами, объёмное золото,
  суперсэмплинг 4×; `icon.png` 512 RGBA, `icon_256.png`, `icon.ico` (16, 24, 32, 48, 64, 128, 256; мелкие кадры — 32-бит BMP,
  крупные — PNG). Иконка exe/окна, логотип в боковой панели и на главной используют новую `icon.png`/`icon.ico`.
* Читаемость: `ui.autowrap()` — `wraplength` меток равен фактической ширине (главная: путь к игре, путь к конфигу, строка
  рендерера, причина рекомендации, предупреждение; карточки профилей). Длинные пути и описания больше не обрезаются.
* Отзывчивость: `_tick_game_status` больше не вызывает `tasklist` в UI-потоке — опрос в фоновом потоке (`_game_pids_async`),
  результат в `_gpids`/`_gpids_q`; чипы, предупреждение и автооверлей работают по кэшу. После запуска/закрытия игры кэш сбрасывается.
* Логика: «Оптимизировать», когда менять нечего, теперь тоже предлагает запустить игру (раньше early-return показывал только
  «изменений нет»); в списке бэкапов всегда отмечен «последний» (если файл состояния указывает на другой файл — помечается
  самый свежий из списка); подсказка горячих клавиш разбита на две строки (`footer_keys`, RU/EN).
* Автотест GUI: добавлены проверки `game_pids_async=OK` (фоновый опрос завершается, UI обновляется) и `backups_latest_marked=OK`
  (метка «последний» у первой строки списка бэкапов).
* Версия 4.3.0 (`APP_VERSION`, FileVersion 4.3.0.0).
* Тесты: `python selftest.py` → SELFTEST OK (`i18n_keys=226`, `pages=7`, `game_pids_async=OK`, `backups_latest_marked=OK`);
  `clean_test.ps1 -Mode selftest` для exe 4.3.0 → exit 0, `SELFTEST OK`, конфиг-копия не изменена;
  `clean_test.ps1 -Mode gui -Page home` → окно «PoE 2 Optimizer 4.3.0», скриншот `screenshots/exe_clean_profile_home.png`.
* Скриншоты пересняты на 4.3.0 (1256×869, данные `C:\Users\Public\PoE2\data`, конфиг-копия `C:\Users\Public\PoE2\`):
  home, profiles, profiles_scroll, params, bench_at, backups (видна метка «последний»), settings_scroll, donate,
  home_en_steel, exe_clean_profile_home.
* Сборка: `dist/PoE2Optimizer.exe` (11.8 МБ) + `dist/PoE2Optimizer-4.3.0-win64/` + `dist/PoE2Optimizer-4.3.0-win64.zip` (11.6 МБ).
* Не проверялось физически: запуск игры кнопкой «Да» из диалога после «Оптимизировать» без изменений (игра была закрыта, логика по коду).

## 14. v4.3.1 — исправление пустых вкладок (`bad window path name`)

* Баг: в `_show_page()` при переходе на вкладку, которой ещё нет в кэше, уничтожались все дочерние фреймы `self.content`
  (включая ранее открытые страницы), но записи о них оставались в `self.pages`. Возврат на уже открытую вкладку пытался
  `pack()` удалённого окна → `_tkinter.TclError: bad window path name ...` → содержимое не отрисовывалось (пустая страница,
  пропадал статус-бар). Воспроизводилось в реальном профиле при переключении вкладок; в v4.3.0 не ловилось, т.к. скриншоты
  снимались в отдельных процессах с `--page`.
* Фикс: в ветке пересборки страницы `self.pages = {}` сразу после `destroy()` детей `content` (кэш соответствует живым окнам).
* Автотест GUI: после сборки всех страниц — два круга навигации без `force` (`_show_page(key)`), для каждой вкладки
  проверяется, что фрейм существует, упакован (`winfo_manager() == "pack"`) и имеет дочерние виджеты → `nav_roundtrip=OK`.
* Ручная проверка в реальном профиле (`%LOCALAPPDATA%\PoE2Optimizer`, реальный конфиг): клики по всем 7 вкладкам и возвраты
  (home → profiles → home → settings → backups → home) — 13 переходов, 0 исключений, все страницы отрисованы (скриншоты в
  `%TEMP%\opencode\nav\`, не в репозитории).
* Версия 4.3.1 (`APP_VERSION`, FileVersion 4.3.1.0). Сборка: `dist/PoE2Optimizer.exe`, `dist/PoE2Optimizer-4.3.1-win64.zip`.
  `selftest.py` → SELFTEST OK (`nav_roundtrip=OK`, `i18n_keys=226`); exe в чистом профиле без Python в PATH → `--selftest` exit 0,
  GUI-окно «PoE 2 Optimizer 4.3.1».
* Не проверялось: сценарий с реальным запуском игры (игра закрыта).

## 15. v4.3.2 — памятка «Как пользоваться» на главной

* `poe2opt_gui.py` (`_build_home`): в правую колонку под блоком кнопок добавлена карточка «Как пользоваться» — 3 шага
  (закрыть игру → «Оптимизировать» → «Да» на вопрос о запуске → автооверлей, Ctrl+Alt+O) и примечание про остальные вкладки.
* `poe2ui.py`: +5 ключей RU/EN (`howto_title`, `howto_1`, `howto_2`, `howto_3`, `howto_note`) → 231 ключ; тексты коротко
  переносятся через `ui.autowrap`.
* Проверено визуально: RU (реальный профиль, 1256×869) и EN (тема steel) — карточка целиком помещается под кнопками,
  ничего не обрезается и не вылезает за окно.
* Версия 4.3.2 (`APP_VERSION`, FileVersion 4.3.2.0). `selftest.py` → SELFTEST OK (`nav_roundtrip=OK`, `i18n_keys=231`);
  exe 4.3.2 в чистом профиле → `--selftest` exit 0, окно «PoE 2 Optimizer 4.3.2»; обновлены `screenshots/gui_home_ru.png`,
  `gui_home_en_steel.png`, `exe_clean_profile_home.png`.

## 16. v4.4.0 — защита от «тихих» ошибок и понятные сообщения

* `App.report_callback_exception`: текст любой ошибки Tk-колбэка дописывается в `%LOCALAPPDATA%\PoE2Optimizer\errors.log`
  (или в `DATA_DIR`), в обычном режиме показывается окно «Ошибка интерфейса» с путём к файлу и пометка в статус-баре
  («настройки игры при этом не тронуты»); в selftest — копится в `_selftest_errors` и проверяется в конце (`ui_errors=0 OK`).
* Результат применения: `applied_ok` → «Готово: применено параметров: {n} · бэкап: {backup}» (только имя файла), в диалог
  добавлена строка «Если что-то не понравится — кнопка „Откатить“ на главной вернёт настройки как были».
* «Проверить обновления» (`_check_update`): текст «Установлена версия {v} — это последняя известная версия. Новые версии
  публикуются на GitHub.» и вопрос «Открыть страницу релизов в браузере?» → `webbrowser.open(RELEASES_URL)`; сетевых запросов
  из программы нет.
* «Бэкапы»: при отсутствии `poe2opt_log.md` вместо «—» выводится `bk_log_empty` (история появится после первого применения/отката).
* Главная: при 1–3 отличиях строка «Будет изменено…» дополняется списком «Название: было → станет» (`_fmt_val`, RU/EN),
  метка переносится через `ui.autowrap`.
* «Настройки»: кнопки «Открыть папку» рядом с папкой игры и файлом конфига; путь конфига — `ui.autowrap`.
* `poe2ui.py`: +7 ключей RU/EN (`err_title`, `err_body`, `applied_undo_hint`, `set_update_go`, `set_update_open`, `bk_log_empty`,
  `set_open_folder`) → 238; `poe2opt.py`: `RELEASES_URL`, версия 4.4.0.
* Тесты: `selftest.py` → SELFTEST OK (`nav_roundtrip=OK`, `ui_errors=0 OK`, `i18n_keys=238`); визуально проверены главная
  (детализация изменения), «Настройки» (кнопки «Открыть папку»); exe 4.4.0 в чистом профиле → `--selftest` exit 0, GUI-окно.
* Не проверялось: открытие страницы релизов в браузере и окно ошибки интерфейса вживую (логика по коду; обработчик
  проверен в selftest-режиме без диалога).

## 17. v4.5.0 — память оверлея, «Простой режим», автотест exe «как пользователь»

* `overlay.py` (`OverlayWindow`): состояние читается из `user_settings.json` (`ovl_pos`, `ovl_alpha`, `ovl_scale`,
  `ovl_hint_shown`) и сохраняется через колбэк `on_save` → `App._save_overlay_state`. Позиция пишется после перетаскивания
  (`<ButtonRelease-1>`), при показе/скрытии и смене прозрачности; при восстановлении зажимается в границы экрана.
  `Ctrl`+колесо — прозрачность (0.40–1.00 шаг 0.05), `Shift`+колесо — размер (0.8–1.6 шаг 0.1; пересобираются шрифты,
  подложка графика и окно). Первое `show()` на 12 секунд показывает подсказку «Перетащите мышью куда удобно · Ctrl+Alt+O —
  скрыть/показать» и больше не повторяет её; нижняя строка постоянно подсказывает `Ctrl+Alt+M` и колесо мыши.
  Базовая высота окна 196 → 212 px (две строки подсказки).
* `poe2opt_gui.py`: «Простой режим» (`simple_mode`, по умолчанию выкл.) — `SIMPLE_HIDDEN = ("params", "bench")`: в `_build_ui`
  эти пункты не создаются, `_show_page` для скрытой вкладки уводит на главную, кнопка «Замеры» на главной не показывается;
  переключатель `_toggle_simple` в «Настройках» (строка под «Автооверлеем»). `--navspots` — служебный режим: пишет JSON
  с координатами кнопок меню относительно окна (`POE2OPT_NAVSPOTS` или `navspots.json` в папке данных), окно прозрачное.
* `poe2ui.py`: +2 ключа RU/EN (`set_simple`, `set_simple_hint`) → 240.
* `selftest.py`/GUI-автотест: `overlay_memory=OK` (флаг подсказки, смена альфы колесом, позиция, масштаб 1.1/1.0,
  «перезапуск» — новый `OverlayWindow` восстанавливает позицию/альфу из настроек), `simple_mode=OK nav=5/7` (5 пунктов меню,
  переход на скрытые вкладки → главная, все 5 страниц строятся; выключение возвращает 7 пунктов), `ui_errors=0 OK`,
  `i18n_keys=240`.
* `POE2_KNOWLEDGE/_tools/exe_clickthrough.py`: запускает `dist\PoE2Optimizer.exe` в чистом профиле (свой LOCALAPPDATA/
  USERPROFILE, копия конфига, POE2OPT_CONFIG, PATH без Python), получает координаты меню через `--navspots`, запускает
  `--page home`, поднимает окно поверх, кликает мышью по всем 7 вкладкам, снимает окно PrintWindow, проверяет контраст и
  число цветов области контента, попарную разницу страниц и пустые `errors.log`/`gui_error.log`; скриншоты и `result.txt`
  в `%TEMP%\poe2_clickthrough`.
* Визуально проверены оверлей при масштабе 1.0/1.3/0.8 (подсказка, перенос строк, ничего не обрезано), главная и
  «Настройки» в простом режиме.
* Не проверялось вживую на реальном мониторе: перетаскивание оверлея мышью и колесо мыши (меняются через те же
  обработчики, что проверены в selftest вызовами `_wheel_alpha`/`_set_scale`/`_save_state`).
