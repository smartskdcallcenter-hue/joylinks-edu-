"""EduPrep API — SAT & IELTS preparation platform."""
from __future__ import annotations

import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query, Request
from typing import Literal
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import admin_api, admin_store, ai, auth, coach, content, db, scoring, library, pg, telegram

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# Paths that stay reachable without the access code.
ACCESS_EXEMPT = {"/api/health", "/api/access", "/api/telegram/webhook"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.environ.get("VERCEL") and not pg.enabled():
        # Serverless disks are ephemeral and read-only: SQLite would silently lose data.
        raise RuntimeError("DATABASE_URL o'rnatilmagan — Vercel'da SQLite ishlamaydi.")
    db.init_db()
    admin_store.init_db()
    content.load()
    yield


app = FastAPI(title="EduPrep SAT & IELTS", version="1.0", lifespan=lifespan)
app.include_router(admin_api.router)
app.include_router(admin_api.qa_router)
app.include_router(telegram.router)


# ----------------------------- access code -----------------------------

def _access_code() -> str:
    return (os.environ.get("ACCESS_CODE") or "").strip()


def _access_key(request: Request) -> str:
    ip = request.client.host if request.client else "unknown"
    return f"access:{ip}"


def _code_matches(provided: str, expected: str) -> bool:
    try:
        return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))
    except (UnicodeEncodeError, TypeError):
        return False


@app.middleware("http")
async def access_gate(request: Request, call_next):
    """When ACCESS_CODE is set, every /api call must carry it (header or cookie)."""
    code = _access_code()
    path = request.url.path
    if not code or not path.startswith("/api/") or path in ACCESS_EXEMPT:
        return await call_next(request)
    provided = (request.headers.get("x-access-code")
                or request.cookies.get("eduprep_access") or "").strip()
    key = _access_key(request)
    if admin_store.failures(key) >= admin_store.FAILURE_LIMIT:
        return JSONResponse(
            {"detail": "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring."},
            status_code=429,
        )
    if not _code_matches(provided, code):
        admin_store.register_failure(key)
        return JSONResponse({"detail": "Kirish kodi noto'g'ri."}, status_code=401)
    return await call_next(request)


@app.get("/api/access")
def access_required():
    return {"required": bool(_access_code())}


@app.post("/api/access")
def access_check(request: Request, body: dict = Body(...)):
    code = _access_code()
    if not code:
        return {"required": False, "ok": True}
    key = _access_key(request)
    if admin_store.failures(key) >= admin_store.FAILURE_LIMIT:
        raise HTTPException(429, "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring.")
    if not _code_matches((body.get("code") or "").strip(), code):
        admin_store.register_failure(key)
        raise HTTPException(401, "Kirish kodi noto'g'ri.")
    admin_store.clear_failures(key)
    return {"required": True, "ok": True}


def require_paid(request: Request, student_id: str) -> dict:
    """Speaking and writing are paid features; the caller must be signed in."""
    student = auth.require_student(request, student_id)
    if not auth.has_access(student):
        raise HTTPException(403, "Bu bo'lim obuna talab qiladi.")
    return student


def item_locked(student: dict, item_id: str) -> bool:
    return item_id not in content.free_item_ids() and not auth.has_access(student)


def require_item(request: Request, student_id: str, item_id: str) -> dict:
    student = auth.require_student(request, student_id)
    if item_locked(student, item_id):
        raise HTTPException(403, "Bu material obuna talab qiladi. Obuna paneliga o'ting.")
    return student


# ----------------------------- students -----------------------------

@app.post("/api/students/register")
def register_student(body: dict = Body(...)):
    name = (body.get("name") or "").strip()
    if len(name) < 2:
        raise HTTPException(400, "Ism kamida 2 ta harfdan iborat bo'lishi kerak.")
    try:
        phone = db.normalize_phone(body.get("phone"))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    password = body.get("password") or ""
    if len(password) < 6:
        raise HTTPException(400, "Parol kamida 6 ta belgidan iborat bo'lsin.")
    if db.find_student_by_phone(phone):
        raise HTTPException(409, "Bu telefon raqam allaqachon ro'yxatdan o'tgan.")
    student = db.create_student(name, phone, password)
    return {"student": student, "token": db.create_session(student["id"])}


@app.post("/api/students/login")
def login_student(request: Request, body: dict = Body(...)):
    try:
        phone = db.normalize_phone(body.get("phone"))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    key = f"student:{_access_key(request)}"
    if admin_store.failures(key) >= admin_store.FAILURE_LIMIT:
        raise HTTPException(429, "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring.")
    student = db.check_password(phone, body.get("password") or "")
    if not student:
        admin_store.register_failure(key)
        raise HTTPException(401, "Telefon raqam yoki parol noto'g'ri.")
    admin_store.clear_failures(key)
    return {"student": student, "token": db.create_session(student["id"])}


@app.post("/api/students/logout")
def logout_student(request: Request):
    db.delete_session((request.headers.get("x-student-token") or "").strip())
    return {"ok": True}


@app.get("/api/students/me")
def current_student(request: Request):
    student = auth.student_from_request(request)
    if not student:
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    return {"student": student, "access": auth.has_access(student)}


# ----------------------------- catalog -----------------------------

@app.get("/api/library/stats")
def library_stats():
    return library.stats()


@app.get("/api/vocabulary")
def vocabulary(
    q: str = Query("", max_length=80),
    level: Literal["", "common", "intermediate", "advanced"] = "",
    pos: Literal["", "n", "v", "a", "r"] = "",
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(24, ge=1, le=60),
):
    return library.search(q, level, pos, page, page_size)


@app.get("/api/catalog")
def get_catalog():
    return content.catalog()


@app.get("/api/lesson/{lesson_id}")
def get_lesson(lesson_id: str, request: Request):
    safe, _ = content.get_lesson(lesson_id)
    if not safe:
        raise HTTPException(404, "Dars topilmadi.")
    student = auth.student_from_request(request)
    if not student:
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    if item_locked(student, lesson_id):
        raise HTTPException(403, "Bu dars obuna talab qiladi. Obuna paneliga o'ting.")
    return safe


@app.post("/api/lesson/{lesson_id}/submit")
def submit_lesson(lesson_id: str, request: Request, body: dict = Body(...)):
    require_item(request, body.get("student_id", ""), lesson_id)
    safe, raw = content.get_lesson(lesson_id)
    if not raw:
        raise HTTPException(404, "Dars topilmadi.")
    answers = body.get("answers") or {}
    result = scoring.score_lesson(raw, answers)
    course = content.course_of_item(lesson_id)
    rid = db.add_result(
        body["student_id"], "lesson", lesson_id, course,
        float(result["pct"]), result, int(body.get("duration") or 0),
    )
    xp = 10 * result["correct"] + (25 if result["passed"] else 0)
    return {
        "resultId": rid,
        "course": course,
        "lesson": {
            "id": safe["id"],
            "title": safe["title"],
            "skillName": safe.get("skillName", ""),
            "stage": safe.get("stage", 1),
        },
        "xp": xp,
        **result,
    }


@app.get("/api/mock/{mock_id}")
def get_mock(mock_id: str, request: Request):
    safe, _ = content.get_mock(mock_id)
    if not safe:
        raise HTTPException(404, "Mock topilmadi.")
    student = auth.student_from_request(request)
    if not student:
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    if item_locked(student, mock_id):
        raise HTTPException(403, "Bu mock obuna talab qiladi. Obuna paneliga o'ting.")
    return safe


@app.post("/api/mock/{mock_id}/submit")
def submit_mock(mock_id: str, request: Request, body: dict = Body(...)):
    require_item(request, body.get("student_id", ""), mock_id)
    _, raw = content.get_mock(mock_id)
    if not raw:
        raise HTTPException(404, "Mock topilmadi.")
    course = content.course_of_item(mock_id) or raw.get("course", "sat")
    result = scoring.score_mock(raw, body.get("answers") or {}, course)
    writing = []
    for task in raw.get("writing", []):
        text = ((body.get("writing") or {}).get(task["id"], "") or "").strip()
        if not text:
            continue
        min_words = int(task.get("minWords") or 250)
        evaluation = coach.writing_analysis(text, min_words, int(task.get("task") or 2))
        writing.append({
            "taskId": task["id"],
            "task": task.get("task", 2),
            "prompt": task.get("prompt", ""),
            "minWords": min_words,
            "text": text,
            "evaluated": True,
            "mode": "local",
            "band": evaluation["band"],
            "criteria": evaluation["criteria"],
            "feedback": evaluation["feedback"],
            "corrections": evaluation["corrections"][:6],
        })
    result["writing"] = writing
    if course == "ielts" and writing:
        bands = dict(result.get("score", {}).get("bands", {}))
        bands["writing"] = scoring.round_half(sum(w["band"] for w in writing) / len(writing))
        overall = scoring.round_half(sum(bands.values()) / len(bands))
        result.setdefault("score", {})["bands"] = bands
        result["score"]["overall"] = overall
        result["headline"] = f"Band {overall:.1f}"
    result["title"] = raw.get("title", "")
    rid = db.add_result(
        body["student_id"], "mock", mock_id, course,
        float(result.get("score", {}).get("total") or result.get("score", {}).get("overall") or 0),
        result, int(body.get("duration") or 0),
    )
    xp = 2 * result["correct"] + 120 + 20 * len(writing)
    return {"resultId": rid, "xp": xp, **result}


@app.get("/api/result/{result_id}")
def get_result(result_id: str):
    row = db.get_result(result_id)
    if not row:
        raise HTTPException(404, "Natija topilmadi.")
    data = row["data"]
    student_id = row["student_id"]
    if row["course"] == "ielts" and data.get("writing"):
        bands = data.get("score", {}).get("bands", {})
        writing_bands = []
        for task in data["writing"]:
            band = db.last_writing_band(student_id, task["taskId"]) or task.get("band")
            task["evaluated"] = band is not None
            task["band"] = band
            if band:
                writing_bands.append(band)
        if writing_bands:
            wb = scoring.round_half(sum(writing_bands) / len(writing_bands))
            bands["writing"] = wb
            overall = scoring.round_half(sum(bands.values()) / len(bands))
            data["score"]["overall"] = overall
            data["score"]["bands"] = bands
            data["headline"] = f"Band {overall:.1f}"
    return {"resultId": result_id, "student_id": student_id, "kind": row["kind"],
            "itemId": row["item_id"], "course": row["course"], **data}


@app.get("/api/progress/{student_id}")
def get_progress(student_id: str, request: Request):
    student = auth.require_student(request, student_id)
    results = db.get_results(student_id)
    writing_bands = {}
    for r in results:
        if r["kind"] == "writing" and r.get("score"):
            writing_bands.setdefault(r["item_id"], r["score"])
    progress = scoring.build_progress(student_id, results, {
        "courses": list(content.courses().values()),
        "skills": content.all_skill_meta(),
    }, writing_bands)
    return {"student": student, **progress}


# ----------------------------- writing -----------------------------

@app.post("/api/writing/feedback")
async def writing_feedback(request: Request, body: dict = Body(...)):
    require_paid(request, body.get("student_id", ""))
    text = (body.get("text") or "").strip()
    if len(text.split()) < 20:
        raise HTTPException(400, "Kamida 20 so'z yozing — shundan keyin tahlil qilamiz.")
    prompt_id = body.get("itemId") or ""
    prompt = content.get_writing_prompt(prompt_id) or {}
    task = int(body.get("task") or prompt.get("task") or 2)
    min_words = int(body.get("minWords") or prompt.get("minWords") or (150 if task == 1 else 250))
    prompt_obj = {
        "id": prompt_id,
        "task": task,
        "prompt": body.get("prompt") or prompt.get("prompt") or "",
        "minWords": min_words,
    }

    local = coach.writing_analysis(text, min_words, task)
    mode, warning = "local", None
    result = {**local, "mode": "local"}
    try:
        ai_result = await ai.writing_feedback(body.get("ai"), prompt_obj, text)
        result.update({
            "band": ai_result["band"],
            "criteria": ai_result["criteria"],
            "feedback": ai_result["feedback"],
            "improvements": ai_result["improvements"],
            "corrections": ai_result["corrections"],
        })
        mode = "ai"
        result["mode"] = "ai"
    except ai.AIError as exc:
        if str(exc) != "no_key":
            warning = "AI javob bermadi, taxminiy tahlil ko'rsatildi."
        result["warning"] = warning
    result["checklist"] = local["checklist"]
    result["stats"] = local["stats"]
    result["model"] = prompt.get("model")

    course = "ielts"
    rid = db.add_result(
        body["student_id"], "writing", prompt_id or "writing", course,
        float(result["band"]), {"text": text, "band": result["band"], "mode": mode,
                                "feedback": result.get("feedback", ""),
                                "criteria": result.get("criteria", {})},
    )
    return {"resultId": rid, **result}


# ----------------------------- speaking -----------------------------

@app.post("/api/speaking/turn")
async def speaking_turn(request: Request, body: dict = Body(...)):
    require_paid(request, body.get("student_id", ""))
    part = int(body.get("part") or 1)
    topic = content.speaking_topic(body.get("topicId") or "") or {"title": "", "part": part}
    history = body.get("history") or []
    message = (body.get("message") or "").strip()
    if message:
        history = history + [{"role": "student", "text": message,
                              "duration": int(body.get("duration") or 0)}]

    warning = None
    try:
        data = await ai.speaking_turn(body.get("ai"), topic, part, history)
        data["mode"] = "ai"
    except ai.AIError as exc:
        data = coach.speaking_turn(topic, history)
        data["mode"] = "local"
        if str(exc) != "no_key":
            warning = "AI suhbatdosh javob bermadi — zaxira rejim ishlatildi."
    data["warning"] = warning
    return data


@app.post("/api/speaking/finish")
async def speaking_finish(request: Request, body: dict = Body(...)):
    require_paid(request, body.get("student_id", ""))
    part = int(body.get("part") or 1)
    topic_id = body.get("topicId") or ""
    topic = content.speaking_topic(topic_id) or {"title": "Speaking mock", "part": part}
    history = body.get("history") or []

    warning = None
    try:
        data = await ai.speaking_summary(body.get("ai"), topic, history)
        data["mode"] = "ai"
    except ai.AIError as exc:
        data = coach.speaking_summary(history, topic)
        data["mode"] = "local"
        if str(exc) != "no_key":
            warning = "AI baholash javob bermadi — taxminiy baho ko'rsatildi."
    data["warning"] = warning

    item_id = f"speaking:{part}:{topic_id or 'free'}"
    db.add_result(
        body["student_id"], "speaking", item_id, "ielts",
        float(data["band"]),
        {**data, "topic": topic.get("title", ""), "part": part,
         "transcript": [h for h in history if h.get("role") in ("student", "examiner")]},
        int(body.get("duration") or 0),
    )
    return data


# ----------------------------- ai -----------------------------

@app.get("/api/ai/status")
def ai_status():
    key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    return {"serverKey": bool(key)}


@app.post("/api/ai/test")
async def ai_test(body: dict = Body(...)):
    try:
        data = await ai.complete_json(body.get("ai"), "You reply with JSON only.",
                                     'Reply exactly: {"ok": true}', max_tokens=40)
        return {"ok": True, "reply": data}
    except ai.AIError as exc:
        return {"ok": False, "error": str(exc)}


# ----------------------------- subscription -----------------------------

@app.get("/api/subscription")
def subscription(request: Request):
    student = auth.student_from_request(request)
    if not student:
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    return {
        **db.public_settings(),
        "access": auth.has_access(student),
        "plan": student.get("plan", ""),
        "expiresAt": student.get("expires_at"),
    }


@app.post("/api/subscription/claim")
def subscription_claim(request: Request, body: dict = Body(...)):
    student = auth.student_from_request(request)
    if not student:
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    plans = {p["id"]: p for p in (db.get_setting("plans") or [])}
    plan_id = (body.get("plan") or "").strip()
    if plan_id not in plans:
        raise HTTPException(400, "Tarif topilmadi.")
    note = (body.get("note") or "").strip()[:300]
    return db.add_payment(student["id"], plan_id, float(plans[plan_id].get("price") or 0), note)


# ----------------------------- leaderboard -----------------------------

@app.get("/api/leaderboard")
def leaderboard(request: Request):
    if not auth.student_from_request(request):
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    grouped: dict[str, list[dict]] = {}
    for row in db.all_results():
        grouped.setdefault(row["student_id"], []).append(row)
    rows = [
        {"name": s["name"], "xp": scoring.xp_from_results(grouped.get(s["id"], []))}
        for s in db.list_students()
    ]
    rows.sort(key=lambda r: (-r["xp"], r["name"]))
    return {"leaders": rows[:10], "gift": db.get_setting("gift")}


# ----------------------------- games -----------------------------

@app.get("/api/games/sentence")
def games_sentence(request: Request, count: int = Query(6, ge=3, le=10)):
    if not auth.student_from_request(request):
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    return {"items": library.game_sentences(count)}


@app.get("/api/games/vocab")
def games_vocab(request: Request, count: int = Query(6, ge=3, le=10)):
    if not auth.student_from_request(request):
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    return {"items": library.game_words(count)}


@app.post("/api/games/submit")
def games_submit(request: Request, body: dict = Body(...)):
    student = auth.student_from_request(request)
    if not student:
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    game = (body.get("game") or "").strip()
    if game not in ("sentence", "vocab"):
        raise HTTPException(400, "O'yin topilmadi.")
    answers = body.get("answers") or {}
    if not isinstance(answers, dict) or not answers:
        raise HTTPException(400, "Javoblar yuborilmadi.")
    sense_ids = [int(str(k).partition(":")[0]) for k in answers if str(k).partition(":")[0].isdigit()]
    senses = library.senses_by_ids(sense_ids)
    review, correct = [], 0
    for key, value in answers.items():
        sense_id, _, index = str(key).partition(":")
        if not sense_id.isdigit():
            continue
        sense = senses.get(int(sense_id))
        if not sense:
            continue
        if game == "sentence":
            examples = sense["examples"]
            position = int(index) if index.isdigit() and int(index) < len(examples) else 0
            expected = examples[position] if examples else ""
        else:
            expected = sense["definition"]
        ok = scoring.norm_text(value) == scoring.norm_text(expected)
        correct += 1 if ok else 0
        review.append({"id": key, "word": sense["word"], "correct": ok, "answer": expected})
    total = len(review)
    if not total:
        raise HTTPException(400, "Javoblar yuborilmadi.")
    xp = 10 * correct
    pct = round(correct / total * 100)
    db.add_result(
        student["id"], "game", f"game:{game}", "game", float(pct),
        {"game": game, "correct": correct, "total": total, "pct": pct, "xp": xp, "review": review},
    )
    return {"correct": correct, "total": total, "pct": pct, "xp": xp, "review": review}


# ----------------------------- static -----------------------------

@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
