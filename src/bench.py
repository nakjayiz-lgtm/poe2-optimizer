#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bench.py — замер FPS процесса через Intel PresentMon и запись в fps_results.md.
Использование:  python bench.py [--process PathOfExileSteam.exe] [--seconds 20] [--tag baseline]
Только чтение ETW-счётчиков кадров (PresentMon), игру не трогает. ToS-safe.
"""
import argparse
import datetime
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import poe2opt as core          # noqa: E402
from poe2opt_gui import App     # noqa: E402  (используем только статический парсер и поиск PresentMon)

FPS_RESULTS = os.path.join(HERE, "fps_results.md")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--process", default="PathOfExileSteam.exe")
    ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("--tag", default="")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    pm = App.find_presentmon()
    if not pm:
        print("PresentMon не найден (winget install --id Intel.PresentMon.Console)")
        return 2
    tmp = tempfile.mkdtemp(prefix="poe2fps_")
    csv_path = os.path.join(tmp, "presentmon.csv")
    cmd = [pm, "--process_name", a.process, "--output_file", csv_path, "--timed", str(a.seconds),
           "--no_console_stats", "--v1_metrics", "--terminate_after_timed", "--stop_existing_session"]
    p = subprocess.run(cmd, capture_output=True, timeout=a.seconds + 60)
    stats, err = App._parse_presentmon(csv_path)
    if err:
        print("ОШИБКА:", err)
        print("presentmon rc:", p.returncode)
        out = (p.stdout or b"") + (p.stderr or b"")
        try:
            print(out.decode("utf-8")[:800])
        except Exception:  # noqa: BLE001
            print(out.decode("cp866", "replace")[:800])
        return 1
    snap = core.current_snapshot()
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tag = f"[{a.tag}] " if a.tag else ""
    load = ""
    if stats.get("gpu_ms") is not None:
        load += f"  GPU-время кадра (ср.): {stats['gpu_ms']:.1f} мс"
    if stats.get("cpu_ms") is not None:
        load += f" · CPU (Present, ср.): {stats['cpu_ms']:.2f} мс"
    load = (load + "\n") if load else ""
    text = (f"{tag}Замер от {ts} · процесс {a.process} · окно {a.seconds} с\n"
            f"  Средний FPS: {stats['avg_fps']:.1f}\n"
            f"  1% low:      {stats['low1']:.1f} FPS (худшие 1% кадров)\n"
            f"  Худший кадр: {stats['worst_ms']:.1f} мс · медианный кадр: {stats['median_ms']:.2f} мс\n"
            f"{load}"
            f"  Кадров: {stats['frames']} за {stats['duration']:.1f} с\n"
            f"  Настройки: {', '.join(f'{k}={v}' for k, v in snap.items())}\n")
    print(text)
    if not a.no_save:
        new = not os.path.exists(FPS_RESULTS)
        with open(FPS_RESULTS, "a", encoding="utf-8", newline="\n") as f:
            if new:
                f.write("# fps_results — замеры FPS (Intel PresentMon, ToS-safe)\n\n")
                f.write("Средний FPS и 1% low по кадрам, представленным в DWM. Замеры снимайте в одинаковой сцене.\n\n")
            f.write("```\n" + text + "```\n\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
