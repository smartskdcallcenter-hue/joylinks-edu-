"""Answer checking, scoring (SAT scale, IELTS bands), analysis and progress."""
from __future__ import annotations

import math
import re
from collections import defaultdict


# ----------------------------- helpers -----------------------------

def norm_text(value) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"[\u2018\u2019']", "'", s)
    s = re.sub(r"[.,!?;:]+$", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def check_question(q: dict, value) -> bool:
    kind = q.get("type", "mcq")
    if kind in ("mcq", "tfng"):
        if value is None or value == "":
            return False
        try:
            return int(value) == int(q["answer"])
        except (TypeError, ValueError):
            # allow "A"/"B"/"C"/"D"
            if isinstance(value, str) and value.strip().upper() in ("A", "B", "C", "D"):
                return "ABCD".index(value.strip().upper()) == int(q["answer"])
            return False
    accepted = q.get("accepted", [])
    return norm_text(value) in {norm_text(a) for a in accepted}


def user_display(q: dict, value) -> str:
    kind = q.get("type", "mcq")
    if kind in ("mcq", "tfng") and q.get("options"):
        try:
            idx = int(value)
            if 0 <= idx < len(q["options"]):
                return q["options"][idx]
        except (TypeError, ValueError):
            pass
        return str(value or "—")
    return str(value or "—")


def answer_display(q: dict) -> str:
    kind = q.get("type", "mcq")
    if kind in ("mcq", "tfng") and q.get("options"):
        try:
            return q["options"][int(q["answer"])]
        except (IndexError, ValueError, KeyError):
            return "—"
    accepted = q.get("accepted", [])
    return accepted[0] if accepted else "—"


def build_review(questions: list[dict], answers: dict) -> tuple[list[dict], dict, int]:
    review, skills, correct = [], defaultdict(lambda: {"correct": 0, "total": 0}), 0
    for q in questions:
        val = answers.get(q["id"])
        ok = check_question(q, val)
        skill = q.get("skill", "general")
        skills[skill]["total"] += 1
        if ok:
            correct += 1
            skills[skill]["correct"] += 1
        review.append(
            {
                "qid": q["id"],
                "prompt": q.get("prompt", ""),
                "type": q.get("type", "mcq"),
                "options": q.get("options", []),
                "user": user_display(q, val),
                "answer": answer_display(q),
                "correct": ok,
                "explain": q.get("explain", ""),
                "skill": skill,
            }
        )
    return review, dict(skills), correct


# ----------------------------- IELTS bands -----------------------------

LISTENING_THRESHOLDS = [
    (39, 9.0), (37, 8.5), (35, 8.0), (32, 7.5), (30, 7.0), (26, 6.5),
    (23, 6.0), (18, 5.5), (16, 5.0), (13, 4.5), (10, 4.0), (8, 3.5),
    (6, 3.0), (4, 2.5),
]
READING_THRESHOLDS = [
    (39, 9.0), (37, 8.5), (35, 8.0), (33, 7.5), (30, 7.0), (27, 6.5),
    (23, 6.0), (19, 5.5), (15, 5.0), (13, 4.5), (10, 4.0), (8, 3.5),
    (6, 3.0), (4, 2.5),
]


def band_from_accuracy(acc: float, group: str) -> float:
    raw = round(max(0.0, min(1.0, acc)) * 40)
    table = LISTENING_THRESHOLDS if group == "listening" else READING_THRESHOLDS
    for threshold, band in table:
        if raw >= threshold:
            return band
    return 2.0 if raw >= 1 else 1.0


def round_half(x: float) -> float:
    return math.floor(x * 2 + 0.5) / 2


# ----------------------------- SAT -----------------------------

def sat_section_score(acc: float) -> int:
    score = 200 + 600 * max(0.0, min(1.0, acc))
    return int(round(score / 10.0) * 10)


def score_lesson(lesson: dict, answers: dict) -> dict:
    review, skills, correct = build_review(lesson["questions"], answers)
    total = len(lesson["questions"])
    pct = round(correct / total * 100) if total else 0
    return {
        "kind": "lesson",
        "pct": pct,
        "correct": correct,
        "total": total,
        "passed": pct >= 70,
        "skills": skills,
        "review": review,
        "score": pct,
    }


def score_mock(mock: dict, answers: dict, course: str) -> dict:
    all_questions: list[dict] = []
    group_stats: dict[str, list[list[dict]]] = defaultdict(list)  # group -> results
    review, skills, correct, total = [], defaultdict(lambda: {"correct": 0, "total": 0}), 0, 0
    group_accuracy: dict[str, float] = {}
    group_counts: dict[str, list[int]] = {}

    section_breakdown = []
    for section in mock.get("sections", []):
        qs = section.get("questions", [])
        s_review, s_skills, s_correct = build_review(qs, answers)
        all_questions.extend(qs)
        review.extend([{**r, "section": section.get("title", ""), "sectionId": section.get("id", "")} for r in s_review])
        for k, v in s_skills.items():
            skills[k]["correct"] += v["correct"]
            skills[k]["total"] += v["total"]
        correct += s_correct
        total += len(qs)
        group = section.get("group", "general")
        gc, gt = group_counts.get(group, [0, 0])
        group_counts[group] = [gc + s_correct, gt + len(qs)]
        group_accuracy[group] = s_correct / len(qs) if qs else 0.0
        section_breakdown.append(
            {
                "id": section.get("id"),
                "title": section.get("title", ""),
                "group": group,
                "correct": s_correct,
                "total": len(qs),
                "pct": round((s_correct / len(qs)) * 100) if qs else 0,
            }
        )

    pct = round(correct / total * 100) if total else 0
    result = {
        "kind": "mock",
        "pct": pct,
        "correct": correct,
        "total": total,
        "skills": skills,
        "review": review,
        "sections": section_breakdown,
        "course": course,
    }

    if course == "sat":
        rw = group_counts.get("rw", [0, 0])
        math = group_counts.get("math", [0, 0])
        rw_score = sat_section_score(rw[0] / rw[1]) if rw[1] else 200
        math_score = sat_section_score(math[0] / math[1]) if math[1] else 200
        result["score"] = {
            "rw": rw_score,
            "math": math_score,
            "total": rw_score + math_score,
        }
        result["headline"] = f"{rw_score + math_score} / 1600"
    else:
        bands = {}
        for group in ("listening", "reading"):
            if group in group_accuracy:
                bands[group] = band_from_accuracy(group_accuracy[group], group)
        overall = round_half(sum(bands.values()) / len(bands)) if bands else 0
        result["score"] = {"bands": bands, "overall": overall}
        result["headline"] = f"Band {overall:.1f} (L+R)"
    return result


# ----------------------------- progress -----------------------------

LEVELS = [
    (0, "Boshlovchi", 1),
    (200, "Izlanuvchi", 2),
    (500, "O'suvchi", 3),
    (900, "Tirishqoq", 4),
    (1400, "Ilg'or", 5),
    (2000, "Ustoz", 6),
    (2800, "Chempion", 7),
]


def level_for(xp: int) -> dict:
    current = LEVELS[0]
    for row in LEVELS:
        if xp >= row[0]:
            current = row
    nxt = next((r for r in LEVELS if r[0] > xp), None)
    return {
        "level": current[2],
        "title": current[1],
        "xp": xp,
        "nextXp": nxt[0] if nxt else None,
        "nextTitle": nxt[1] if nxt else None,
        "progress": 0 if not nxt else round((xp - current[0]) / (nxt[0] - current[0]) * 100),
    }


def xp_from_results(results: list[dict]) -> int:
    """Total XP: best attempt per lesson/mock/game plus one bonus per writing/speaking item."""
    best: dict[tuple[str, str], dict] = {}
    for r in results:
        if r["kind"] not in ("lesson", "mock", "game"):
            continue
        key = (r["kind"], r["item_id"])
        prev = best.get(key)
        if prev is None or r["data"].get("pct", 0) > prev["data"].get("pct", 0):
            best[key] = r

    xp = 0
    for (kind, _), r in best.items():
        data = r["data"]
        if kind == "lesson":
            xp += 10 * data.get("correct", 0) + (25 if data.get("passed") else 0)
        elif kind == "mock":
            xp += 2 * data.get("correct", 0) + 120
        else:
            xp += int(data.get("xp", 0))

    items = {(r["kind"], r["item_id"]) for r in results if r["kind"] in ("writing", "speaking")}
    xp += 40 * sum(1 for kind, _ in items if kind == "writing")
    xp += 30 * sum(1 for kind, _ in items if kind == "speaking")
    return xp


def build_progress(student_id: str, results: list[dict], catalog: dict, writing_bands: dict | None = None) -> dict:
    writing_bands = writing_bands or {}

    def mock_display(r: dict) -> tuple[str, dict | None]:
        data = r["data"]
        score = data.get("score")
        if r["course"] != "ielts" or not data.get("writing") or not score:
            return data.get("headline", ""), score
        bands = dict(score.get("bands", {}))
        task_bands = [writing_bands[t["taskId"]] for t in data["writing"] if writing_bands.get(t["taskId"])]
        if not task_bands:
            return data.get("headline", ""), score
        bands["writing"] = round_half(sum(task_bands) / len(task_bands))
        overall = round_half(sum(bands.values()) / len(bands))
        return f"Band {overall:.1f}", {**score, "bands": bands, "overall": overall}

    by_item: dict[tuple[str, str], dict] = {}
    for r in results:
        if r["kind"] not in ("lesson", "mock"):
            continue
        key = (r["kind"], r["item_id"])
        prev = by_item.get(key)
        if prev is None or r["data"].get("pct", 0) > prev["data"].get("pct", 0):
            by_item[key] = r

    xp = xp_from_results(results)
    lesson_best: dict[str, dict] = {}
    mock_best: dict[str, dict] = {}
    skill_acc: dict[str, dict] = defaultdict(lambda: {"correct": 0, "total": 0})
    for (kind, item_id), r in by_item.items():
        data = r["data"]
        if kind == "lesson":
            lesson_best[item_id] = {"pct": data.get("pct", 0), "passed": data.get("passed", False),
                                    "date": r["created_at"]}
        else:
            headline, score = mock_display(r)
            mock_best[item_id] = {"pct": data.get("pct", 0), "date": r["created_at"],
                                  "headline": headline, "score": score}
        for sk, val in data.get("skills", {}).items():
            if isinstance(val, dict):
                skill_acc[sk]["correct"] += val.get("correct", 0)
                skill_acc[sk]["total"] += val.get("total", 0)

    ld = level_for(xp)

    days = sorted({r["created_at"][:10] for r in results})
    from datetime import date, timedelta
    today = date.today()
    streak = 0
    cursor = today
    if days and days[-1] != today.isoformat():
        cursor = today - timedelta(days=1)
    day_set = set(days)
    while cursor.isoformat() in day_set:
        streak += 1
        cursor -= timedelta(days=1)

    xp_by_day = defaultdict(int)
    for r in results:
        d = r["created_at"][:10]
        if r["kind"] == "lesson":
            xp_by_day[d] += 10 * r["data"].get("correct", 0)
        elif r["kind"] == "mock":
            xp_by_day[d] += 2 * r["data"].get("correct", 0)
        elif r["kind"] == "game":
            xp_by_day[d] += int(r["data"].get("xp", 0))
        else:
            xp_by_day[d] += 20
    week = []
    for i in range(6, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        week.append({"date": d, "xp": min(xp_by_day.get(d, 0), 600)})

    skills_meta = catalog.get("skills", {})
    mastery = []
    for sk, val in skill_acc.items():
        if val["total"] == 0:
            continue
        meta = skills_meta.get(sk, {})
        mastery.append({
            "skill": sk,
            "name": meta.get("name", sk),
            "course": meta.get("course", ""),
            "section": meta.get("section", ""),
            "advice": meta.get("advice", ""),
            "pct": round(val["correct"] / val["total"] * 100),
            "correct": val["correct"],
            "total": val["total"],
        })
    mastery.sort(key=lambda x: x["pct"])

    courses = []
    for course in catalog["courses"]:
        lessons = course["lessons"]
        completed = sum(1 for l in lessons if lesson_best.get(l["id"], {}).get("passed"))
        stages = []
        for st in course["stages"]:
            st_lessons = [l for l in lessons if l["stage"] == st["n"]]
            st_done = sum(1 for l in st_lessons if lesson_best.get(l["id"], {}).get("passed"))
            stages.append({
                "n": st["n"], "title": st["title"], "desc": st.get("desc", ""),
                "total": len(st_lessons), "done": st_done,
                "pct": round(st_done / len(st_lessons) * 100) if st_lessons else 0,
            })
        nxt = next((l for l in lessons if not lesson_best.get(l["id"], {}).get("passed")), None)
        next_brief = None
        if nxt:
            next_brief = {k: nxt.get(k) for k in ("id", "title", "subtitle", "section", "stage", "minutes", "skillName")}
        course_mocks = course["mocks"]
        mocks_done = sum(1 for m in course_mocks if m["id"] in mock_best)
        courses.append({
            "id": course["id"],
            "name": course["name"],
            "totalLessons": len(lessons),
            "completedLessons": completed,
            "pct": round(completed / len(lessons) * 100) if lessons else 0,
            "stages": stages,
            "mocksTotal": len(course_mocks),
            "mocksDone": mocks_done,
            "nextLesson": next_brief,
            "lessonBest": {k: v for k, v in lesson_best.items() if any(l["id"] == k for l in lessons)},
            "mockBest": {k: v for k, v in mock_best.items() if any(m["id"] == k for m in course_mocks)},
        })

    return {
        "xp": xp,
        "level": ld,
        "streak": streak,
        "week": week,
        "mastery": mastery,
        "courses": courses,
        "recent": [
            {"id": r["id"], "kind": r["kind"], "item": r["item_id"], "course": r["course"],
             "headline": (mock_display(r)[0] if r["kind"] == "mock" else r["data"].get("headline")) or (
                 f"Band {r['score']:.1f}" if r["kind"] in ("writing", "speaking") and r["score"] else ""),
             "pct": r["data"].get("pct", 0), "date": r["created_at"]}
            for r in results[:8]
        ],
    }
