<div align="center">

<img src="src/assets/icon.png" alt="PoE 2 Optimizer" width="128">

# ⚜ PoE 2 Optimizer

**A safe, ToS-friendly Path of Exile 2 settings optimizer for Windows 10/11 — wrapped in a Path of Exile 2–style interface.**

Auto-tuned profiles for your GPU · DirectX 12 / Vulkan picker · FSR sharpness ("no blur") · PresentMon benchmarks ·
in-game overlay · byte-exact backups and rollback

[![Download](https://img.shields.io/badge/⬇_DOWNLOAD-v4.8.2-d4af37?style=for-the-badge)](../../releases/latest)
[![License](https://img.shields.io/badge/license-MIT-4c9be8?style=for-the-badge)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows_10_/_11_x64-0078D6?style=for-the-badge&logo=windows11&logoColor=white)](#installation)
[![ToS-safe](https://img.shields.io/badge/ToS--safe-INI_+_OS_settings_only-2ea44f?style=for-the-badge)](#-safety-and-tos)
[![Donate](https://img.shields.io/badge/❤_Donate-donatex.gg/donate/kailonely-e63946?style=for-the-badge)](https://donatex.gg/donate/kailonely)

**English** · [Русский](README.ru.md)

<img src="screenshots/gui_home_en_steel.png" alt="PoE 2 Optimizer — Home" width="880">

</div>

---

> 🆕 **What's new in 4.8.2 — launch safety net and the full settings sweep.**
> * After Optimize → launch, the app verifies the game actually starts (process + window, ~75 s): an early crash or a
>   missing process triggers an automatic byte-exact config rollback; a live launcher/update window is left alone.
> * Live one-setting A/B on the RX 580 Act-3 camp: full GI/lighting costs **−13 FPS** (+3.4 ms GPU) and High shadows
>   **−2.7 FPS** (+0.55 ms); textures and the FSR scale are neutral in this scene. PoE2 1.0.1 has no separate
>   Reflection/Crowd/Shader-quality/AA toggles (consolidated). Camp ceiling ~69 FPS (~75 GPU-bound).
> * Self-test is isolated from the machine's renderer/user-overlay state; 265 RU/EN strings; `SELFTEST OK` on source and exe.
>
> **From 4.8.1 — live-measured Turbo profile and stronger diagnostics.**
> * **Settings → hardware report** gets a **Copy report** button and live **AMD GPU clocks/load via ADL**
>   (core/memory MHz, activity %, PCIe); anomalously low clocks under high load add an idle/power/thermal-throttle hint.
> * The Turbo 80 profile was **measured live** in the Act-3 camp (RX 580 2048SP, 1440p, Vulkan): a ~69 FPS camp
>   ceiling (~75 GPU-bound); textures and the FSR scale are neutral in this scene, full GI/lighting costs **−13 FPS**
>   (+3.4 ms GPU) and High shadows **−2.7 FPS** (+0.55 ms) — the Minimum profile choices are backed by a one-setting
>   A/B table (`src/TEST_REPORT.md` §20.2).
> * The self-test temp config is isolated from the machine's renderer (forced DirectX12) — the DX12→Vulkan check
>   no longer depends on the user's current renderer. 259 RU/EN strings; `SELFTEST OK` on source and frozen exe.
>
> **From 4.8.0 — the «Turbo 80 FPS» profile, anti-blur and Windows tweak scenarios.**
> * **New profile «Turbo 80 FPS»:** the goal is steady ~80 FPS in dense fights (many monsters, effects and animations).
>   Dynamic resolution targeting **80** picks up frames as the load grows; the **80** FPS limit keeps frame timing even
>   (less 1% low spread); heavy effects off, Medium textures. Honest note: 80 FPS is a target, not a promise — on the
>   measured RX 580 (2560×1440, town) the baseline is 34.9 FPS and the best result 60.2 FPS (Vulkan).
> * **Anti-blur clarity preset «Против мыла»:** full internal resolution with no dynamic drop + FSR + sharpness 0.6 +
>   anisotropic filtering — if the image looks blurry, this removes it (cost: lower FPS). The **«Turbo 80»** preset
>   (FSR 0.6, target 80) is selected automatically with the Turbo profile.
> * **Windows tweak scenarios in Settings:** a **«Turbo (80 FPS)»** / **«Carbon (max)»** switch.
>   * **Turbo** — Game Mode on, Game DVR/background capture off, background apps and suggestions off, Windows visual
>     effects → «best performance», «High Performance» power plan, shader-cache clean. Only `HKCU` + `powercfg` —
>     **no administrator rights needed**.
>   * **Carbon** — everything from Turbo + the Windows multimedia profile (`NetworkThrottlingIndex`,
>     `SystemResponsiveness`) + disabling 23 optional services (Superfetch, indexing, telemetry, Xbox, ICS, print →
>     Manual …) and the «Ultimate Performance» plan if present. **Requires administrator rights**; without them the
>     program honestly reports «no changes applied» and touches nothing (otherwise rollback would be incomplete).
>   * Original registry values, power plan and service start types are backed up — **rollback restores everything**.
>     Services only change their start type and **nothing is stopped**, so the scenario can be applied **with the game
>     running**.
> * **How it's applied — by keys, without PowerShell:** game settings are written as keys into
>   `poe2_production_Config.ini`, Windows via `winreg` (registry keys) and `powercfg`, services via the `Start` key.
>   The single `powershell` in the project only **reads** hardware (`hwdetect`). No overclocking, no injectors or
>   DLL hooks, no reading/writing game memory.
> * Auto-tests: `SELFTEST OK` (GUI + CLI), `tweaks_scenarios=OK` (fake backend, system untouched),
>   `overlay_blockA=OK`, 257 i18n keys RU/EN, byte-exact rollback.
> * **Live in-game re-test (2027-01-02, RX 580 2048SP 8 GB, 1440p, Vulkan, Act 3 camps):** the profile applies and
>   the overlay shows «Preset: Turbo 80 FPS»; PresentMon + in-game F1 + overlay agree at **45–57 FPS** in camp
>   (peak 72 in a light area), GPU 13.9–17.2 ms; the 22.7 FPS dip / 316 ms spike was a zone load + shader compile.
>   **No stable 80** (GPU-bound; 80 is a target for stronger cards), but **no blur either** — 1:1 crops and the
>   Laplacian metric confirm crisp text/world. Measured with background capture (AniDesk ~20% GPU + idle Roblox,
>   nothing closed), so numbers are below a clean local session. Full tables/CSV: `src/TEST_REPORT.md` §20.1,
>   proof shots `screenshots/proof_turbo_*_1440p.jpg`.
>
> **From 4.7.0 — a new PoE2 menu-style overlay design.**
> * Deep charcoal background and aged gold: a gold ◆ diamond ornament and a hairline under the header, header
>   buttons glow gold on hover, «Меню»/«Скрыть» buttons get a thin gold frame.
> * The big FPS number is set in Times New Roman (serif), the «FPS» caption is gold.
> * The frame-time graph uses the new palette: gold average line, red 1% low line, dark-gold 30 FPS dashline and
>   a canvas frame.
>
> **From 4.6.0 — the overlay is fully controllable.**
> * Buttons in the overlay header: `−/+` (transparency), `S−/S+` (size), `II` (pause), `≡` (layout) — the same
>   actions that used to be mouse-wheel and hotkeys only.
> * Three layouts (**full / min / graph**) and a **compact mode** (FPS + frame time only) — remembered between launches.
> * **Low-FPS warning** in Settings (off / 30 / 45 / 60): the FPS number turns red and a sound plays when the average
>   FPS drops below the threshold (the sound setting is respected).
> * Session stats in the status line: `session mm:ss · avg · min · max`.
> * **Custom hotkeys**: overlay (`Ctrl+Alt+O` / `H` / `F12` / `F11`) and window (`Ctrl+Alt+M` / `W` / `F10` / `F9`)
>   are chosen in Settings and stored in `user_settings.json`.
> * Edge magnet (10 px) when you drop the overlay (`Ctrl+Alt+G` snaps manually), `Ctrl+Alt+N` moves it to the second
>   monitor, and a click on the graph (`Ctrl+Alt+Space`) pauses stats collection.
>
> **From 4.5.0 — the overlay remembers its place, plus a Simple mode.**
> * The overlay remembers its position, transparency (`Ctrl` + wheel) and size (`Shift` + wheel) between launches and
>   shows a one-time hint on first display; **Simple mode** hides Parameters and Benchmarks for beginners.
>
> **From 4.4.0 — no more silent errors, clearer messages.**
> * Interface errors are written to `errors.log` and shown in a friendly dialog (your game settings are never touched).
> * After **Optimize**: "Done: N parameter(s) applied · backup: …" plus a hint that **Roll back** restores the previous settings.
> * **Check for updates** explains it's the latest known version and offers to open the releases page in your browser.
> * Empty change log in **Backups** now says so; Home lists exactly what will change when it's 1–3 settings;
>   **Settings** has "Open folder" buttons next to the game folder and config file.
>
> **From 4.3.2 — a plain-language "How to use" card on the Home page.**
> Three short steps for people who don't know anything about configs: close the game and click **Optimize** → answer **Yes**
> to "Launch Path of Exile 2?" → the FPS overlay appears by itself (`Ctrl+Alt+O` hides/shows it); the other tabs are for
> fine-tuning. Available in RU and EN.
>
> **From 4.3.1 — fixed: tabs no longer open empty.** Switching to a new tab destroyed the old pages but kept
> them in the cache, so returning to a visited tab raised `TclError: bad window path name` and the page stayed blank.
> The cache is now reset together with the pages, and a GUI self-test walks all 7 tabs twice (`nav_roundtrip=OK`).
>
> **From 4.3.0 — new icon, no clipped text, smoother window.**
> * **Redrawn icon** (same emblem): rounded-square avatar with transparent corners, richer gold bevel, crisp at 16–48 px — used
>   for the exe, the window, the sidebar logo and the Home page.
> * **Texts no longer cut off** — long paths and descriptions wrap to the real card width (Home, Profiles, recommendation).
> * **The window no longer stutters** — the game-process check (`tasklist`) runs in a background thread instead of the UI thread.
> * **Optimize with nothing to change** now also offers to launch the game; the Backups list always marks the latest backup.
>
> *From 4.2.0:* the **"one click" flow** — click **Optimize** → the app asks *"Launch Path of Exile 2 now?"* → the game starts
> with the new settings and the **overlay appears automatically** while the game runs (and hides when it exits).

## Why this exists

Path of Exile 2 has **29 gameplay-relevant graphics settings**, and most guides tell you to "turn everything off".
That fixes FPS but leaves you with a blurry, ugly game — and it doesn't tell you whether **DirectX 12 or Vulkan** is faster on *your* GPU.

PoE 2 Optimizer does it properly:

* **Auto-selects a profile from your real hardware** (GPU model, VRAM, resolution) and explains *why*.
* **Keeps the picture sharp** — FSR + sharpness tuning instead of disabling everything.
* **Picks the renderer** — DirectX 12 or Vulkan, by recommendation or by your own measurement.
* **Proves it with numbers** — measures real FPS / 1% low / GPU frame time through Intel PresentMon and can run a
  *pick-by-benchmark* wizard across 2–3 profiles to keep the fastest one **on your PC**.
* **Is reversible** — every change is saved to a byte-exact backup (SHA-256 verified), rollback is one click.
* **Is safe** — it only edits the game's plain-text `poe2_production_Config.ini` and per-user Windows settings.
  No injectors, no DLL hooks, no memory reading/writing, no modified game files, no bots or macros.

> Works with **PoE 2 1.0.x** (Full Release, Dec 2026). Not affiliated with Grinding Gear Games. See [Safety and ToS](#-safety-and-tos).

---

## ✨ Features

| | |
|---|---|
| 🧠 **Hardware auto-tuning** | Detects GPU, VRAM, driver, CPU, RAM, OS, monitor resolution/refresh rate; maps the GPU into weak / mid / strong tiers and picks **Max FPS / Balanced / Quality** (plus a safe VRAM fallback for unknown cards). |
| 🎚 **3 profiles × 4 clarity presets** | *Max FPS*, *Balanced*, *Quality* combined with clear-picture presets **Sharp / Balanced / Soft / Custom** (FSR upscaling + sharpness slider). |
| 🖥 **Renderer picker** | **DirectX 12 / Vulkan / Auto (by benchmark) / Keep** — applied together with the profile. On the tested RX 580 Vulkan is faster: **60.2 vs 52.1 FPS**, GPU **15.6 vs 17.8 ms**. |
| 📊 **Real benchmarks** | Intel PresentMon: average FPS, 1% low, worst frame, GPU frame time, CPU present time. History table + chart in `fps_results.md`, verified against the in-game F1 overlay. |
| 🧪 **Pick-by-benchmark wizard** | Applies a candidate profile (with backup) → you measure 15 s in the camp → next profile → finally keeps the best average FPS (tie-break: 1% low). Resumable, resettable to the pre-wizard backup. |
| 🪟 **In-game overlay + auto-overlay** | Separate always-on-top window (not injected): FPS, frame time, 1% low, GPU ms, CPU present, game RAM, frame-time graph. It **shows up by itself when the game starts** and hides on exit (toggle in *Settings*); `Ctrl+Alt+O` toggles it manually, `Ctrl+Alt+M` hides/shows the window. Header buttons for transparency/size, three layouts + compact mode, session min/avg/max FPS, low-FPS warning, edge magnet and second-monitor support. |
| 🗂 **Parameters explained** | All 29 settings in plain language: group, current → proposed value, impact on GPU and on the picture, warnings ("image will get softer", "halos possible"). |
| ↩️ **Backups & rollback** | Every apply creates `poe2opt-backup-YYYYMMDD-HHMMSS.ini` (byte-exact copy, SHA-256 before/after). Restore any backup from the Backups page or the CLI. |
| 🧰 **Safe Windows tweaks** | Game Mode on, Game DVR off, background recording off, High Performance power plan. JSON backup before changes, one-click rollback. HAGS is left alone. |
| 🌍 **RU / EN**, 🎨 **3 themes** | Russian and English UI, three PoE2-inspired themes (*Dark Gold*, *Blood Moon*, *Cold Steel*). |
| 📄 **Hardware report** | One click saves `hw_report.txt` + `hw_report.json` (GPU, driver, display, recommendations — no tokens, no personal data) to help improve the GPU table. |

---

## 📸 Screenshots

<div align="center">

| Home: hardware, recommendation, one-click Optimize | Profiles: clarity, renderer, auto-selection table |
|---|---|
| <img src="screenshots/gui_home_ru.png" width="440"> | <img src="screenshots/gui_profiles_ru.png" width="440"> |
| **Renderer picker (RU)**: Auto / DirectX12 / Vulkan / Keep | **Parameters**: current → proposed, explained |
| <img src="screenshots/gui_profiles_renderer_ru.png" width="440"> | <img src="screenshots/gui_params_ru.png" width="440"> |
| **Benchmarks + pick-by-benchmark wizard** (step 1 measured: 60.2 FPS · 1% low 33.6 · GPU 15.6 ms) | **Backups & rollback**: every change, with change journal |
| <img src="screenshots/gui_bench_autotune_ru.png" width="440"> | <img src="screenshots/gui_backups_ru.png" width="440"> |
| **Settings**: language, theme, sounds, **auto-overlay**, paths, hardware report, Windows tweaks | **Support the author** |
| <img src="screenshots/gui_settings_ru.png" width="440">
<img src="screenshots/gui_overlay_ru.png" width="440" alt="In-game overlay"> | <img src="screenshots/gui_donate_ru.png" width="440"> |

<sub>Other themes / language: <code>gui_home_en_steel.png</code> (above, English · Cold Steel), <code>gui_profiles_renderer_en_blood.png</code> (English · Blood Moon).</sub>

</div>

---

## 🔬 Proof that it works

All numbers below were measured **on the author's PC** with **Intel PresentMon**, in the **hideout (camp)**,
**RX 580 2048SP (8 GB) · Ryzen 5 5600 · 16 GB RAM · 2560×1440 @ 180 Hz**, PoE 2 1.0.x, 20 s per run.
Screenshots show the game's own **F1 overlay** (top-right) — you can compare the digits yourself.
The raw log is in [`src/fps_results.md`](src/fps_results.md).

### Before / after (DirectX 12)

| Run (same camp spot) | Avg FPS | GPU frame time |
|---|---|---|
| **Before** — the author's original in-game settings | **34.9** | 25.1 ms |
| **After** — *Max FPS* + *Balanced* clarity (FSR 0.4 / target 50) | **48.9 – 49.5** | **18.8 ms** |

**≈ +42 % FPS and −25 % GPU frame time**, while the game got *sharper* (see below), not blurrier.

<div align="center">

| Before — F1 shows 21 ms / 34 FPS | After — F1 shows 21 ms / 47 FPS |
|---|---|
| <img src="screenshots/proof_game_baseline_v3.jpg" width="440"> | <img src="screenshots/proof_game_after_v3.jpg" width="440"> |

</div>

### DirectX 12 vs Vulkan on RX 580 2048SP

| Renderer (Max FPS + Balanced clarity, spot B) | Avg FPS (2 runs) | 1% low | GPU frame time |
|---|---|---|---|
| DirectX 12 — first ~30 s (shaders compiling) | 35.2 | 24.2 | 15.0 ms |
| DirectX 12 — after warm-up (3 runs) | 53.2 / 52.1 / 52.0 | 28.4 – 31.6 | 17.4 – 17.8 ms |
| **Vulkan** (2 runs) | **60.2 / 60.4** | **33.6 / 32.1** | **15.6 / 15.5 ms** |

**Vulkan is ~16 % faster and ~12 % lighter on the GPU** on this card — so the built-in recommendation for *RX 580* is **Vulkan**.
Other AMD cards and NVIDIA default to DirectX 12, Intel iGPUs to Vulkan — and you can always override it or measure both yourself.

<div align="center">

| DirectX 12 after warm-up — F1: ~17 ms · 52 FPS · GPU 17.8 ms | Vulkan — F1: 17 ms · 60 FPS · GPU 15.0 ms |
|---|---|
| <img src="screenshots/proof_game_dx12_after_warmup_1440p.jpg" width="440"> | <img src="screenshots/proof_game_vulkan_1440p.jpg" width="440"> |

</div>

### Sharpness: 0.4 → 0.6 at the same FPS

FSR without sharpening looks soapy. Raising `upscale_sharpness` from **0.4 to 0.6** (preset *Sharp*, target 45)
increased the measured sharpness of the same crop by **+32 %** (Laplacian variance 360.74 → 476.0; edge metric 10.52 → 14.15),
with the same average FPS (48.4 vs 48.9/48.0). Full internal resolution is kept; dynamic resolution only reacts when FPS drops.

<div align="center">

<img src="screenshots/proof_sharpness_040_vs_060_crop.jpg" width="880" alt="Sharpness 0.4 (left) vs 0.6 (right), same spot">

<sub>Left: sharpness 0.4 · Right: sharpness 0.6 — same spot, same frame, 100 % crop.</sub>

</div>

| Full frame, sharpness 0.6 (2560×1440, F1 top-right) |
|---|
| <img src="screenshots/proof_game_sharp_060_1440p.jpg" width="880"> |

### Overlay vs in-game F1

| | FPS | Frame | GPU |
|---|---|---|---|
| PoE2 F1 overlay | 29 | 34 ms | 22.9 ms |
| Optimizer overlay (PresentMon, 3 s windows) | 29 | 34.0 ms | 22.9 ms |

### Automated tests

* `python selftest.py` → **`SELFTEST OK`** — GUI + CLI run on a **temporary copy of the config** (the real config is never touched):
  29 settings, 9 auto-selection rules, renderer recommendation, GPU tier matching, renderer in profile/pending, pick-by-benchmark logic,
  hardware report, clarity presets, field-for-field apply, **byte-exact rollback (SHA-256)**, PresentMon-missing handling, overlay demo FPS,
  7 pages built, hardware report from GUI, donate URL, 226 i18n keys.
* **Clean-profile exe test**: the built `PoE2Optimizer.exe` run in an environment **without Python in PATH**, with its own `LOCALAPPDATA`
  and a copied config → `--selftest` exit code 0, config copy unchanged, no console windows, window title *"PoE 2 Optimizer 4.8.2"*.
* Full test report: [`src/TEST_REPORT.md`](src/TEST_REPORT.md).

> **Honesty note.** These are real measurements from one machine. Other GPUs, CPUs and resolutions will give different absolute numbers —
> that is exactly why the app recommends by *your* hardware and why the pick-by-benchmark wizard exists. No numbers here are invented or averaged.

---

## 🚀 Installation

1. **Download** the latest release: [`PoE2Optimizer-4.8.2-win64.zip`](../../releases/latest) (≈ 11.7 MB) — or the single `PoE2Optimizer-4.8.2.exe`.
   The exe is **portable**: Python is not required, nothing is installed, no console window opens.
2. **Close Path of Exile 2.** (The game reads its settings only at start and rewrites the config on exit.)
3. **Run `PoE2Optimizer.exe`.** Windows SmartScreen may warn about an unsigned app: *More info → Run anyway*.
4. **Home page** shows your hardware and a recommendation (profile + renderer) → click **Optimize**.
   The config is backed up first; you can **Rollback** at any time. Right after applying, the app asks **"Launch Path of Exile 2 now?"** — click **Yes**.
5. **That's it** — the game starts with the applied settings and the **overlay appears automatically** over it (it hides when the game exits).
   Optional: `Ctrl+Alt+O` toggles the overlay manually; the pick-by-benchmark wizard is on the *Benchmarks* page.

**Where the app stores its data:** `%LOCALAPPDATA%\PoE2Optimizer` — backups (`poe2opt-backups\`), logs (`poe2opt_log.md`),
settings (`user_settings.json`), wizard state (`autotune.json`), hardware report, Windows tweak backups.

**Requirements:** Windows 10/11 x64. For benchmarks: [Intel PresentMon](https://github.com/GameTechDev/PresentMon) (`winget install Intel.PresentMon.Console`) — the page has a *Find / install guide* hint if it is missing.

---

## 🧭 How to use it

### Pages

| Page | What it does |
|---|---|
| **Home** | Hardware summary, current profile, recommendation with reasons (profile, clarity, renderer), *Optimize* / *Rollback* / *Verify*, overlay, *Measure FPS*, *Launch game*, *Backups*. |
| **Profiles** | Pick one of *Max FPS / Balanced / Quality / Auto (by hardware)*, a clarity preset (*Sharp / Balanced / Soft / Custom* slider), and the **renderer** (*Auto (by benchmark) / DirectX12 / Vulkan / Keep*). Bottom: exactly what will change and *Apply*. |
| **Parameters** | All 29 settings with current → proposed values, hints, GPU/clarity impact and warnings. Filter *Only differences / All*. You can edit a single value manually. |
| **Benchmarks** | Measure 10/20/30 s (PresentMon), tag runs, history table + chart, and the **pick-by-benchmark wizard**. |
| **Backups** | List of backups with date/size, restore any of them (confirmation + SHA-256 check), change journal. |
| **Settings** | Language RU/EN, theme, sounds, game folder, logs & data folder, **Save hardware report**, update check (opens the releases page), **Windows tweaks** (status / apply / rollback). |
| **Support author** | Donate link — voluntary, unlocks nothing, changes nothing. |

### Profiles

| Profile | For whom | Textures | Shadows | GI / lighting / water / screen-space FX | Bloom | FSR / sharpness | Dynamic resolution | V-Sync |
|---|---|---|---|---|---|---|---|---|
| **Max FPS** | weak / integrated GPUs; mid-range at 1440p+ | Low | Low | off / off / off / off | off | FSR 0.4 | on, target 50 | Off |
| **Balanced** | mid-range at 1080p; strong at 4K with ≤ 8 GB VRAM | Medium | Low | off / off / off / off | 0.25 | FSR 0.4 | off | Locked |
| **Quality** | strong GPUs | High | High | on / on / on / on | 0.25 | FSR 0.4 | off | Locked |

Common to all: anisotropic filtering on, particle culling, triple buffering off, FPS cap off, background cap 30 FPS,
engine multithreading, low-quality reverb (reverb kept in *Balanced*/*Quality*), HDR off.
Profiles **do not touch** network, window mode or `mute_in_background`. The renderer is a separate, explicit choice.

### How "Auto (by hardware)" decides

* weak / integrated graphics → **Max FPS**;
* mid-range (RX 580, GTX 1060 …): 1080p → **Balanced**, 1440p and above → **Max FPS**;
* strong (RTX 20/30/40/50, RX 5700+/6700+ …) → **Quality**, but 4K with ≤ 8 GB VRAM → **Balanced**;
* unknown GPU → by VRAM: ≤ 4 GB Max FPS, ≤ 8 GB Balanced, > 8 GB Quality;
* no GPU detected → safe **Balanced** + warning;
* renderer: Intel → Vulkan, **RX 580 → Vulkan** (measured), other AMD/NVIDIA → DirectX 12.

The rules, GPU tiers and texts are plain JSON in [`src/data/profiles.json`](src/data/profiles.json) — new GPUs can be added without code changes.
GPU names are matched with the *longest matching pattern*, so "RX 6600 XT" (strong) never falls into "RX 6600" (mid).

### Clarity ("not a blurry picture")

* `upscale=FSR` + `upscale_sharpness` (0…1): **Sharp** 0.6 / target 45 · **Balanced** 0.4 / 50 (default) · **Soft** 0.25 / 60 · **Custom** slider.
  Above 0.7 halos are possible (the UI warns). Internal resolution never drops below FSR Quality (~67 % per side).
* The engine returns `screenspace_effects` to `1` on exit — so the app does not fight the game over it (documented in the settings hints).

### Pick-by-benchmark wizard (Benchmarks page)

The game loads settings only at start and rewrites the config on exit, so each profile needs a game restart. The wizard does exactly that, step by step:

1. **Start** — builds the candidate list (recommended profile first + the others; *Quality* is added only for strong GPUs or VRAM ≥ 12 GB, so mid-range cards test 2 steps), applies candidate #1 **with a backup**, and remembers the pre-wizard backup.
2. Launch the game, enter the hideout → **Measure step** (PresentMon, 15 s) → FPS, 1% low and GPU ms are recorded.
3. **Next profile** — the game is closed, the next candidate is applied; launch the game and measure again.
4. When all are measured — **Keep "…"** applies the best one (highest average FPS; tie-break by 1% low). A step can be re-measured.
5. **Reset** deletes the wizard state and restores the pre-wizard backup.

State lives in `autotune.json`, so you can close the app and continue later.

### Renderer: DirectX 12 or Vulkan

Choose it in **Profiles → Renderer (API)** (or `--renderer` in the CLI). It is written to the same change list as the profile (`DISPLAY/renderer_type`).
* **Auto (by benchmark)** — follows the recommendation for your GPU;
* **DirectX 12** / **Vulkan** — forced;
* **Keep** — leave the config as it is.

If Vulkan is unstable on your system (crashes, artifacts) — pick DirectX 12.

### Overlay & hotkeys

* `Ctrl+Alt+O` — toggle the in-game overlay; `Ctrl+Alt+M` — hide/show the main window (both are configurable in Settings).
* Overlay controls: `Ctrl+Alt+9`/`0` — transparency, `Ctrl+Alt+8`/`7` — size, `Ctrl+Alt+L` — layout,
  `Ctrl+Alt+C` — compact mode, `Ctrl+Alt+Space` — pause stats, `Ctrl+Alt+N` — second monitor,
  `Ctrl+Alt+G` — snap to the screen edge.
* The overlay is a **separate topmost window** with a PoE2-style frame: FPS, frame time, 1% low, GPU ms, CPU present, game RAM, frame-time graph, current profile, PID.
  It is click-through in game and never steals focus; hotkeys use Win32 `RegisterHotKey` (no hooks).
* Data comes from PresentMon in 3-second windows (slightly lagging behind F1 — by design).

### Windows tweaks (Settings page)

Game Mode **on**, Game DVR **off**, background recording **off**, power plan **High Performance**. HAGS is not touched.
A JSON backup is written before any change; **Rollback** restores old values (and removes what was created). UAC confirmation may be required.
Shader-cache cleanup exists as a separate, explicit action (not part of *Apply*).

---

## 🛡 Safety and ToS

**What the app does**

* Edits **`poe2_production_Config.ini`** — the game's own plain-text user settings file — while the game is closed.
* Changes **per-user Windows settings** (Game Mode / Game DVR / power plan) only when you press *Apply tweaks*, with backup and rollback.
* Writes its own files to `%LOCALAPPDATA%\PoE2Optimizer`.
* Makes **no network requests**. Links (donate, releases) simply open in your default browser.

**What the app does NOT do**

* ❌ No DLL injection, no hooks, no overlays injected into the game process.
* ❌ No reading or writing game memory, no modification of game files.
* ❌ No bots, macros, auto-clickers, input automation or anything that plays for you.
* ❌ No background services, drivers, or kernel components. No telemetry.

Every change to the config is preceded by a **byte-exact backup** and verified with SHA-256; rollback restores the file byte-for-byte.
The optimizer is not affiliated with or endorsed by Grinding Gear Games. Use at your own risk — but everything it does is ordinary user-side settings editing.

---

## 💻 Command line (core)

```text
python src/poe2opt.py list
python src/poe2opt.py apply performance --clarity sharp --renderer Vulkan
python src/poe2opt.py apply auto --renderer auto --dry-run
python src/poe2opt.py status | verify | rollback | log
python src/poe2opt.py hw --save
```

`--renderer` accepts `auto`, `DirectX12`, `Vulkan`. `apply auto` picks the profile (and, for `--renderer auto`, the renderer) from your hardware.
Environment overrides for testing: `POE2OPT_CONFIG`, `POE2OPT_DATA_DIR`, `POE2OPT_BACKUP_DIR`, `POE2OPT_STATE`, `POE2OPT_LOG`, `POE2OPT_USER_SETTINGS`.

---

## 🛠 Build from source

```bash
python -m pip install pyinstaller
cd src
python selftest.py        # CLI + GUI selftest on a temporary copy of the config (the real config is untouched)
python build.py           # -> dist/PoE2Optimizer.exe + dist/PoE2Optimizer-4.8.2-win64.zip
python build.py --no-zip  # exe only
```

Requires Python 3.10+ x64 on Windows. `build.py` generates the Windows version resource, embeds `data/*.json`, `assets/`, README, LICENSE and the FPS log.
Runtime dependencies: Python standard library + `psutil` (process detection); tkinter for the GUI.

### Repository layout

| Path | Purpose |
|---|---|
| `src/poe2opt_gui.py` | the window (7 pages) — entry point of the exe and `pythonw` |
| `src/poe2ui.py` | themes, fonts, RU/EN strings (246 keys), widgets |
| `src/poe2opt.py` | core: 29 settings, profiles, renderer, INI read/write, backup/rollback, log, verify, PresentMon CSV, CLI |
| `src/autotune.py` | pick-by-benchmark logic (candidates, results, best pick, state JSON) |
| `src/hwdetect.py` | GPU / VRAM / driver / CPU / RAM / OS / display detection, game lookup, recommendations, hardware report |
| `src/tweaks.py` | safe per-user Windows tweaks (stdlib only) |
| `src/overlay.py` | in-game overlay + global hotkeys |
| `src/bench.py` | PresentMon benchmark → `fps_results.md` |
| `src/data/settings.json`, `src/data/profiles.json` | settings descriptions, profiles, clarity presets, auto rules and GPU tiers |
| `src/selftest.py`, `src/build.py` | automated test and reproducible build |
| `src/TEST_REPORT.md`, `src/fps_results.md` | test report and raw measurement log |
| `screenshots/` | UI screenshots and in-game proof captures |
| `LICENSE` | MIT |

---

## ❓ FAQ / Troubleshooting

**Windows says "Windows protected your PC".** The exe is not code-signed (it is a free hobby project): *More info → Run anyway*. You can also build it yourself from source.

**I changed settings while the game was running and nothing happened.** The game reads its config only at startup and **overwrites** it on exit. Close the game first (the app offers to close it for you).

**Vulkan crashes / flickers on my card.** Open *Profiles → Renderer (API)* and choose **DirectX 12**, then *Apply*. Nothing else changes.

**After switching to DirectX 12 the first minute is slow (~35 FPS).** That's shader compilation; after ~30 s it reaches ~52 FPS on the RX 580 (see the table above). It is not caused by the profile.

**Benchmarks say PresentMon not found.** Install it: `winget install Intel.PresentMon.Console` (or from the PresentMon releases page). Without it the rest of the app works fine.

**Auto-selection picked a wrong profile for my GPU.** Use the *pick-by-benchmark wizard*, choose the profile manually, and send me the hardware report (*Settings → Save hardware report*) so the GPU table can be improved.

**Is my config safe?** Every apply makes a timestamped byte-exact backup in `%LOCALAPPDATA%\PoE2Optimizer\poe2opt-backups\`. *Backups → Restore*, or `python src/poe2opt.py rollback`.

---

## ❤ Support the author

PoE 2 Optimizer is free and open source (MIT). If it made your game smoother, you can say thanks here — it is **voluntary**, unlocks nothing and changes nothing in the app:

<div align="center">

[![Donate on donatex.gg](https://img.shields.io/badge/❤_Donate-donatex.gg/donate/kailonely-e63946?style=for-the-badge)](https://donatex.gg/donate/kailonely)

**→ https://donatex.gg/donate/kailonely ←**

</div>

---

## 📄 License & credits

* Code and data: **MIT** — see [`LICENSE`](LICENSE). © 2026 Kailonely.
* Fonts: **Cormorant Garamond** (© Christian Thalmann / Catharsis Fonts) and **PT Sans** (© ParaType) — SIL Open Font License 1.1
  (texts in `src/assets/fonts/licenses/`). Fonts are loaded into the app's memory and are not installed into the system.
* Path of Exile 2 is a trademark of Grinding Gear Games. This project is unofficial and not affiliated with GGG.
* The PoE2-style icon in the app is original artwork generated for this project (`src/assets/`).
