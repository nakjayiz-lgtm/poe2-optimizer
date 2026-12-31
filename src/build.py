#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py — воспроизводимая сборка PoE 2 Optimizer.

  python build.py            # собрать dist/PoE2Optimizer.exe + релизный zip
  python build.py --no-zip   # только exe
  python build.py --clean    # удалить build/ и dist/ и выйти

Что делает:
  1. Генерирует файл версии Windows (build/version_info.txt) из poe2opt.APP_VERSION.
  2. Запускает PyInstaller: --windowed --onefile (без консоли), иконка assets/icon.ico,
     внутрь упаковываются data/*.json, assets/ (иконка, шрифты), README, LICENSE, пример fps_results.md.
  3. Собирает релиз: dist/PoE2Optimizer-<ver>-win64/ (exe + README + LICENSE + presets + шрифты лицензии)
     и архив dist/PoE2Optimizer-<ver>-win64.zip.

Требования: Python 3.10+ x64, Windows, `pip install pyinstaller` (>= 6).
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
import poe2opt as core  # noqa: E402

NAME = core.APP_NAME                # PoE2Optimizer
VERSION = core.APP_VERSION          # 4.5.0
VERSION_TUPLE = tuple(int(x) for x in (VERSION.split(".") + ["0", "0", "0", "0"])[:4])
BUILD_DIR = os.path.join(HERE, "build")
DIST_DIR = os.path.join(HERE, "dist")
ENTRY = os.path.join(HERE, "poe2opt_gui.py")
ICON = os.path.join(HERE, "assets", "icon.ico")
RELEASE_DIR = os.path.join(DIST_DIR, f"{NAME}-{VERSION}-win64")
ZIP_PATH = os.path.join(DIST_DIR, f"{NAME}-{VERSION}-win64.zip")


def version_info_text():
    v = VERSION_TUPLE
    ver = ".".join(str(x) for x in v)
    return f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={v},
    prodvers={v},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', 'Kailonely'),
        StringStruct('FileDescription', 'PoE 2 Optimizer - safe Path of Exile 2 settings optimizer'),
        StringStruct('FileVersion', '{ver}'),
        StringStruct('InternalName', '{NAME}'),
        StringStruct('LegalCopyright', 'Copyright (c) 2026 Kailonely. MIT License'),
        StringStruct('OriginalFilename', '{NAME}.exe'),
        StringStruct('ProductName', 'PoE 2 Optimizer'),
        StringStruct('ProductVersion', '{ver}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def run(cmd, **kw):
    print(">>", " ".join(cmd))
    return subprocess.run(cmd, **kw)


def pyinstaller_cmd():
    sep = ";" if os.name == "nt" else ":"
    add = [
        (os.path.join("data", "settings.json"), "data"),
        (os.path.join("data", "profiles.json"), "data"),
        (os.path.join("assets", "icon.png"), "assets"),
        (os.path.join("assets", "icon.ico"), "assets"),
        (os.path.join("assets", "fonts"), os.path.join("assets", "fonts")),
        ("README.md", "."),
        ("LICENSE", "."),
        ("fps_results.md", "."),
    ]
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed", "--onefile",
        "--name", NAME,
        "--icon", ICON,
        "--version-file", os.path.join(BUILD_DIR, "version_info.txt"),
        "--distpath", DIST_DIR,
        "--workpath", os.path.join(BUILD_DIR, "pyinstaller"),
        "--specpath", BUILD_DIR,
        "--hidden-import", "hwdetect",
        "--hidden-import", "autotune",
        "--hidden-import", "tweaks",
        "--hidden-import", "overlay",
        "--hidden-import", "poe2ui",
        "--hidden-import", "psutil",
        "--hidden-import", "winsound",
    ]
    for src, dst in add:
        cmd += ["--add-data", f"{os.path.join(HERE, src)}{sep}{dst}"]
    for mod in ("numpy", "pandas", "matplotlib", "PIL", "scipy", "pytest", "setuptools", "pip",
                "tkinter.test", "test", "unittest", "pydoc", "doctest", "lib2to3", "xmlrpc",
                "sqlite3", "distutils", "email", "http", "urllib.request", "multiprocessing",
                "asyncio", "concurrent", "curses", "turtle"):
        cmd += ["--exclude-module", mod]
    cmd.append(ENTRY)
    return cmd


def make_release(exe_path):
    print(">> release folder:", RELEASE_DIR)
    if os.path.isdir(RELEASE_DIR):
        shutil.rmtree(RELEASE_DIR)
    os.makedirs(os.path.join(RELEASE_DIR, "presets"), exist_ok=True)
    os.makedirs(os.path.join(RELEASE_DIR, "licenses"), exist_ok=True)
    shutil.copy2(exe_path, os.path.join(RELEASE_DIR, f"{NAME}.exe"))
    for fn in ("README.md", "LICENSE"):
        shutil.copy2(os.path.join(HERE, fn), os.path.join(RELEASE_DIR, fn))
    for fn in ("profiles.json", "settings.json"):
        shutil.copy2(os.path.join(HERE, "data", fn), os.path.join(RELEASE_DIR, "presets", fn))
    fdir = os.path.join(HERE, "assets", "fonts")
    lic = os.path.join(fdir, "licenses")
    if os.path.isdir(lic):
        for fn in os.listdir(lic):
            shutil.copy2(os.path.join(lic, fn), os.path.join(RELEASE_DIR, "licenses", fn))
    for fn in ("SOURCES.txt", "FAMILIES.txt"):
        p = os.path.join(fdir, fn)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(RELEASE_DIR, "licenses", "fonts-" + fn))
    shutil.copy2(os.path.join(HERE, "assets", "icon.png"), os.path.join(RELEASE_DIR, "icon.png"))
    shutil.copy2(os.path.join(HERE, "fps_results.md"), os.path.join(RELEASE_DIR, "fps_results_example.md"))
    if os.path.exists(ZIP_PATH):
        os.remove(ZIP_PATH)
    print(">> zip:", ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, _dirs, files in os.walk(RELEASE_DIR):
            for fn in sorted(files):
                full = os.path.join(root, fn)
                z.write(full, os.path.join(os.path.basename(RELEASE_DIR), os.path.relpath(full, RELEASE_DIR)))
    return ZIP_PATH


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--clean", action="store_true")
    a = ap.parse_args()
    if a.clean:
        for d in (BUILD_DIR, DIST_DIR):
            shutil.rmtree(d, ignore_errors=True)
            print("removed", d)
        return 0
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller не установлен: pip install pyinstaller")
        return 2
    if not os.path.exists(ICON):
        print("Нет иконки:", ICON, "— сгенерируйте: python assets/make_icon.py")
        return 2
    os.makedirs(BUILD_DIR, exist_ok=True)
    os.makedirs(DIST_DIR, exist_ok=True)
    vf = os.path.join(BUILD_DIR, "version_info.txt")
    with open(vf, "w", encoding="utf-8", newline="\n") as f:
        f.write(version_info_text())
    r = run(pyinstaller_cmd())
    if r.returncode != 0:
        print("PyInstaller завершился с ошибкой:", r.returncode)
        return r.returncode
    exe = os.path.join(DIST_DIR, NAME + ".exe")
    if not os.path.exists(exe):
        print("exe не найден:", exe)
        return 1
    print(f">> OK: {exe} ({os.path.getsize(exe) / 1048576:.1f} MB)")
    if not a.no_zip:
        zp = make_release(exe)
        print(f">> OK: {zp} ({os.path.getsize(zp) / 1048576:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
