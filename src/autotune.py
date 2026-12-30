#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
autotune.py — подбор профиля по реальным замерам (пошаговый мастер).

Настройки PoE2 читаются только при запуске игры, поэтому автоподбор с замерами идёт шагами:
  1. кандидаты (2–3 профиля: рекомендованный + остальные; «Качество» — только если GPU тянет);
  2. для каждого: применить профиль → перезапустить игру → замерить PresentMon (15 с) → записать результат;
  3. в конце выбирается лучший по среднему FPS (при равенстве — по 1% low) и применяется.

Состояние хранится в DATA_DIR/autotune.json, так что мастер можно закрыть и продолжить позже.
Модуль без tkinter — логика тестируется в selftest.
"""
import json
import os

import poe2opt as core

STATE_NAME = "autotune.json"
DEFAULT_SECONDS = 15


def state_path():
    return os.path.join(core.DATA_DIR, STATE_NAME)


def default_candidates(hw=None, lang="ru"):
    """Кандидаты для подбора: рекомендованный профиль первым, затем остальные.

    «Качество» добавляется, только если оно рекомендовано, класс GPU «strong» или VRAM >= 12 ГБ
    (на слабых/средних картах это заведомо проигрышный шаг). Для слабого железа — 2 кандидата.
    """
    import hwdetect
    hw = hw or {}
    try:
        rec, _reason, _rid = hwdetect.recommend_profile(hw, lang)
        tier, _t = hwdetect.gpu_tier(hw)
    except Exception:  # noqa: BLE001
        rec, tier = "balanced", None
    vram = ((hw.get("gpu") or {}).get("vram_mb") or 0)
    order = [rec] + [p for p in ("performance", "balanced", "quality") if p != rec]
    out = []
    for p in order:
        if p not in core.PRESETS:
            continue
        if p == "quality" and rec != "quality" and not (tier == "strong" or (vram and vram >= 12288 and tier != "weak")):
            continue
        out.append({"profile": p, "clarity": "balanced"})
    if len(out) < 2:
        for p in ("performance", "balanced"):
            c = {"profile": p, "clarity": "balanced"}
            if c not in out:
                out.append(c)
    return out


def candidate_title(cand, lang="ru"):
    """Человеческое имя кандидата: «Макс. FPS» (чёткость «Баланс» — по умолчанию и не дописывается,
    чтобы «Баланс»-профиль не превращался в «Баланс · Баланс»)."""
    prof = core.PROFILES_DATA["profiles"].get(cand.get("profile"), {})
    pt = prof.get("title", {}).get(lang, cand.get("profile", "?"))
    cl_key = cand.get("clarity") or ""
    if cl_key and cl_key != "balanced" and cl_key in core.CLARITY_PRESETS:
        cl = core.CLARITY_PRESETS[cl_key].get("title", {}).get(lang, "")
        return f"{pt} · {cl}" if cl else pt
    return pt


class AutoTune:
    """Состояние мастера «подбор по замерам»."""

    def __init__(self, data):
        self.data = data

    # -------- создание/загрузка
    @classmethod
    def new(cls, candidates, seconds=DEFAULT_SECONDS, start_backup=None, config_path=None):
        return cls({
            "version": 1,
            "created": core.now(),
            "seconds": int(seconds),
            "candidates": [dict(c) for c in candidates],
            "index": 0,
            "results": [],
            "done": False,
            "start_backup": start_backup,
            "config_path": config_path or core.CONFIG_PATH,
        })

    def save(self, path=None):
        p = path or state_path()
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
        return p

    @classmethod
    def load(cls, path=None):
        p = path or state_path()
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return None
        if not isinstance(d, dict) or not d.get("candidates"):
            return None
        d.setdefault("index", 0)
        d.setdefault("results", [])
        d.setdefault("seconds", DEFAULT_SECONDS)
        d.setdefault("done", False)
        return cls(d)

    @staticmethod
    def delete(path=None):
        try:
            os.remove(path or state_path())
        except OSError:
            pass

    # -------- доступ
    @property
    def candidates(self):
        return self.data["candidates"]

    @property
    def index(self):
        return self.data["index"]

    @property
    def results(self):
        return self.data["results"]

    @property
    def seconds(self):
        return int(self.data.get("seconds") or DEFAULT_SECONDS)

    @property
    def done(self):
        return bool(self.data.get("done"))

    @property
    def start_backup(self):
        return self.data.get("start_backup")

    def current(self):
        i = self.data["index"]
        c = self.candidates
        return c[i] if 0 <= i < len(c) else None

    def current_measured(self):
        return any(r.get("index") == self.data["index"] for r in self.data["results"])

    def result_for(self, i):
        return next((r for r in self.data["results"] if r.get("index") == i), None)

    def status(self, i):
        """current | measured | pending."""
        if self.result_for(i):
            return "measured"
        if i == self.data["index"] and not self.done:
            return "current"
        return "pending"

    # -------- изменения
    def record(self, stats):
        """Записать результат замера для текущего кандидата (повторный замер заменяет прежний)."""
        cur = self.current()
        if cur is None:
            return None
        r = {
            "index": self.data["index"],
            "profile": cur["profile"],
            "clarity": cur.get("clarity"),
            "when": core.now(),
            "avg_fps": float(stats["avg_fps"]),
            "low1": float(stats.get("low1") or 0),
            "gpu_ms": (float(stats["gpu_ms"]) if stats.get("gpu_ms") is not None else None),
            "frames": stats.get("frames"),
        }
        self.data["results"] = [x for x in self.data["results"] if x.get("index") != self.data["index"]] + [r]
        self.data["results"].sort(key=lambda x: x.get("index", 0))
        return r

    def advance(self):
        """Перейти к следующему кандидату. -> True, если перешли."""
        if self.data["index"] + 1 < len(self.candidates):
            self.data["index"] += 1
            return True
        return False

    def all_measured(self):
        return all(self.result_for(i) is not None for i in range(len(self.candidates)))

    def best(self):
        """Лучший результат: максимум среднего FPS, при равенстве — 1% low."""
        rs = [r for r in self.data["results"] if 0 <= r.get("index", -1) < len(self.candidates)]
        if not rs:
            return None
        return sorted(rs, key=lambda r: (-r["avg_fps"], -r.get("low1", 0)))[0]

    def finish(self):
        self.data["done"] = True

    def best_candidate(self):
        b = self.best()
        if not b:
            return None
        return next((dict(c) for c in self.candidates if c["profile"] == b["profile"] and c.get("clarity") == b.get("clarity")), None)


def summary_rows(at, lang="ru"):
    """Строки для таблицы/диалога: [(№, название, статус, avg_fps, low1, gpu_ms, индекс_лучшего)]."""
    best = at.best() if at.all_measured() else None
    best_i = best.get("index") if best else None
    rows = []
    for i, c in enumerate(at.candidates):
        r = at.result_for(i)
        rows.append({
            "index": i,
            "title": candidate_title(c, lang),
            "status": at.status(i),
            "avg_fps": r["avg_fps"] if r else None,
            "low1": r["low1"] if r else None,
            "gpu_ms": r.get("gpu_ms") if r else None,
            "best": i == best_i,
        })
    return rows
