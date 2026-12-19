"""Validation and normalization for admin-authored lessons and mocks."""
from __future__ import annotations

import json
import re

KINDS = ("lesson", "mock")
COURSES = ("sat", "ielts")
BLOCK_TYPES = ("p", "h", "list", "formula", "example", "tip", "wrong", "quote")
QUESTION_TYPES = ("mcq", "tfng", "gap")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}$")
QID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
MAX_PAYLOAD = 400_000
MAX_QUESTIONS = 80
MAX_BLOCKS = 60


class Invalid(ValueError):
    """Raised when submitted content breaks a rule; the message is shown to the admin."""


def _text(value, field: str, lo: int = 0, hi: int = 4000, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Invalid(f"{field}: matn bo'lishi kerak.")
    text = value.strip()
    if required and len(text) < lo:
        raise Invalid(f"{field}: kamida {lo} ta belgi kiriting.")
    if len(text) > hi:
        raise Invalid(f"{field}: {hi} belgidan oshmasin.")
    return text


def _int(value, field: str, lo: int, hi: int, default: int | None = None) -> int:
    if value is None or value == "":
        if default is None:
            raise Invalid(f"{field}: raqam kiriting.")
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise Invalid(f"{field}: raqam bo'lishi kerak.")
    if not lo <= number <= hi:
        raise Invalid(f"{field}: {lo}–{hi} oralig'ida bo'lsin.")
    return number


def _question(raw, index: int, seen: set[str]) -> dict:
    label = f"{index}-savol"
    if not isinstance(raw, dict):
        raise Invalid(f"{label}: noto'g'ri format.")
    qid = _text(raw.get("id"), f"{label} ID", 1, 40, required=True)
    if not QID_RE.match(qid):
        raise Invalid(f"{label} ID: faqat harf, raqam, chiziqcha va pastki chiziq.")
    if qid in seen:
        raise Invalid(f"{label} ID takrorlangan: {qid}.")
    seen.add(qid)
    qtype = raw.get("type") or "mcq"
    if qtype not in QUESTION_TYPES:
        raise Invalid(f"{label}: tur noto'g'ri.")
    out = {
        "id": qid,
        "type": qtype,
        "prompt": _text(raw.get("prompt"), f"{label} matni", 3, 2000, required=True),
    }
    skill = _text(raw.get("skill"), f"{label} ko'nikmasi", 0, 60)
    if skill:
        out["skill"] = skill
    explain = _text(raw.get("explain"), f"{label} izohi", 0, 1500)
    if explain:
        out["explain"] = explain
    if qtype in ("mcq", "tfng"):
        options = raw.get("options")
        if not isinstance(options, list) or not 2 <= len(options) <= 6:
            raise Invalid(f"{label}: 2–6 ta variant kerak.")
        out["options"] = [_text(o, f"{label} varianti", 1, 300, required=True) for o in options]
        out["answer"] = _int(raw.get("answer"), f"{label} to'g'ri javobi", 0, len(out["options"]) - 1)
    else:
        accepted = raw.get("accepted")
        if isinstance(accepted, str):
            accepted = [accepted]
        if not isinstance(accepted, list) or not 1 <= len(accepted) <= 10:
            raise Invalid(f"{label}: 1–10 ta qabul qilinadigan javob kerak.")
        out["accepted"] = [_text(a, f"{label} javobi", 1, 200, required=True) for a in accepted]
    return out


def _block(raw, index: int) -> dict:
    label = f"{index}-blok"
    if not isinstance(raw, dict):
        raise Invalid(f"{label}: noto'g'ri format.")
    btype = raw.get("type") or "p"
    if btype not in BLOCK_TYPES:
        raise Invalid(f"{label}: tur noto'g'ri.")
    out = {"type": btype}
    if btype == "list":
        items = raw.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 20:
            raise Invalid(f"{label}: 1–20 ta band kerak.")
        out["items"] = [_text(i, f"{label} bandi", 1, 500, required=True) for i in items]
    elif btype == "example":
        out["title"] = _text(raw.get("title"), f"{label} sarlavhasi", 0, 200)
        lines = raw.get("lines")
        if not isinstance(lines, list) or not 1 <= len(lines) <= 20:
            raise Invalid(f"{label}: 1–20 ta qator kerak.")
        out["lines"] = [_text(line, f"{label} qatori", 1, 500, required=True) for line in lines]
    else:
        out["text"] = _text(raw.get("text"), f"{label} matni", 1, 4000, required=True)
    return out


def _lesson(item_id: str, course: str, raw: dict) -> dict:
    out = {
        "id": item_id,
        "course": course,
        "title": _text(raw.get("title"), "Sarlavha", 3, 200, required=True),
        "subtitle": _text(raw.get("subtitle"), "Qisqacha tavsif", 0, 400),
        "section": _text(raw.get("section"), "Bo'lim", 0, 40),
        "skill": _text(raw.get("skill"), "Ko'nikma", 0, 60),
        "skillName": _text(raw.get("skillName"), "Ko'nikma nomi", 0, 80),
        "skillAdvice": _text(raw.get("skillAdvice"), "Maslahat", 0, 600),
        "stage": _int(raw.get("stage"), "Bosqich", 1, 8, default=1),
        "order": _int(raw.get("order"), "Tartib", 0, 9999, default=0),
        "minutes": _int(raw.get("minutes"), "Daqiqa", 1, 240, default=15),
    }
    video = raw.get("video")
    if isinstance(video, dict):
        clip = {
            "id": _text(video.get("id"), "Video ID", 0, 40),
            "title": _text(video.get("title"), "Video sarlavhasi", 0, 200),
            "query": _text(video.get("query"), "Video qidiruvi", 0, 200),
        }
        if clip["id"] or clip["title"] or clip["query"]:
            out["video"] = {k: v for k, v in clip.items() if v}
    explain = raw.get("explain") or []
    if not isinstance(explain, list) or len(explain) > MAX_BLOCKS:
        raise Invalid(f"Tushuntirish: ko'pi bilan {MAX_BLOCKS} ta blok.")
    out["explain"] = [_block(b, i + 1) for i, b in enumerate(explain)]
    questions = raw.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= MAX_QUESTIONS:
        raise Invalid(f"Kamida 1 ta savol kerak (ko'pi bilan {MAX_QUESTIONS}).")
    seen: set[str] = set()
    out["questions"] = [_question(q, i + 1, seen) for i, q in enumerate(questions)]
    return out


def _mock(item_id: str, course: str, raw: dict) -> dict:
    out = {
        "id": item_id,
        "course": course,
        "title": _text(raw.get("title"), "Sarlavha", 3, 200, required=True),
        "subtitle": _text(raw.get("subtitle"), "Qisqacha tavsif", 0, 400),
        "stage": _int(raw.get("stage"), "Bosqich", 1, 8, default=1),
        "minutes": _int(raw.get("minutes"), "Daqiqa", 1, 300, default=60),
    }
    sections = raw.get("sections")
    if not isinstance(sections, list) or not 1 <= len(sections) <= 12:
        raise Invalid("1–12 ta bo'lim kerak.")
    seen_sections: set[str] = set()
    seen_questions: set[str] = set()
    out_sections = []
    for i, section in enumerate(sections, 1):
        label = f"{i}-bo'lim"
        if not isinstance(section, dict):
            raise Invalid(f"{label}: noto'g'ri format.")
        sid = _text(section.get("id"), f"{label} ID", 1, 40, required=True)
        if not QID_RE.match(sid) or sid in seen_sections:
            raise Invalid(f"{label} ID noto'g'ri yoki takrorlangan.")
        seen_sections.add(sid)
        questions = section.get("questions")
        if not isinstance(questions, list) or not 1 <= len(questions) <= MAX_QUESTIONS:
            raise Invalid(f"{label}: 1–{MAX_QUESTIONS} ta savol kerak.")
        block = {
            "id": sid,
            "title": _text(section.get("title"), f"{label} sarlavhasi", 1, 200, required=True),
            "group": _text(section.get("group"), f"{label} guruhi", 0, 40) or "general",
            "instructions": _text(section.get("instructions"), f"{label} ko'rsatmasi", 0, 2000),
            "questions": [_question(q, j + 1, seen_questions) for j, q in enumerate(questions)],
        }
        passage = _text(section.get("passage"), f"{label} matni", 0, 20000)
        if passage:
            block["passage"] = passage
        audio = _text(section.get("audioScript"), f"{label} audio matni", 0, 20000)
        if audio:
            block["audioScript"] = audio
        out_sections.append(block)
    out["sections"] = out_sections
    writing = raw.get("writing")
    if isinstance(writing, list) and writing:
        tasks = []
        for i, task in enumerate(writing, 1):
            label = f"{i}-yozma vazifa"
            if not isinstance(task, dict):
                raise Invalid(f"{label}: noto'g'ri format.")
            tasks.append({
                "id": _text(task.get("id"), f"{label} ID", 1, 40, required=True),
                "task": _int(task.get("task"), f"{label} turi", 1, 2, default=2),
                "prompt": _text(task.get("prompt"), f"{label} matni", 3, 4000, required=True),
                "minWords": _int(task.get("minWords"), f"{label} minimal so'z", 50, 1000, default=250),
            })
        out["writing"] = tasks
    return out


def validate_item(kind: str, course: str, item_id: str, payload) -> dict:
    if kind not in KINDS:
        raise Invalid("Material turi noto'g'ri.")
    if course not in COURSES:
        raise Invalid("Kurs noto'g'ri.")
    if not ID_RE.match(item_id or ""):
        raise Invalid("ID: 3–61 belgi, kichik harf, raqam va chiziqcha.")
    if not isinstance(payload, dict):
        raise Invalid("Ma'lumot noto'g'ri formatda.")
    if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > MAX_PAYLOAD:
        raise Invalid("Material hajmi 400 KB dan oshmasin.")
    return _lesson(item_id, course, payload) if kind == "lesson" else _mock(item_id, course, payload)
