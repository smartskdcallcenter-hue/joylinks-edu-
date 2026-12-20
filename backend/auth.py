"""Student authentication and paid-access helpers shared by the API routers."""
from __future__ import annotations

from fastapi import HTTPException, Request

from . import db


def student_from_request(request: Request) -> dict | None:
    token = (request.headers.get("x-student-token") or "").strip()
    if not token:
        return None
    sid = db.session_student(token)
    return db.get_student(sid) if sid else None


def require_student(request: Request, student_id: str) -> dict:
    student = student_from_request(request)
    if not student or student["id"] != (student_id or ""):
        raise HTTPException(401, "Sessiya topilmadi. Qaytadan kiring.")
    return student


def has_access(student: dict) -> bool:
    """Paid access is granted by the admin and may expire with the subscription."""
    if not student.get("access"):
        return False
    expires = (student.get("expires_at") or "").strip()
    return not expires or expires > db.now_iso()
