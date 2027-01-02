#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
selftest.py — автотест poe2opt (CLI + GUI) на ВРЕМЕННОЙ копии конфига.
Реальный конфиг игры не изменяется: все пути подменяются через переменные окружения.
Запуск:  python selftest.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REAL_CONFIG = os.environ.get(
    "POE2OPT_REAL_CONFIG",
    os.path.join(os.path.expanduser("~"), "Documents", "My Games", "Path of Exile 2", "poe2_production_Config.ini"),
)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    if not os.path.exists(REAL_CONFIG):
        print("selftest: реальный конфиг не найден:", REAL_CONFIG)
        return 2
    tmp = tempfile.mkdtemp(prefix="poe2opt_selftest_")
    cfg = os.path.join(tmp, "poe2_production_Config.ini")
    os.environ.update({
        "POE2OPT_CONFIG": cfg,
        "POE2OPT_BACKUP_DIR": os.path.join(tmp, "backups"),
        "POE2OPT_STATE": os.path.join(tmp, "state.txt"),
        "POE2OPT_LOG": os.path.join(tmp, "log.md"),
        "POE2OPT_DATA_DIR": os.path.join(tmp, "data"),
        "POE2OPT_USER_SETTINGS": os.path.join(tmp, "data", "user_settings.json"),
    })
    sys.path.insert(0, HERE)
    import poe2opt as core  # пути уже подменены env-переменными
    print(f"selftest: временная копия {cfg}")

    # Приводим копию к «дооптимизационному» состоянию, чтобы тест не зависел
    # от того, какой пресет сейчас применён в реальном конфиге.
    baseline = [
        ("DISPLAY", "renderer_type", "DirectX12"),
        ("DISPLAY", "texture_quality", "Medium"), ("DISPLAY", "shadow_type", "High"),
        ("DISPLAY", "light_quality", "1"), ("DISPLAY", "water_detail", "1"),
        ("DISPLAY", "global_illumination_detail", "1"), ("DISPLAY", "texture_filtering", "1"),
        ("DISPLAY", "screenspace_effects_resolution", "1"), ("DISPLAY", "bloom_strength", "0.25"),
        ("DISPLAY", "use_dynamic_resolution", "false"), ("DISPLAY", "dynamic_resolution_fps", "72"),
        ("DISPLAY", "vsync_mode", "Locked"), ("DISPLAY", "framerate_limit", "60"),
        ("DISPLAY", "framerate_limit_enabled", "true"), ("SOUND", "reverb_enabled2", "true"),
        ("GENERAL", "engine_multithreading_mode", "disabled"),
    ]
    lines = core.read_lines(REAL_CONFIG)
    new_lines, _, missing = core.apply_changes(lines, baseline)
    with open(cfg, "wb") as f:
        f.write(b"\xef\xbb\xbf" + "".join(new_lines).encode("utf-8"))
    orig_hash = sha(cfg)
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    ok = True

    # ---------- GUI selftest
    print("\n=== GUI --selftest ===")
    p = subprocess.run([sys.executable, os.path.join(HERE, "poe2opt_gui.py"), "--selftest"],
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    if p.stderr.strip():
        print("STDERR:", p.stderr.strip()[-2000:])
    gui_ok = p.returncode == 0 and "SELFTEST OK" in p.stdout
    print("GUI selftest:", "OK" if gui_ok else "FAIL")
    ok &= gui_ok

    # ---------- CLI-прогон на свежей копии (в том же дооптимизационном состоянии)
    print("\n=== CLI ===")
    with open(cfg, "wb") as f:
        f.write(b"\xef\xbb\xbf" + "".join(new_lines).encode("utf-8"))
    orig_hash = sha(cfg)
    if os.path.exists(env["POE2OPT_STATE"]):
        os.remove(env["POE2OPT_STATE"])
    if os.path.exists(env["POE2OPT_LOG"]):
        os.remove(env["POE2OPT_LOG"])

    def cli(*args):
        r = subprocess.run([sys.executable, os.path.join(HERE, "poe2opt.py"), *args],
                           env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    steps = []

    def step(name, args, expect_rc=0, must_contain=None):
        nonlocal ok
        rc, out = cli(*args)
        good = (rc == expect_rc) and (must_contain is None or must_contain in out)
        steps.append((name, good, rc))
        print(f"  [{'OK' if good else 'FAIL'}] {name} (rc={rc})")
        if not good:
            print("    " + out.strip().replace("\n", "\n    ")[:1500])
        ok &= good
        return out

    step("list", ["list"], 0, "performance")
    step("apply performance --dry-run", ["apply", "performance", "--dry-run"], 0, "DRY-RUN")
    h_dry = sha(cfg)
    step("apply performance", ["apply", "performance"], 0, "Применено")
    h_applied = sha(cfg)
    step("apply performance (повтор → нечего менять)", ["apply", "performance"], 0, "Нечего менять")
    step("verify", ["verify"], 0, "VERIFY: OK")
    step("status", ["status"], 0, "framerate_limit")
    step("rollback", ["rollback"], 0, "совпадает с бэкапом: True")
    h_rolled = sha(cfg)
    print(f"  dry-run не изменил файл: {h_dry == orig_hash}")
    print(f"  apply изменил файл:      {h_applied != orig_hash}")
    print(f"  rollback байт-в-байт:    {h_rolled == orig_hash}")
    ok &= (h_dry == orig_hash) and (h_applied != orig_hash) and (h_rolled == orig_hash)

    # ---------- рендерер в профиле + отчёт о железе
    step("apply performance --clarity sharp --renderer Vulkan",
         ["apply", "performance", "--clarity", "sharp", "--renderer", "Vulkan"], 0,
         "renderer_type: DirectX12 -> Vulkan")
    out = cli("status")[1]
    print(f"  renderer после apply:    {'Vulkan' if 'renderer_type = Vulkan' in out else 'НЕ Vulkan'}")
    ok &= "renderer_type = Vulkan" in out
    step("verify (Vulkan)", ["verify"], 0, "VERIFY: OK")
    step("rollback к состоянию до Vulkan", ["rollback"], 0, "совпадает с бэкапом: True")
    h_rolled2 = sha(cfg)
    print(f"  rollback после Vulkan:   {h_rolled2 == orig_hash}")
    ok &= h_rolled2 == orig_hash
    step("apply auto --renderer auto --dry-run", ["apply", "auto", "--renderer", "auto", "--dry-run"], 0,
         "Рендерер (авто)")
    ok &= sha(cfg) == orig_hash
    step("hw --save (отчёт о железе)", ["hw", "--save"], 0, "Рекомендация рендерера")
    rep = os.path.join(env["POE2OPT_DATA_DIR"], "hw_report.txt")
    rep_ok = os.path.exists(rep) and "Рекомендация профиля" in open(rep, encoding="utf-8").read()
    print(f"  hw_report.txt сохранён:  {rep_ok}")
    ok &= rep_ok

    # ---------- проверка запуска игры + авто-откат при раннем крахе (фейковые пробы)
    lv_ok = True
    try:
        bk_lv = os.path.join(tmp, "lv_backup.ini")
        good_lv = b"[DISPLAY]\nrenderer_type=DirectX12\n"
        with open(bk_lv, "wb") as f:
            f.write(good_lv)

        def break_cfg():
            with open(cfg, "wb") as f:
                f.write(b"BROKEN\n")

        seq = {"i": 0}
        def alive_crash():
            seq["i"] += 1
            return [False, True, False][min(seq["i"] - 1, 2)]

        break_cfg()
        rc = core.launch_and_verify(exe="x.exe", timeout=3, stable=0.5, poll=0.05,
                                    starter=lambda e: None, alive=alive_crash,
                                    window=lambda: None, backup_path=bk_lv, do_log=False)
        assert rc["status"] == "crashed" and rc["rolled_back"] is True, rc
        assert open(cfg, "rb").read() == good_lv

        n = {"i": 0}
        def alive_ok():
            n["i"] += 1
            return n["i"] > 1

        rok = core.launch_and_verify(exe="x.exe", timeout=3, stable=0.3, poll=0.05,
                                     starter=lambda e: None, alive=alive_ok,
                                     window=lambda: True, backup_path=bk_lv, do_log=False)
        assert rok["status"] == "ok" and rok["ok"] is True, rok

        break_cfg()
        rn = core.launch_and_verify(exe="x.exe", timeout=0.3, stable=1, poll=0.05,
                                    starter=lambda e: None, alive=lambda: False,
                                    window=lambda: None, backup_path=bk_lv, do_log=False)
        assert rn["status"] == "no_process" and rn["rolled_back"] is True, rn
        assert open(cfg, "rb").read() == good_lv
        print("  [OK] launch_verify crash/ok/no_process + auto-rollback")
    except Exception as e:  # noqa: BLE001
        lv_ok = False
        print("  [FAIL] launch_verify:", repr(e))
    ok &= lv_ok

    if not ok:
        print("\nSELFTEST FAIL")
        return 1
    print("\nSELFTEST OK — CLI и GUI работают, откат байт-в-байт, реальный конфиг не тронут.")
    print("tmp:", tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
