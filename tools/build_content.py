"""Merge authored content fragments and generate the mock library.

Run: .venv/Scripts/python.exe tools/build_content.py
"""
from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "content" / "src"
CONTENT = ROOT / "content"

SAT_FRAGMENTS = ["sat_math_a.json", "sat_math_b.json", "sat_math_c.json",
                 "sat_rw_a.json", "sat_rw_b.json", "sat_rw_c.json"]
IELTS_FRAGMENTS = ["ielts_lr_a.json", "ielts_lr_b.json", "ielts_ws_a.json", "ielts_ws_b.json"]

SKILL_ALIASES = {
    "sat-linear": "sat-linear-equations",
    "sat-linear-functions": "sat-functions",
    "sat-mainidea": "sat-main-idea",
    "sat-vocab": "sat-words",
}

SKILL_META_FALLBACK = {
    "sat-main-idea": {"name": "Asosiy fikr", "section": "rw"},
    "sat-evidence": {"name": "Dalil bilan ishlash", "section": "rw"},
    "sat-grammar": {"name": "Grammatika", "section": "rw"},
    "sat-transitions": {"name": "O'tish so'zlari", "section": "rw"},
    "ielts-listening": {"name": "Listening", "section": "listening"},
    "ielts-reading": {"name": "Reading", "section": "reading"},
    "ielts-tfng": {"name": "True / False / Not Given", "section": "reading"},
    "ielts-headings": {"name": "Matching headings", "section": "reading"},
    "ielts-task1": {"name": "Writing Task 1", "section": "writing"},
    "ielts-task2": {"name": "Writing Task 2", "section": "writing"},
    "ielts-speaking": {"name": "Speaking", "section": "speaking"},
}


def read(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write(path: Path, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def alias(skill: str) -> str:
    return SKILL_ALIASES.get(skill, skill)


def auto_video(course: str, lesson: dict) -> dict:
    if lesson.get("video"):
        return lesson["video"]
    brand = "Khan Academy" if course == "sat" else "IELTS"
    return {
        "title": f"{brand}: {lesson.get('title', '')}",
        "query": f"{brand} {lesson.get('title', '')} {'SAT lesson' if course == 'sat' else 'IELTS lesson'}",
    }


def auto_visual(lesson: dict) -> dict | None:
    if lesson.get("visual"):
        return lesson["visual"]
    steps = []
    for block in lesson.get("explain", []):
        text = (block.get("text") or "").strip()
        if len(text) < 60:
            continue
        steps.append({"label": f"{len(steps) + 1}-qadam", "text": text})
        if len(steps) == 4:
            break
    if len(steps) < 3:
        return None
    return {"type": "steps", "title": "Qadam-baqadam tushuntirish", "steps": steps}


EXTRA_SKILLS = {
    "sat": {
        # legacy ids kept so older saved results still show human names
        "sat-mainidea": {"name": "Asosiy fikr", "section": "rw"},
        "sat-vocab": {"name": "Kontekstdagi so'z", "section": "rw"},
    },
}

LEGACY_DROP = {
    "ielts_lessons.json": {"ielts-listening-1", "ielts-listening-2", "ielts-reading-1", "ielts-reading-2"},
}


def merge_lessons(filename: str, fragment_names: list[str], course: str) -> dict:
    base = read(CONTENT / filename)
    by_id = {l["id"]: l for l in base.get("lessons", [])}
    for drop in LEGACY_DROP.get(filename, ()):
        by_id.pop(drop, None)
    for name in fragment_names:
        path = SRC / name
        if not path.exists():
            continue
        for lesson in read(path).get("lessons", []):
            by_id[lesson["id"]] = lesson

    lessons = sorted(by_id.values(), key=lambda l: (l.get("stage", 1), l.get("order", 0), l["id"]))
    counters: dict[int, int] = {}
    for lesson in lessons:
        stage = int(lesson.get("stage", 1))
        counters[stage] = counters.get(stage, 0) + 1
        lesson["order"] = counters[stage]
        lesson["course"] = course
        lesson["skill"] = alias(lesson.get("skill", ""))
        lesson["video"] = auto_video(course, lesson)
        visual = auto_visual(lesson)
        if visual:
            lesson["visual"] = visual

    base["lessons"] = lessons

    skills = base.get("skills") or {}
    for lesson in lessons:
        sid = lesson.get("skill")
        if sid and sid not in skills:
            skills[sid] = {
                "name": lesson.get("skillName") or SKILL_META_FALLBACK.get(sid, {}).get("name", sid),
                "section": lesson.get("section", SKILL_META_FALLBACK.get(sid, {}).get("section", "")),
                "advice": lesson.get("skillAdvice", ""),
            }
    for sid, meta in SKILL_META_FALLBACK.items():
        if sid not in skills and any(l.get("skill") == sid for l in lessons):
            skills[sid] = {**meta, "advice": ""}
    for sid, meta in EXTRA_SKILLS.get(course, {}).items():
        skills.setdefault(sid, {**meta, "advice": ""})
    base["skills"] = skills
    return base


# --------------------------------------------------------------------------
# SAT math question generator
# --------------------------------------------------------------------------

SKILLS = {
    "lin": "sat-linear-equations",
    "pct": "sat-percent-ratio",
    "fun": "sat-functions",
    "sys": "sat-systems",
    "quad": "sat-quadratics",
    "geo": "sat-geometry",
    "stat": "sat-stats",
}


def make_opts(rng: random.Random, correct, distractors):
    correct = str(correct)
    vals = [correct]
    for d in distractors:
        s = str(d)
        if s not in vals:
            vals.append(s)
        if len(vals) == 4:
            break
    guard = 0
    while len(vals) < 4 and guard < 10:
        guard += 1
        try:
            n = int(correct) + 3 * len(vals) + 1
        except ValueError:
            n = f"{correct} + {len(vals)}"
        if str(n) not in vals:
            vals.append(str(n))
    rng.shuffle(vals)
    return vals, vals.index(correct)


def q_linear(rng):
    a, x, b = rng.randint(2, 9), rng.randint(2, 12), rng.randint(3, 20)
    c = a * x + b
    opts, ans = make_opts(rng, x, [x + 1, x - 2, b, c - a * x + 1])
    return {
        "prompt": f"If {a}x + {b} = {c}, what is the value of x?",
        "options": opts, "answer": ans, "skill": SKILLS["lin"],
        "explain": f"Avval {b} ni o'ng tomonga o'tkazamiz: {a}x = {c} − {b} = {c - b}. "
                   f"Keyin ikkala tomonni {a} ga bo'lamiz: x = {(c - b)}/{a} = {x}. "
                   f"Tekshirish: {a}·{x} + {b} = {c} ✓.",
    }


def q_system(rng):
    x, y = rng.randint(2, 10), rng.randint(1, 9)
    if x == y:
        y += 1
    s, d = x + y, x - y
    opts, ans = make_opts(rng, x, [y, s, d, x + 1])
    return {
        "prompt": f"x + y = {s} and x − y = {d}. What is the value of x?",
        "options": opts, "answer": ans, "skill": SKILLS["sys"],
        "explain": f"Ikkala tenglamani qo'shamiz: (x + y) + (x − y) = {s} + {d} → 2x = {s + d} → x = {x}. "
                   f"Tekshirish: y = {y}, {x} + {y} = {s} ✓.",
    }


def q_percent(rng):
    price = rng.choice([40, 60, 80, 100, 120, 150, 200, 250])
    pct = rng.choice([10, 15, 20, 25, 30, 40])
    disc = price * pct // 100
    final = price - disc
    opts, ans = make_opts(rng, f"${final}", [f"${price - pct}", f"${price + disc}", f"${disc}", f"${final + 10}"])
    return {
        "prompt": f"A jacket costs ${price}. During a sale the price drops by {pct}%. What is the sale price?",
        "options": opts, "answer": ans, "skill": SKILLS["pct"],
        "explain": f"Chegirma: {pct}% × ${price} = ${disc}. Sale narxi: ${price} − ${disc} = ${final}. "
                   f"Tezroq usul: ${price} × {100 - pct}/100 = ${final}.",
    }


def q_ratio(rng):
    a, b = rng.choice([(2, 3), (3, 4), (4, 5), (5, 7), (3, 5)])
    k = rng.randint(2, 9)
    sugar = b * k
    flour = a * k
    opts, ans = make_opts(rng, flour, [sugar, flour + a, sugar - b, flour + k])
    return {
        "prompt": f"A recipe mixes flour and sugar in the ratio {a}:{b}. If {sugar} grams of sugar are used, "
                  f"how many grams of flour are needed?",
        "options": opts, "answer": ans, "skill": SKILLS["pct"],
        "explain": f"{b} birlik shakar uchun {a} birlik un kerak. {sugar} ÷ {b} = {k}, demak un = {a} × {k} = {flour} gramm.",
    }


def q_slope(rng):
    x1, m = rng.randint(-4, 3), rng.choice([-3, -2, -1, 1, 2, 3, 4])
    y1, dx = rng.randint(-5, 6), rng.randint(1, 4)
    x2, y2 = x1 + dx, y1 + m * dx
    opts, ans = make_opts(rng, m, [-m, m + 1, dx, y2 - y1])
    return {
        "prompt": f"A line passes through ({x1}, {y1}) and ({x2}, {y2}). What is its slope?",
        "options": opts, "answer": ans, "skill": SKILLS["fun"],
        "explain": f"Slope = (y₂ − y₁)/(x₂ − x₁) = ({y2} − {y1})/({x2} − {x1}) = {y2 - y1}/{dx} = {m}.",
    }


def q_eval(rng):
    a, b, c = rng.randint(1, 3), rng.randint(-5, 5), rng.randint(-6, 6)
    v = rng.randint(2, 5)
    val = a * v * v + b * v + c
    opts, ans = make_opts(rng, val, [val + a, val - b, a * v + b + c, val + 2])
    return {
        "prompt": f"If f(x) = {a}x² {'+' if b >= 0 else '−'} {abs(b)}x {'+' if c >= 0 else '−'} {abs(c)}, "
                  f"what is f({v})?",
        "options": opts, "answer": ans, "skill": SKILLS["quad"],
        "explain": f"f({v}) = {a}·{v}² {'+' if b >= 0 else '−'} {abs(b)}·{v} {'+' if c >= 0 else '−'} {abs(c)} "
                   f"= {a * v * v} {'+' if b * v >= 0 else '−'} {abs(b * v)} {'+' if c >= 0 else '−'} {abs(c)} = {val}.",
    }


def q_exponent(rng):
    k, j = rng.randint(3, 8), rng.randint(2, 6)
    opts, ans = make_opts(rng, k + j, [k * j, k - j, k + j + 1, j])
    return {
        "prompt": f"2^{k} · 2^{j} = 2^n. What is the value of n?",
        "options": opts, "answer": ans, "skill": SKILLS["quad"],
        "explain": f"Bir xil asosli darajalarni ko'paytirganda darajalar qo'shiladi: {k} + {j} = {k + j}, demak n = {k + j}.",
    }


def q_mean(rng):
    base = rng.randint(5, 20)
    nums = [base, base + 2, base + 4, base + 6]
    rng.shuffle(nums)
    mean = sum(nums) // 4
    opts, ans = make_opts(rng, mean, [mean + 1, mean - 1, nums[0], sum(nums)])
    return {
        "prompt": f"What is the mean of the numbers {', '.join(map(str, nums))}?",
        "options": opts, "answer": ans, "skill": SKILLS["stat"],
        "explain": f"Yig'indi = {sum(nums)}, sonlar soni = 4, mean = {sum(nums)}/4 = {mean}.",
    }


def q_probability(rng):
    red, blue = rng.randint(2, 6), rng.randint(2, 6)
    total = red + blue
    opts, ans = make_opts(rng, f"{red}/{total}", [f"{blue}/{total}", f"{red}/{blue}", f"{total}/{red}"])
    return {
        "prompt": f"A bag contains {red} red and {blue} blue marbles. If one marble is drawn at random, "
                  f"what is the probability that it is red?",
        "options": opts, "answer": ans, "skill": SKILLS["stat"],
        "explain": f"Jami sharlar: {red} + {blue} = {total}. Qizil sharlar {red} ta, demak P = {red}/{total}.",
    }


def q_circle(rng):
    r = rng.randint(3, 10)
    opts, ans = make_opts(rng, f"{r * r}π", [f"{2 * r}π", f"{r}π", f"{r * r * 2}π"])
    return {
        "prompt": f"A circle has radius {r}. What is its area in terms of π?",
        "options": opts, "answer": ans, "skill": SKILLS["geo"],
        "explain": f"Aylana yuzasi S = πr² = π·{r}² = {r * r}π. (2πr esa aylana uzunligi.)",
    }


def q_triangle(rng):
    triples = [(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15), (7, 24, 25)]
    a, b, c = rng.choice(triples)
    opts, ans = make_opts(rng, c, [a + b, c + 1, c - 1, b - a])
    return {
        "prompt": f"A right triangle has legs of length {a} and {b}. What is the length of the hypotenuse?",
        "options": opts, "answer": ans, "skill": SKILLS["geo"],
        "explain": f"Pifagor teoremasi: c² = {a}² + {b}² = {a * a} + {b * b} = {a * a + b * b}, c = √{a * a + b * b} = {c}.",
    }


def q_inequality(rng):
    a, x0 = rng.randint(2, 5), rng.randint(-5, -1)
    b = rng.randint(2, 9)
    c = a * x0 + b
    opts, ans = make_opts(rng, f"x > {x0}", [f"x < {x0}", f"x > {abs(x0)}", f"x < {abs(x0)}"])
    return {
        "prompt": f"If {a}x + {b} > {c}, which of the following must be true?",
        "options": opts, "answer": ans, "skill": SKILLS["lin"],
        "explain": f"{b} ni o'ngga o'tkazamiz: {a}x > {c} − {b} = {c - b}. Ikkala tomonni {a} ga bo'lamiz: x > {x0}. "
                   f"Tengsizlikda manfiy songa bo'lganda ishora almashadi (bu yerda {a} musbat, ishora o'zgarmaydi).",
    }


def q_abs(rng):
    h, k = rng.randint(-3, 5), rng.randint(1, 6)
    inner = f"x + {abs(h)}" if h < 0 else f"x − {h}"
    opts, ans = make_opts(rng, 2 * h, [k, h, 2 * h + 1, 2 * k])
    return {
        "prompt": f"|{inner}| = {k}. If x satisfies this equation, what is the sum of all possible values of x?",
        "options": opts, "answer": ans, "skill": SKILLS["quad"],
        "explain": f"Yechimlar: x = {h} + {k} = {h + k} va x = {h} − {k} = {h - k}. Yig'indi: {h + k} + ({h - k}) = {2 * h}.",
    }


def q_rate(rng):
    speed = rng.randint(20, 70)
    hours = rng.randint(2, 6)
    dist = speed * hours
    opts, ans = make_opts(rng, speed, [dist, speed + 10, speed - 10, hours * 10])
    return {
        "prompt": f"A car travels {dist} miles in {hours} hours at a constant speed. What is its speed in miles per hour?",
        "options": opts, "answer": ans, "skill": SKILLS["pct"],
        "explain": f"Tezlik = masofa / vaqt = {dist} / {hours} = {speed} mph.",
    }


def q_function_value(rng):
    m, b, v = rng.randint(2, 6), rng.randint(-9, 9), rng.randint(2, 8)
    val = m * v + b
    opts, ans = make_opts(rng, val, [m + b, val + m, val - 1, b])
    return {
        "prompt": f"If f(x) = {m}x {'+' if b >= 0 else '−'} {abs(b)}, what is f({v})?",
        "options": opts, "answer": ans, "skill": SKILLS["fun"],
        "explain": f"f({v}) = {m}·{v} {'+' if b >= 0 else '−'} {abs(b)} = {m * v} {'+' if b >= 0 else '−'} {abs(b)} = {val}.",
    }


GENERATORS = [
    q_linear, q_system, q_percent, q_ratio, q_slope, q_eval, q_exponent,
    q_mean, q_probability, q_circle, q_triangle, q_inequality, q_abs,
    q_rate, q_function_value,
]


def build_math_section(index: int) -> list[dict]:
    rng = random.Random(1000 + index * 37)
    picks = rng.sample(range(len(GENERATORS)), 10)
    questions = []
    for n, gi in enumerate(picks, start=1):
        q = GENERATORS[gi](rng)
        q["id"] = f"m{index + 1}-math-{n}"
        q["type"] = "mcq"
        questions.append(q)
    return questions


def build_sat_mocks() -> list[dict]:
    legacy = read(SRC / "legacy_sat_mocks.json").get("mocks", [])
    groups = read(SRC / "sat_rw_bank.json")["groups"]
    mocks = list(legacy)
    for i in range(60):
        g1 = groups[(2 * i) % len(groups)]
        g2 = groups[(2 * i + 5) % len(groups)]
        if g2["id"] == g1["id"]:
            g2 = groups[(2 * i + 6) % len(groups)]
        rw_questions = []
        for src_i, group in enumerate((g1, g2), start=1):
            for n, q in enumerate(group["questions"], start=1):
                item = dict(q)
                item["id"] = f"m{i + 1}-rw{src_i}-{n}"
                item["skill"] = alias(item.get("skill", ""))
                rw_questions.append(item)
        math_questions = build_math_section(i)
        mocks.append({
            "id": f"sat-mock-{i + 3}",
            "course": "sat",
            "title": f"SAT Mock {i + 3}",
            "subtitle": "Reading & Writing + Math · to'liq bo'lim tahlili bilan",
            "stage": 1 + i // 15,
            "minutes": 64,
            "sections": [
                {
                    "id": "rw", "title": "Reading & Writing", "group": "rw",
                    "instructions": "Har bir matnni o'qing va savollarga javob bering. Javoblar topshirilgandan keyin tushuntirish ochiladi.",
                    "passage": "",
                    "questions": rw_questions,
                },
                {
                    "id": "math", "title": "Math", "group": "math",
                    "instructions": "Kalkulyatordan foydalanishingiz mumkin. Har bir savolga bitta javob to'g'ri.",
                    "questions": math_questions,
                },
            ],
        })
    return mocks


def build_ielts_mocks() -> list[dict]:
    legacy = read(SRC / "legacy_ielts_mocks.json").get("mocks", [])
    scripts = read(SRC / "ielts_listening_bank.json")["scripts"]
    passages = read(SRC / "ielts_reading_bank.json")["passages"]
    prompts = read(SRC / "ielts_writing_bank.json")["prompts"]
    t1 = [p for p in prompts if p["task"] == 1]
    t2 = [p for p in prompts if p["task"] == 2]
    mocks = list(legacy)
    for i in range(40):
        script = scripts[i % len(scripts)]
        passage = passages[(i * 7) % len(passages)]
        listening_qs = []
        for n, q in enumerate(script["questions"], start=1):
            item = dict(q)
            item["id"] = f"m{i + 1}-l-{n}"
            item["skill"] = alias(item.get("skill", ""))
            listening_qs.append(item)
        reading_qs = []
        for n, q in enumerate(passage["questions"], start=1):
            item = dict(q)
            item["id"] = f"m{i + 1}-r-{n}"
            item["skill"] = alias(item.get("skill", ""))
            reading_qs.append(item)
        task = (t1 if i % 2 == 0 else t2)[i % len(t1 if i % 2 == 0 else t2)]
        mocks.append({
            "id": f"ielts-mock-{i + 3}",
            "course": "ielts",
            "title": f"IELTS Mock {i + 3}",
            "subtitle": f"{script['title']} + {passage['title']} · Band tahlili bilan",
            "stage": 1 + i // 10,
            "minutes": 65,
            "sections": [
                {
                    "id": "listening",
                    "title": f"Listening · Part {script['part']}",
                    "group": "listening",
                    "instructions": "Audio'ni tinglang (2 martagacha), keyin savollarga javob bering.",
                    "audioScript": script["script"],
                    "questions": listening_qs,
                },
                {
                    "id": "reading",
                    "title": "Reading",
                    "group": "reading",
                    "instructions": "Matnni o'qing va savollarga javob bering. Javobni matn bilan tasdiqlang.",
                    "passage": passage["passage"],
                    "questions": reading_qs,
                },
            ],
            "writing": [{
                "id": f"w{i + 1}",
                "task": task["task"],
                "title": task["title"],
                "prompt": task["prompt"],
                "minWords": task["minWords"],
                "model": task.get("model", ""),
            }],
        })
    return mocks


def merge_writing_prompts(lessons_doc: dict) -> dict:
    bank = read(SRC / "ielts_writing_bank.json")["prompts"]
    existing = lessons_doc.get("writingPrompts", [])
    seen = {p["id"] for p in existing}
    for p in bank:
        if p["id"] not in seen:
            existing.append(p)
            seen.add(p["id"])
    lessons_doc["writingPrompts"] = existing
    return lessons_doc


def main() -> None:
    sat_lessons = merge_lessons("sat_lessons.json", SAT_FRAGMENTS, "sat")
    write(CONTENT / "sat_lessons.json", sat_lessons)

    ielts_lessons = merge_lessons("ielts_lessons.json", IELTS_FRAGMENTS, "ielts")
    ielts_lessons = merge_writing_prompts(ielts_lessons)
    write(CONTENT / "ielts_lessons.json", ielts_lessons)

    sat_mocks = {"course": "sat", "mocks": build_sat_mocks()}
    write(CONTENT / "sat_mocks.json", sat_mocks)

    ielts_mocks = {"course": "ielts", "mocks": build_ielts_mocks()}
    write(CONTENT / "ielts_mocks.json", ielts_mocks)

    print(f"SAT lessons: {len(sat_lessons['lessons'])}  mocks: {len(sat_mocks['mocks'])}")
    print(f"IELTS lessons: {len(ielts_lessons['lessons'])}  mocks: {len(ielts_mocks['mocks'])}")
    print(f"IELTS writing prompts: {len(ielts_lessons['writingPrompts'])}")
    from build_library import DATABASE, sync_documents
    if DATABASE.exists():
        sync_documents()


if __name__ == "__main__":
    main()
