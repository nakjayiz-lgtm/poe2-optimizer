# fps_results — замеры FPS (Intel PresentMon, ToS-safe)

Средний FPS и 1% low по кадрам, представленным в DWM. Замеры снимайте в одинаковой сцене.

```
[baseline (до оптимизации)] Замер от 2026-12-30 17:08:26 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 27.5
  1% low:      14.5 FPS (худшие 1% кадров)
  Худший кадр: 72.2 мс · медианный кадр: 33.36 мс
  GPU-время кадра (ср.): 29.9 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 545 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Medium, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=Bilinear, vsync_mode=Locked, use_dynamic_resolution=false, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0.25, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[performance preset (после оптимизации)] Замер от 2026-12-30 17:10:07 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 25.4
  1% low:      13.3 FPS (худшие 1% кадров)
  Худший кадр: 101.6 мс · медианный кадр: 38.92 мс
  GPU-время кадра (ср.): 28.9 мс · CPU (Present, ср.): 0.10 мс
  Кадров: 506 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[performance preset (повтор 2)] Замер от 2026-12-30 17:10:35 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 21.9
  1% low:      11.7 FPS (худшие 1% кадров)
  Худший кадр: 88.4 мс · медианный кадр: 44.43 мс
  GPU-время кадра (ср.): 29.0 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 436 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[performance preset (повтор 3)] Замер от 2026-12-30 17:10:55 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 53.7
  1% low:      23.9 FPS (худшие 1% кадров)
  Худший кадр: 44.4 мс · медианный кадр: 16.68 мс
  GPU-время кадра (ср.): 16.0 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 1069 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE run 1] Замер от 2026-12-30 17:11:37 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 39.7
  1% low:      16.1 FPS (худшие 1% кадров)
  Худший кадр: 66.7 мс · медианный кадр: 24.36 мс
  GPU-время кадра (ср.): 21.1 мс · CPU (Present, ср.): 0.11 мс
  Кадров: 591 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE run 2] Замер от 2026-12-30 17:11:53 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 47.2
  1% low:      16.4 FPS (худшие 1% кадров)
  Худший кадр: 66.8 мс · медианный кадр: 18.74 мс
  GPU-время кадра (ср.): 18.0 мс · CPU (Present, ср.): 0.13 мс
  Кадров: 705 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE run 3] Замер от 2026-12-30 17:12:10 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 33.1
  1% low:      14.4 FPS (худшие 1% кадров)
  Худший кадр: 77.0 мс · медианный кадр: 33.31 мс
  GPU-время кадра (ср.): 25.3 мс · CPU (Present, ср.): 0.09 мс
  Кадров: 493 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE run 1] Замер от 2026-12-30 17:12:34 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 37.9
  1% low:      16.4 FPS (худшие 1% кадров)
  Худший кадр: 61.1 мс · медианный кадр: 27.80 мс
  GPU-время кадра (ср.): 22.5 мс · CPU (Present, ср.): 0.18 мс
  Кадров: 565 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE run 2] Замер от 2026-12-30 17:12:51 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 33.8
  1% low:      16.4 FPS (худшие 1% кадров)
  Худший кадр: 61.1 мс · медианный кадр: 33.31 мс
  GPU-время кадра (ср.): 25.1 мс · CPU (Present, ср.): 0.15 мс
  Кадров: 504 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE run 3] Замер от 2026-12-30 17:13:07 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 55.7
  1% low:      28.2 FPS (худшие 1% кадров)
  Худший кадр: 38.9 мс · медианный кадр: 16.66 мс
  GPU-время кадра (ср.): 15.8 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 831 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=0, upscale=Bilinear, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[BASELINE run 1] Замер от 2026-12-30 17:14:39 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 31.1
  1% low:      14.5 FPS (худшие 1% кадров)
  Худший кадр: 77.8 мс · медианный кадр: 33.30 мс
  GPU-время кадра (ср.): 29.9 мс · CPU (Present, ср.): 0.09 мс
  Кадров: 462 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Medium, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=Bilinear, vsync_mode=Locked, use_dynamic_resolution=false, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0.25, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[BASELINE run 2] Замер от 2026-12-30 17:14:56 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 30.5
  1% low:      13.4 FPS (худшие 1% кадров)
  Худший кадр: 100.0 мс · медианный кадр: 33.31 мс
  GPU-время кадра (ср.): 30.2 мс · CPU (Present, ср.): 0.25 мс
  Кадров: 452 за 14.8 с
  Настройки: renderer_type=DirectX12, texture_quality=Medium, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=Bilinear, vsync_mode=Locked, use_dynamic_resolution=false, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0.25, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[BASELINE run 3] Замер от 2026-12-30 17:15:12 · процесс PathOfExileSteam.exe · окно 15 с
  Средний FPS: 30.1
  1% low:      13.4 FPS (худшие 1% кадров)
  Худший кадр: 82.7 мс · медианный кадр: 33.31 мс
  GPU-время кадра (ср.): 30.1 мс · CPU (Present, ср.): 0.09 мс
  Кадров: 447 за 14.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Medium, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=Bilinear, vsync_mode=Locked, use_dynamic_resolution=false, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0.25, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```


## Итоги серии замеров (2026-12-30, экран логина PoE2 1.0.1, RX 580 2048SP, 2560x1440)

Методика: Intel PresentMon 2.6.1 (`--process_name PathOfExileSteam.exe --v1_metrics --timed 15..20 --terminate_after_timed`).
Перед каждым замером окну PoE2 возвращался фокус и временно выставлялся topmost (`focus_poe.ps1`), т.к. в конфиге
`background_framerate_limit_enabled=true` (30 FPS в фоне). В фоне периодически работала другая игра пользователя.

| Серия (foreground_is_poe=True) | Средний FPS | 1% low | GPU-время кадра (ср.) | Медианный кадр |
|---|---|---|---|---|
| BASELINE (до): 31.1 / 30.5 / 30.1 -> медиана | **30.5** | 13.4-14.5 (медиана 13.4) | 29.9-30.2 мс (медиана 30.1) | 33.3 мс |
| PERFORMANCE (после): 37.9 / 33.8 / 55.7 -> медиана | **37.9** | 16.4 / 16.4 / 28.2 | 22.5 / 25.1 / 15.8 мс | 27.8 / 33.3 / 16.7 мс |

- Медиана среднего FPS: 30.5 -> 37.9 (+24%). Медианное GPU-время кадра: 30.1 -> 22.5 мс (-25%). 1% low: 13.4 -> 16.4 (+22%).
- Третий прогон performance (55.7 FPS, GPU 15.8 мс) снят после ~1.5 мин, когда динамическое разрешение (цель 60 FPS) отработало — верхняя граница эффекта на этой сцене.
- Шумные прогоны без фокуса (27.5 / 25.4 / 21.9 FPS; действовал фоновый лимит 30 FPS + фоновая игра) в выводы не берутся.
- Применённые ключи performance, сохранившиеся после выхода из игры: texture_quality Low, bloom_strength 0, use_dynamic_resolution true,
  dynamic_resolution_fps 60, vsync_mode Off, reverb_enabled2 false. `screenspace_effects=0` игра при выходе сбрасывает в 1 -> ключ исключён из пресета.
- Ограничения: сцена — экран логина (не геймплей); на игровых локациях абсолютные цифры будут другими.
```
[BASELINE (камп, F1: 36 FPS / 28 мс, GPU 25.0 мс) run 1] Замер от 2026-12-30 17:58:31 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 33.7
  1% low:      24.2 FPS (худшие 1% кадров)
  Худший кадр: 55.5 мс · медианный кадр: 27.79 мс
  GPU-время кадра (ср.): 25.0 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 670 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Medium, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=Bilinear, vsync_mode=Locked, use_dynamic_resolution=false, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0.25, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[BASELINE (камп, F1: 36 FPS / 28 мс, GPU 25.0 мс) run 2] Замер от 2026-12-30 17:58:53 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 36.0
  1% low:      34.5 FPS (худшие 1% кадров)
  Худший кадр: 30.5 мс · медианный кадр: 27.77 мс
  GPU-время кадра (ср.): 25.3 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 716 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Medium, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=Bilinear, vsync_mode=Locked, use_dynamic_resolution=false, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0.25, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE v2 (камп: FSR, резкость 0.4, динам.разр. 50) run 1] Замер от 2026-12-30 18:01:01 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 48.7
  1% low:      34.3 FPS (худшие 1% кадров)
  Худший кадр: 33.3 мс · медианный кадр: 22.20 мс
  GPU-время кадра (ср.): 19.2 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 970 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[PERFORMANCE v2 (камп: FSR, резкость 0.4, динам.разр. 50) run 2] Замер от 2026-12-30 18:01:22 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 50.2
  1% low:      31.5 FPS (худшие 1% кадров)
  Худший кадр: 50.0 мс · медианный кадр: 22.19 мс
  GPU-время кадра (ср.): 18.5 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 1000 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```


## Итоги серии v2 (2026-12-30 вечер): оверлей, F1, «не мыльная» картинка, лагерь

Методика: Intel PresentMon 2.6.1, окно 20 с, PoE2 в фокусе/topmost; параллельно снимались показания встроенного F1-оверлея игры.
Сцена: лагерь (Скрытый город, персонаж стоит у портала), PoE2 1.0.1, RX 580 2048SP, 2560x1440.

| Серия (лагерь) | F1 игры | PresentMon средний FPS | 1% low | GPU-время кадра |
|---|---|---|---|---|
| BASELINE (исходный конфиг: Bilinear 15%, vsync Locked, динам.разр. выкл., текстуры Medium) | 36 FPS / 28 мс / GPU 25.0 мс | 33.7 / 36.0 (ср. 34.9) | 24.2 / 34.5 | 25.0 / 25.3 мс |
| PERFORMANCE v2 (FSR, резкость 40%, динам.разр. вкл. цель 50, текстуры Low, bloom 0, vsync Off) | 47 FPS / 21 мс / GPU 19.0 мс | 48.7 / 50.2 (ср. 49.5) | 34.3 / 31.5 | 19.2 / 18.5 мс |

- Лагерь: средний FPS 34.9 -> 49.5 (+42%), 1% low 24.2 -> 34.3, GPU-время кадра 25.1 -> 18.8 мс (-25%).
- F1 игры и PresentMon согласуются: baseline 36 FPS (PM 36.0), perf v2 47 FPS (PM 48.7), GPU 25.0 (PM 25.0) и 19.0 (PM 19.2).
- Экран логина (Stockholm), PERFORMANCE v2: F1 = 29 FPS / 34 мс / GPU 22.9 мс; оверлей PoE 2 Optimizer = 29 FPS / кадр 34.0 мс / 1% low 25.7 / GPU 22.9 мс — совпадение.
  (На экране логина динамическое разрешение почти не влияет; там FPS ~29-30 при любом из пресетов.)
- Игра сохранила после выхода все ключи пресета v2: upscale=FSR, upscale_sharpness=0.4, dynamic_resolution_fps=50, texture_quality=Low, bloom_strength=0, vsync_mode=Off, reverb_enabled2=false (verify: performance 23/23).
- Внутриигровой оверлей PoE 2 Optimizer: отдельное topmost-окно поверх игры, в игре прозрачно для мыши (клики уходят в игру),
  горячие клавиши Ctrl+Alt+O (оверлей) и Ctrl+Alt+M (окно мода); данные PresentMon окнами 3 с.
```
[v4 DX12 perf sharp0.4 run1] Замер от 2026-12-30 18:46:00 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 48.9
  1% low:      26.6 FPS (худшие 1% кадров)
  Худший кадр: 42.1 мс · медианный кадр: 22.19 мс
  GPU-время кадра (ср.): 18.8 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 973 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 DX12 perf sharp0.4 run2] Замер от 2026-12-30 18:46:21 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 48.0
  1% low:      31.2 FPS (худшие 1% кадров)
  Худший кадр: 38.9 мс · медианный кадр: 22.20 мс
  GPU-время кадра (ср.): 19.1 мс · CPU (Present, ср.): 0.07 мс
  Кадров: 957 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 DX12 perf sharp0.6 run1] Замер от 2026-12-30 18:48:27 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 48.4
  1% low:      15.6 FPS (худшие 1% кадров)
  Худший кадр: 149.9 мс · медианный кадр: 22.19 мс
  GPU-время кадра (ср.): 18.8 мс · CPU (Present, ср.): 0.08 мс
  Кадров: 962 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 Vulkan perf sharp0.4 run1] Замер от 2026-12-30 18:50:30 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 60.2
  1% low:      33.6 FPS (худшие 1% кадров)
  Худший кадр: 33.4 мс · медианный кадр: 16.66 мс
  GPU-время кадра (ср.): 15.6 мс
  Кадров: 1201 за 19.9 с
  Настройки: renderer_type=Vulkan, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 Vulkan perf sharp0.4 run2] Замер от 2026-12-30 18:51:02 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 60.4
  1% low:      32.1 FPS (худшие 1% кадров)
  Худший кадр: 32.1 мс · медианный кадр: 16.66 мс
  GPU-время кадра (ср.): 15.5 мс
  Кадров: 1204 за 19.9 с
  Настройки: renderer_type=Vulkan, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 DX12 perf sharp0.4 spotB run1] Замер от 2026-12-30 18:52:51 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 35.2
  1% low:      24.2 FPS (худшие 1% кадров)
  Худший кадр: 50.0 мс · медианный кадр: 33.32 мс
  GPU-время кадра (ср.): 15.0 мс · CPU (Present, ср.): 0.07 мс
  Кадров: 701 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 DX12 perf sharp0.4 spotB run2] Замер от 2026-12-30 18:53:12 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 53.2
  1% low:      31.6 FPS (худшие 1% кадров)
  Худший кадр: 38.9 мс · медианный кадр: 16.68 мс
  GPU-время кадра (ср.): 17.4 мс · CPU (Present, ср.): 0.07 мс
  Кадров: 1060 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 DX12 perf sharp0.4 spotB run3] Замер от 2026-12-30 18:53:39 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 52.1
  1% low:      28.4 FPS (худшие 1% кадров)
  Худший кадр: 42.7 мс · медианный кадр: 16.69 мс
  GPU-время кадра (ср.): 17.8 мс · CPU (Present, ср.): 0.07 мс
  Кадров: 1037 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```

```
[v4 DX12 perf sharp0.4 spotB run4] Замер от 2026-12-30 18:54:00 · процесс PathOfExileSteam.exe · окно 20 с
  Средний FPS: 52.0
  1% low:      30.1 FPS (худшие 1% кадров)
  Худший кадр: 38.9 мс · медианный кадр: 16.70 мс
  GPU-время кадра (ср.): 17.8 мс · CPU (Present, ср.): 0.07 мс
  Кадров: 1036 за 19.9 с
  Настройки: renderer_type=DirectX12, texture_quality=Low, shadow_type=Low, global_illumination_detail=0, light_quality=0, screenspace_effects=1, upscale=FSR, vsync_mode=Off, use_dynamic_resolution=true, framerate_limit_enabled=false, framerate_limit=144, bloom_strength=0, engine_multithreading_mode=enabled, channel_count=low, networking_type=auto
```


## Живой тест v4.8.0 «Турбо 80 FPS» — 2027-01-02 (RX 580 2048SP 8 ГБ, 1440p@180, Vulkan)
Профиль применён и подтверждён в меню игры; фон: AniDesk (захват ~20% GPU, composed-copy present), Roblox простаивает; по просьбе пользователя ничего не закрывалось. Сырые CSV — POE2_KNOWLEDGE/live_tests/2027-01-02_turbo80/.

```
[v4.8.0 TURBO80 swamp-camp idle (фон: AniDesk+Roblox)] Замер от 2027-01-02 02:24:30 · PathOfExileSteam.exe · окно 30 с (PresentMon, msBetweenDisplayChange)
  Средний FPS: 45.29 (по presents: 45.71)
  1% low: 19.32 FPS · 0.1% low: 12.85
  Худший кадр: 77.85 мс · медианный: 21.26 мс · p95 42.33 · p99 44.51
  GPU-время кадра (ср.): 17.23 мс (макс 19.79)
  Кадров: 1355 за 29.89 с · посекундно min/med/max: 41.7/45.5/47.1 FPS
  Настройки: renderer_type=Vulkan, texture_quality=Medium, shadow_type=Low, effects=0, upscale=FSR, upscale_sharpness=0.6, use_dynamic_resolution=true, dynamic_resolution_fps=80, framerate_limit=80(enabled), vsync_mode=Off, 2560x1440 borderless
```

```
[v4.8.0 TURBO80 movement + zone load (фон: AniDesk)] Замер от 2027-01-02 02:47:55 · PathOfExileSteam.exe · окно 40 с (PresentMon, msBetweenDisplayChange)
  Средний FPS: 55.41 (по presents: 55.47)
  1% low: 13.39 FPS · 0.1% low: 3.3
  Худший кадр: 316.44 мс · медианный: 16.66 мс · p95 25.09 · p99 38.89
  GPU-время кадра (ср.): 16.74 мс (макс 25.57)
  Кадров: 2212 за 39.91 с · посекундно min/med/max: 22.7/49.4/72.0 FPS
  Настройки: renderer_type=Vulkan, texture_quality=Medium, shadow_type=Low, effects=0, upscale=FSR, upscale_sharpness=0.6, use_dynamic_resolution=true, dynamic_resolution_fps=80, framerate_limit=80(enabled), vsync_mode=Off, 2560x1440 borderless
```

```
[v4.8.0 TURBO80 ziggurat-camp idle warm (фон: AniDesk)] Замер от 2027-01-02 02:56:48 · PathOfExileSteam.exe · окно 30 с (PresentMon, msBetweenDisplayChange)
  Средний FPS: 54.84 (по presents: 56.42)
  1% low: 25.35 FPS · 0.1% low: 16.36
  Худший кадр: 61.12 мс · медианный: 16.69 мс · p95 27.82 · p99 33.36
  GPU-время кадра (ср.): 13.86 мс (макс 15.54)
  Кадров: 1642 за 29.91 с · посекундно min/med/max: 51.0/55.3/57.3 FPS
  Настройки: renderer_type=Vulkan, texture_quality=Medium, shadow_type=Low, effects=0, upscale=FSR, upscale_sharpness=0.6, use_dynamic_resolution=true, dynamic_resolution_fps=80, framerate_limit=80(enabled), vsync_mode=Off, 2560x1440 borderless
```
