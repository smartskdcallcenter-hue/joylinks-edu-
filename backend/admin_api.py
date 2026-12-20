"""Admin panel API and student question endpoints."""
from __future__ import annotations

import hmac
import os
import time
from datetime import datetime, timedelta
from ipaddress import ip_address
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from . import admin_schema, admin_store, auth, content, db, scoring

COOKIE = "eduprep_admin"
COOKIE_PATH = "/api/admin"
MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
QUESTION_LIMIT = 5
QUESTION_WINDOW = 60


class PasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=6, max_length=128)


class AccessBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    access: bool
    plan: str = Field(default="", max_length=20)
    days: int = Field(default=0, ge=0, le=3650)


class StudentPasswordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=6, max_length=128)


class StudentPhoneBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phone: str = Field(min_length=7, max_length=20)


class ReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["approved", "rejected"]


class SettingsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plans: list[dict] | None = None
    payment: dict | None = None
    gift: dict | None = None


class SaveItemBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payload: dict
    revision: int = Field(ge=0, le=1_000_000)


class AnswerBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=4000)


class QuestionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=5, max_length=4000)
    context: str = Field(default="", max_length=200)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _is_loopback(value: str) -> bool:
    try:
        return ip_address(value).is_loopback
    except ValueError:
        return False


def _loopback_request(request: Request) -> bool:
    host = (request.url.hostname or "").strip("[]")
    return _is_loopback(_client_ip(request)) and _is_loopback(host)


def _setup_secret_ok(request: Request) -> bool:
    """Hosted deployments have no loopback: allow first setup with a shared secret."""
    secret = (os.environ.get("ADMIN_SETUP_SECRET") or "").strip()
    provided = (request.headers.get("x-admin-setup-secret") or "").strip()
    if not secret or not provided:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), secret.encode("utf-8"))


def _setup_allowed(request: Request) -> bool:
    return _loopback_request(request) or _setup_secret_ok(request)


def _origin_ok(request: Request) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True
    return origin == f"{request.url.scheme}://{request.url.netloc}"


def _same_site_ok(request: Request) -> bool:
    return request.headers.get("sec-fetch-site") in (None, "", "same-origin", "none")


def _require_admin_request(request: Request) -> None:
    if request.headers.get("x-admin-request") != "1":
        raise HTTPException(403, "So'rov rad etildi.")
    if not _origin_ok(request) or not _same_site_ok(request):
        raise HTTPException(403, "So'rov rad etildi.")


def _set_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        COOKIE, token, max_age=admin_store.SESSION_TTL, httponly=True, samesite="strict",
        secure=request.url.scheme == "https", path=COOKIE_PATH,
    )


def require_admin(request: Request, eduprep_admin: str | None = Cookie(default=None)) -> dict:
    session = admin_store.get_session(eduprep_admin or "")
    if not session:
        raise HTTPException(401, "Admin sessiyasi topilmadi. Qaytadan kiring.")
    if request.method.upper() in MUTATING:
        _require_admin_request(request)
        if not hmac.compare_digest(request.headers.get("x-csrf-token", ""), session["csrf"]):
            raise HTTPException(403, "Xavfsizlik belgisi mos kelmadi. Sahifani yangilang.")
    return session


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/admin", tags=["admin"])
qa_router = APIRouter(prefix="/api/questions", tags=["questions"])


@router.get("/status")
def admin_status(response: Response, request: Request, eduprep_admin: str | None = Cookie(default=None)):
    _no_store(response)
    session = admin_store.get_session(eduprep_admin or "")
    configured = admin_store.is_configured()
    return {
        "configured": configured,
        "authenticated": bool(session),
        "canSetup": not configured and _setup_allowed(request),
        "csrf": session["csrf"] if session else None,
    }


@router.post("/setup")
def admin_setup(response: Response, request: Request, body: PasswordBody):
    _no_store(response)
    _require_admin_request(request)
    if admin_store.is_configured():
        raise HTTPException(409, "Admin paroli allaqachon o'rnatilgan.")
    if not _setup_allowed(request):
        raise HTTPException(403, "Birinchi sozlash faqat shu kompyuterdan ruxsat etiladi.")
    ip = _client_ip(request)
    if admin_store.failures(ip) >= admin_store.FAILURE_LIMIT:
        raise HTTPException(429, "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring.")
    admin_store.set_password(body.password)
    admin_store.clear_failures(ip)
    token, csrf, _ = admin_store.create_session()
    _set_cookie(response, request, token)
    return {"authenticated": True, "csrf": csrf}


@router.post("/login")
def admin_login(response: Response, request: Request, body: PasswordBody):
    _no_store(response)
    _require_admin_request(request)
    ip = _client_ip(request)
    if admin_store.failures(ip) >= admin_store.FAILURE_LIMIT:
        raise HTTPException(429, "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring.")
    if not admin_store.is_configured():
        raise HTTPException(409, "Admin paroli hali o'rnatilmagan.")
    if not admin_store.verify_password(body.password):
        admin_store.register_failure(ip)
        raise HTTPException(401, "Parol noto'g'ri.")
    admin_store.clear_failures(ip)
    token, csrf, _ = admin_store.create_session()
    _set_cookie(response, request, token)
    return {"authenticated": True, "csrf": csrf}


@router.post("/logout")
def admin_logout(response: Response, request: Request,
                 eduprep_admin: str | None = Cookie(default=None), _=Depends(require_admin)):
    _no_store(response)
    admin_store.delete_session(eduprep_admin or "")
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    return {"authenticated": False}


@router.get("/items")
def admin_items(response: Response, kind: Literal["lesson", "mock"] = "lesson",
                course: Literal["", "sat", "ielts"] = "", _=Depends(require_admin)):
    _no_store(response)
    catalog = content.catalog()
    edited = {o["item_id"]: o for o in admin_store.overrides()}
    items = []
    for c in catalog["courses"]:
        if course and c["id"] != course:
            continue
        key = "lessons" if kind == "lesson" else "mocks"
        for item in c[key]:
            record = edited.get(item["id"])
            items.append({
                "id": item["id"],
                "kind": kind,
                "course": c["id"],
                "title": item.get("title", ""),
                "stage": item.get("stage", 1),
                "questionCount": item.get("questionCount", 0),
                "revision": record["revision"] if record else 0,
                "edited": bool(record),
            })
    return {
        "items": items,
        "skills": catalog["skills"],
        "sections": {c["id"]: c["sections"] for c in catalog["courses"]},
        "stages": {c["id"]: c["stages"] for c in catalog["courses"]},
    }


@router.get("/item/{kind}/{item_id}")
def admin_item(response: Response, kind: Literal["lesson", "mock"], item_id: str,
               _=Depends(require_admin)):
    _no_store(response)
    safe, raw = content.get_lesson(item_id) if kind == "lesson" else content.get_mock(item_id)
    if not raw:
        raise HTTPException(404, "Material topilmadi.")
    record = admin_store.get_override(item_id)
    return {
        "id": item_id,
        "kind": kind,
        "course": content.course_of_item(item_id),
        "revision": record["revision"] if record else 0,
        "edited": bool(record),
        "payload": raw,
    }


@router.put("/item/{kind}/{item_id}")
def admin_save_item(kind: Literal["lesson", "mock"], item_id: str, body: SaveItemBody,
                    _=Depends(require_admin)):
    course = body.payload.get("course") or ""
    found = content.find_item(item_id)
    if found and (found[0] != kind or found[1] != course):
        raise HTTPException(409, "Bu ID boshqa turdagi materialga tegishli.")
    try:
        payload = admin_schema.validate_item(kind, course, item_id, body.payload)
    except admin_schema.Invalid as exc:
        raise HTTPException(400, str(exc))
    try:
        revision = admin_store.save_override(item_id, kind, course, payload, body.revision)
    except admin_store.Conflict as exc:
        raise HTTPException(409, str(exc))
    content.load()
    return {"id": item_id, "kind": kind, "course": course, "revision": revision, "edited": True}


@router.get("/questions")
def admin_questions(response: Response, status: Literal["", "open", "answered"] = "",
                    page: int = Query(1, ge=1, le=10000), page_size: int = Query(30, ge=1, le=100),
                    _=Depends(require_admin)):
    _no_store(response)
    return admin_store.questions(None, status, page, page_size)


@router.post("/questions/{question_id}/answer")
def admin_answer(question_id: str, body: AnswerBody, _=Depends(require_admin)):
    record = admin_store.answer_question(question_id, body.answer.strip())
    if not record:
        raise HTTPException(404, "Savol topilmadi.")
    return record


# ----------------------------- students, payments, settings -----------------------------

def _expires(days: int) -> str | None:
    if days <= 0:
        return None
    return (datetime.now() + timedelta(days=days)).isoformat(timespec="seconds")


def _plan(plan_id: str) -> dict:
    for plan in db.get_setting("plans") or []:
        if plan.get("id") == plan_id:
            return plan
    return {}


@router.get("/students")
def admin_students(response: Response, _=Depends(require_admin)):
    _no_store(response)
    grouped: dict[str, list[dict]] = {}
    for row in db.all_results():
        grouped.setdefault(row["student_id"], []).append(row)
    students = []
    for student in db.list_students():
        results = grouped.get(student["id"], [])
        students.append({
            **student,
            "xp": scoring.xp_from_results(results),
            "lastActivity": results[0]["created_at"] if results else None,
        })
    return {"students": students}


@router.post("/students/{student_id}/access")
def admin_student_access(student_id: str, body: AccessBody, _=Depends(require_admin)):
    if not db.get_student(student_id):
        raise HTTPException(404, "O'quvchi topilmadi.")
    days = body.days or int(_plan(body.plan).get("days") or 0)
    db.set_student_access(student_id, body.access, body.plan, _expires(days) if body.access else None)
    return db.get_student(student_id)


@router.post("/students/{student_id}/password")
def admin_student_password(student_id: str, body: StudentPasswordBody, _=Depends(require_admin)):
    if not db.set_student_password(student_id, body.password):
        raise HTTPException(404, "O'quvchi topilmadi.")
    return {"ok": True}


@router.post("/students/{student_id}/phone")
def admin_student_phone(student_id: str, body: StudentPhoneBody, _=Depends(require_admin)):
    try:
        phone = db.normalize_phone(body.phone)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    existing = db.find_student_by_phone(phone)
    if existing and existing["id"] != student_id:
        raise HTTPException(409, "Bu telefon raqam boshqa o'quvchiga biriktirilgan.")
    if not db.set_student_phone(student_id, phone):
        raise HTTPException(404, "O'quvchi topilmadi.")
    return db.get_student(student_id)


@router.get("/payments")
def admin_payments(response: Response, status: Literal["", "pending", "approved", "rejected"] = "",
                   _=Depends(require_admin)):
    _no_store(response)
    students = {s["id"]: s for s in db.list_students()}
    return {
        "payments": [
            {**payment, "studentName": students.get(payment["student_id"], {}).get("name", ""),
             "studentPhone": students.get(payment["student_id"], {}).get("phone", "")}
            for payment in db.list_payments(status)
        ]
    }


@router.post("/payments/{payment_id}/review")
def admin_review_payment(payment_id: str, body: ReviewBody, _=Depends(require_admin)):
    payment = db.get_payment(payment_id)
    if not payment:
        raise HTTPException(404, "To'lov topilmadi.")
    record = db.review_payment(payment_id, body.status)
    if body.status == "approved":
        plan = _plan(payment["plan"])
        db.set_student_access(
            payment["student_id"], True, payment["plan"],
            _expires(int(plan.get("days") or 30)),
        )
    return record


@router.get("/settings")
def admin_settings(response: Response, _=Depends(require_admin)):
    _no_store(response)
    return {"plans": db.get_setting("plans"), "payment": db.get_setting("payment"),
            "gift": db.get_setting("gift")}


@router.put("/settings")
def admin_save_settings(body: SettingsBody, _=Depends(require_admin)):
    if body.plans is not None:
        for plan in body.plans:
            if not plan.get("id") or not plan.get("title"):
                raise HTTPException(400, "Har bir tarifda ID va nom bo'lishi kerak.")
        db.set_setting("plans", body.plans)
    if body.payment is not None:
        db.set_setting("payment", body.payment)
    if body.gift is not None:
        db.set_setting("gift", body.gift)
    return {"plans": db.get_setting("plans"), "payment": db.get_setting("payment"),
            "gift": db.get_setting("gift")}


_recent_questions: dict[str, list[float]] = {}


@qa_router.post("")
def ask_question(request: Request, body: QuestionBody):
    student = auth.require_student(request, body.student_id)
    now = time.time()
    stamps = [t for t in _recent_questions.get(body.student_id, []) if now - t < QUESTION_WINDOW]
    if len(stamps) >= QUESTION_LIMIT:
        raise HTTPException(429, "Bir daqiqada 5 ta savoldan ko'p yuborib bo'lmaydi.")
    stamps.append(now)
    _recent_questions[body.student_id] = stamps
    return admin_store.create_question(
        body.student_id, student["name"], body.title.strip(), body.body.strip(), body.context.strip()
    )


@qa_router.get("/{student_id}")
def my_questions(student_id: str, request: Request, page: int = Query(1, ge=1, le=10000),
                 page_size: int = Query(20, ge=1, le=100)):
    auth.require_student(request, student_id)
    return admin_store.questions(student_id, "", page, page_size)
