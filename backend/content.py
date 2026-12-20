"""Loads SQL content and hides answers until submission."""
from __future__ import annotations

import copy
from . import admin_store, library

_COURSE_FILES = {
    "sat": ["sat_lessons.json", "sat_mocks.json"],
    "ielts": ["ielts_lessons.json", "ielts_mocks.json"],
}

_STATE: dict = {"courses": {}, "skills": {}, "writingPrompts": [], "speaking": {}}


def load() -> None:
    documents = library.documents()
    courses, skills, prompts = {}, {}, []
    for course_id, files in _COURSE_FILES.items():
        meta, lessons, mocks = {}, [], []
        for fname in files:
            data = documents[fname]
            if not data:
                continue
            if "course" in data and "name" in data:
                meta = {k: v for k, v in data.items() if k not in ("lessons", "mocks", "skills", "writingPrompts")}
            lessons.extend(data.get("lessons", []))
            mocks.extend(data.get("mocks", []))
            for sid, smeta in data.get("skills", {}).items():
                skills[sid] = {**smeta, "course": course_id}
            prompts.extend(data.get("writingPrompts", []))
        lessons.sort(key=lambda l: (l.get("stage", 1), l.get("order", 0)))
        mocks.sort(key=lambda m: m.get("stage", 1))
        courses[course_id] = {
            "id": course_id,
            "name": meta.get("name", course_id.upper()),
            "tagline": meta.get("tagline", ""),
            "color": meta.get("color", "#6366f1"),
            "stages": meta.get("stages", []),
            "sections": meta.get("sections", []),
            "lessons": lessons,
            "mocks": mocks,
        }
    _apply_overrides(courses)
    _STATE["courses"] = courses
    _STATE["skills"] = skills
    _STATE["writingPrompts"] = prompts
    _STATE["speaking"] = documents["speaking.json"]


def _apply_overrides(courses: dict) -> None:
    """Admin edits live in their own database and win over the built library."""
    for record in admin_store.overrides():
        course = courses.get(record["course"])
        if not course:
            continue
        items = course["lessons"] if record["kind"] == "lesson" else course["mocks"]
        for index, item in enumerate(items):
            if item.get("id") == record["item_id"]:
                items[index] = record["payload"]
                break
        else:
            items.append(record["payload"])
    for course in courses.values():
        course["lessons"].sort(key=lambda l: (l.get("stage", 1), l.get("order", 0)))
        course["mocks"].sort(key=lambda m: m.get("stage", 1))


def find_item(item_id: str) -> tuple[str, str] | None:
    """Returns (kind, course) for a catalog item, or None for unknown ids."""
    for course in _STATE["courses"].values():
        if any(l["id"] == item_id for l in course["lessons"]):
            return "lesson", course["id"]
        if any(m["id"] == item_id for m in course["mocks"]):
            return "mock", course["id"]
    return None


def _strip_question(q: dict) -> dict:
    return {k: v for k, v in q.items() if k not in ("answer", "accepted", "explain")}


def _strip_questions(qs: list[dict]) -> list[dict]:
    return [_strip_question(q) for q in qs]


def courses() -> dict:
    return _STATE["courses"]


def free_item_ids() -> set[str]:
    """The first lesson and the first mock of every course stay free."""
    free = set()
    for course in _STATE["courses"].values():
        if course["lessons"]:
            free.add(course["lessons"][0]["id"])
        if course["mocks"]:
            free.add(course["mocks"][0]["id"])
    return free


def get_lesson(lesson_id: str) -> tuple[dict, dict] | tuple[None, None]:
    for course in _STATE["courses"].values():
        for lesson in course["lessons"]:
            if lesson["id"] == lesson_id:
                safe = copy.deepcopy(lesson)
                safe["questions"] = _strip_questions(lesson["questions"])
                safe["sectionName"] = _section_name(course, lesson.get("section"))
                safe["courseName"] = course["name"]
                return safe, lesson
    return None, None


def _section_name(course: dict, section_id: str) -> str:
    for s in course.get("sections", []):
        if s["id"] == section_id:
            return s["name"]
    return section_id or ""


def get_mock(mock_id: str) -> tuple[dict, dict] | tuple[None, None]:
    for course in _STATE["courses"].values():
        for mock in course["mocks"]:
            if mock["id"] == mock_id:
                safe = copy.deepcopy(mock)
                for section in safe.get("sections", []):
                    section["questions"] = _strip_questions(section.get("questions", []))
                for task in safe.get("writing", []):
                    task.pop("model", None)
                    task.pop("band", None)
                safe["courseName"] = course["name"]
                return safe, mock
    return None, None


def mock_meta(mock: dict) -> dict:
    sections = []
    for s in mock.get("sections", []):
        sections.append({
            "id": s.get("id"),
            "title": s.get("title"),
            "group": s.get("group"),
            "questions": len(s.get("questions", [])),
            "hasAudio": bool(s.get("audioScript")),
            "hasPassage": bool(s.get("passage")),
        })
    return {
        "id": mock["id"],
        "title": mock.get("title", ""),
        "subtitle": mock.get("subtitle", ""),
        "stage": mock.get("stage", 1),
        "minutes": mock.get("minutes", 30),
        "sections": sections,
        "writingTasks": [
            {"id": w["id"], "task": w.get("task", 2), "prompt": w.get("prompt", ""),
             "minWords": w.get("minWords", 250)}
            for w in mock.get("writing", [])
        ],
        "questionCount": sum(len(s.get("questions", [])) for s in mock.get("sections", [])),
    }


def catalog() -> dict:
    free = free_item_ids()
    out = []
    for course in _STATE["courses"].values():
        lessons = []
        for l in course["lessons"]:
            lessons.append({
                "id": l["id"],
                "title": l.get("title", ""),
                "subtitle": l.get("subtitle", ""),
                "section": l.get("section", ""),
                "sectionName": _section_name(course, l.get("section")),
                "skill": l.get("skill", ""),
                "skillName": l.get("skillName", ""),
                "stage": l.get("stage", 1),
                "order": l.get("order", 0),
                "minutes": l.get("minutes", 10),
                "questionCount": len(l.get("questions", [])),
                "free": l["id"] in free,
            })
        out.append({
            "id": course["id"],
            "name": course["name"],
            "tagline": course["tagline"],
            "color": course["color"],
            "stages": course["stages"],
            "sections": course["sections"],
            "lessons": lessons,
            "mocks": [{**mock_meta(m), "free": m["id"] in free} for m in course["mocks"]],
        })
    writing = [
        {k: v for k, v in p.items() if k not in ("model",)}
        for p in _STATE["writingPrompts"]
    ]
    return {
        "courses": out,
        "skills": _STATE["skills"],
        "writingPrompts": writing,
        "speaking": speaking_catalog(),
    }


def speaking_catalog() -> dict:
    sp = _STATE["speaking"]
    return {
        "parts": sp.get("parts", []),
        "topics": [
            {
                "id": t["id"],
                "part": t.get("part", 1),
                "title": t.get("title", ""),
                "emoji": t.get("emoji", ""),
                "prompts": t.get("prompts", []),
                "questions": t.get("questions", []),
                "cueCard": t.get("cueCard"),
                "followUps": t.get("followUps", []),
            }
            for t in sp.get("topics", [])
        ],
    }


def speaking_topic(topic_id: str) -> dict | None:
    for t in _STATE["speaking"].get("topics", []):
        if t["id"] == topic_id:
            return t
    return None


def get_writing_prompt(prompt_id: str) -> dict | None:
    for p in _STATE["writingPrompts"]:
        if p["id"] == prompt_id:
            return p
    for course in _STATE["courses"].values():
        for mock in course["mocks"]:
            for w in mock.get("writing", []):
                if w["id"] == prompt_id:
                    return {**w, "mockTitle": mock.get("title", "")}
    return None


def all_skill_meta() -> dict:
    return _STATE["skills"]


def course_of_item(item_id: str) -> str:
    for course in _STATE["courses"].values():
        if any(l["id"] == item_id for l in course["lessons"]):
            return course["id"]
        if any(m["id"] == item_id for m in course["mocks"]):
            return course["id"]
    return "ielts" if item_id.startswith("ielts") else "sat"
