from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from backend import admin_api, admin_store, content, db, main  # noqa: E402

LIBRARY = Path(__file__).resolve().parent.parent / "content" / "library.sqlite3"
PASSWORD = "correct-horse-battery-1"

NEW_LESSON = {
    "id": "sat-custom-1",
    "course": "sat",
    "title": "Custom linear practice",
    "subtitle": "Admin qo'shgan dars",
    "section": "math",
    "skill": "sat-linear",
    "skillName": "Linear equations",
    "stage": 1,
    "order": 999,
    "minutes": 12,
    "explain": [{"type": "h", "text": "Kirish"}, {"type": "p", "text": "Izoh matni."}],
    "questions": [
        {"id": "q1", "type": "mcq", "prompt": "2x = 10, x = ?", "options": ["3", "5", "7"],
         "answer": 1, "explain": "Ikkiga bo'ling."},
        {"id": "q2", "type": "gap", "prompt": "3 + 4 = ?", "accepted": ["7", "seven"]},
    ],
}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(self.tmp.name)
        self._admin_path, self._learner_path = admin_store.DB_PATH, db.DB_PATH
        admin_store.DB_PATH = root / "admin.sqlite3"
        db.DB_PATH = root / "edu.db"
        admin_api._recent_questions.clear()
        self.client = TestClient(main.app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000))
        self.client.__enter__()
        self.addCleanup(self._teardown)

    def _teardown(self):
        self.client.__exit__(None, None, None)
        admin_store.DB_PATH, db.DB_PATH = self._admin_path, self._learner_path
        self.tmp.cleanup()

    def setup_admin(self):
        res = self.client.post("/api/admin/setup", json={"password": PASSWORD},
                               headers={"X-Admin-Request": "1"})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["csrf"]

    def login(self):
        res = self.client.post("/api/admin/login", json={"password": PASSWORD},
                               headers={"X-Admin-Request": "1"})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["csrf"]

    def student(self, name="Test o'quvchi"):
        res = self.client.post("/api/students", json={"name": name})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["id"]


class AuthTests(Base):
    def test_setup_only_from_this_computer(self):
        remote = TestClient(main.app, base_url="http://example.test", client=("203.0.113.5", 1234))
        with remote:
            status = remote.get("/api/admin/status").json()
            self.assertFalse(status["configured"])
            self.assertFalse(status["canSetup"])
            res = remote.post("/api/admin/setup", json={"password": PASSWORD},
                              headers={"X-Admin-Request": "1"})
            self.assertEqual(res.status_code, 403)
        self.assertFalse(admin_store.is_configured())

    def test_setup_requires_admin_header_and_strong_password(self):
        self.assertEqual(self.client.post("/api/admin/setup", json={"password": PASSWORD}).status_code, 403)
        self.assertEqual(self.client.post("/api/admin/setup", json={"password": "short"},
                                          headers={"X-Admin-Request": "1"}).status_code, 422)
        self.assertFalse(admin_store.is_configured())

    def test_setup_then_login_logout(self):
        csrf = self.setup_admin()
        self.assertTrue(csrf)
        self.assertEqual(self.client.post("/api/admin/setup", json={"password": PASSWORD},
                                          headers={"X-Admin-Request": "1"}).status_code, 409)
        status = self.client.get("/api/admin/status").json()
        self.assertTrue(status["configured"] and status["authenticated"])
        self.assertEqual(self.client.get("/api/admin/items").status_code, 200)
        self.assertEqual(self.client.post("/api/admin/logout", headers={
            "X-Admin-Request": "1", "X-CSRF-Token": csrf}).status_code, 200)
        self.assertFalse(self.client.get("/api/admin/status").json()["authenticated"])
        self.assertEqual(self.client.get("/api/admin/items").status_code, 401)
        self.login()

    def test_wrong_password_is_rate_limited(self):
        self.setup_admin()
        for _ in range(admin_store.FAILURE_LIMIT):
            res = self.client.post("/api/admin/login", json={"password": "wrong-password-12"},
                                   headers={"X-Admin-Request": "1"})
            self.assertEqual(res.status_code, 401)
        blocked = self.client.post("/api/admin/login", json={"password": PASSWORD},
                                   headers={"X-Admin-Request": "1"})
        self.assertEqual(blocked.status_code, 429)

    def test_mutations_need_csrf_and_same_origin(self):
        csrf = self.setup_admin()
        body = {"payload": NEW_LESSON, "revision": 0}
        self.assertEqual(self.client.put("/api/admin/item/lesson/sat-custom-1", json=body,
                                         headers={"X-Admin-Request": "1"}).status_code, 403)
        self.assertEqual(self.client.put("/api/admin/item/lesson/sat-custom-1", json=body, headers={
            "X-Admin-Request": "1", "X-CSRF-Token": csrf,
            "Origin": "http://evil.test"}).status_code, 403)
        self.assertEqual(self.client.put("/api/admin/item/lesson/sat-custom-1", json=body, headers={
            "X-Admin-Request": "1", "X-CSRF-Token": csrf,
            "Sec-Fetch-Site": "cross-site"}).status_code, 403)
        self.assertEqual(self.client.put("/api/admin/item/lesson/sat-custom-1", json=body, headers={
            "X-Admin-Request": "1", "X-CSRF-Token": csrf}).status_code, 200)


class ContentTests(Base):
    def setUp(self):
        super().setUp()
        self.csrf = self.setup_admin()
        self.headers = {"X-Admin-Request": "1", "X-CSRF-Token": self.csrf}

    def test_new_lesson_is_learnable_and_hides_answers(self):
        res = self.client.put("/api/admin/item/lesson/sat-custom-1",
                              json={"payload": NEW_LESSON, "revision": 0}, headers=self.headers)
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["revision"], 1)

        lesson = self.client.get("/api/lesson/sat-custom-1").json()
        self.assertEqual(lesson["title"], "Custom linear practice")
        for q in lesson["questions"]:
            self.assertNotIn("answer", q)
            self.assertNotIn("accepted", q)
            self.assertNotIn("explain", q)

        catalog = self.client.get("/api/catalog").json()
        sat = next(c for c in catalog["courses"] if c["id"] == "sat")
        self.assertIn("sat-custom-1", [l["id"] for l in sat["lessons"]])

        sid = self.student()
        submit = self.client.post("/api/lesson/sat-custom-1/submit", json={
            "student_id": sid, "answers": {"q1": 1, "q2": "7"}, "duration": 30})
        self.assertEqual(submit.status_code, 200, submit.text)
        self.assertEqual(submit.json()["correct"], 2)
        self.assertEqual(submit.json()["pct"], 100)

    def test_admin_sees_answers_and_revisions_conflict(self):
        self.client.put("/api/admin/item/lesson/sat-custom-1",
                        json={"payload": NEW_LESSON, "revision": 0}, headers=self.headers)
        item = self.client.get("/api/admin/item/lesson/sat-custom-1").json()
        self.assertEqual(item["revision"], 1)
        self.assertEqual(item["payload"]["questions"][0]["answer"], 1)

        edited = {**NEW_LESSON, "title": "Yangilangan sarlavha"}
        stale = self.client.put("/api/admin/item/lesson/sat-custom-1",
                                json={"payload": edited, "revision": 0}, headers=self.headers)
        self.assertEqual(stale.status_code, 409)
        fresh = self.client.put("/api/admin/item/lesson/sat-custom-1",
                                json={"payload": edited, "revision": 1}, headers=self.headers)
        self.assertEqual(fresh.status_code, 200)
        self.assertEqual(fresh.json()["revision"], 2)
        self.assertEqual(self.client.get("/api/lesson/sat-custom-1").json()["title"],
                         "Yangilangan sarlavha")

    def test_invalid_content_is_rejected(self):
        broken = {**NEW_LESSON, "questions": []}
        res = self.client.put("/api/admin/item/lesson/sat-custom-1",
                              json={"payload": broken, "revision": 0}, headers=self.headers)
        self.assertEqual(res.status_code, 400)
        no_answer = {**NEW_LESSON, "questions": [{"id": "q1", "type": "mcq", "prompt": "x?",
                                                 "options": ["a", "b"]}]}
        res = self.client.put("/api/admin/item/lesson/sat-custom-1",
                              json={"payload": no_answer, "revision": 0}, headers=self.headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get("/api/lesson/sat-custom-1").status_code, 404)

    def test_built_mock_can_be_edited(self):
        catalog = self.client.get("/api/catalog").json()
        sat = next(c for c in catalog["courses"] if c["id"] == "sat")
        mock_id = sat["mocks"][0]["id"]
        item = self.client.get(f"/api/admin/item/mock/{mock_id}").json()
        payload = item["payload"]
        payload["title"] = "Admin tahrirlagan mock"
        res = self.client.put(f"/api/admin/item/mock/{mock_id}",
                              json={"payload": payload, "revision": item["revision"]}, headers=self.headers)
        self.assertEqual(res.status_code, 200, res.text)
        safe = self.client.get(f"/api/mock/{mock_id}").json()
        self.assertEqual(safe["title"], "Admin tahrirlagan mock")
        for section in safe["sections"]:
            for q in section["questions"]:
                self.assertNotIn("answer", q)

    def test_overrides_survive_reload_and_keep_learner_tables(self):
        self.client.put("/api/admin/item/lesson/sat-custom-1",
                        json={"payload": NEW_LESSON, "revision": 0}, headers=self.headers)
        content.load()
        self.assertEqual(self.client.get("/api/lesson/sat-custom-1").json()["title"],
                         "Custom linear practice")
        conn = db.connect()
        try:
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        finally:
            conn.close()
        self.assertIn("students", tables)
        self.assertNotIn("content_overrides", tables)
        self.assertNotIn("admin_config", tables)


class QuestionTests(Base):
    def setUp(self):
        super().setUp()
        self.csrf = self.setup_admin()
        self.headers = {"X-Admin-Request": "1", "X-CSRF-Token": self.csrf}
        self.sid = self.student()

    def test_student_asks_and_admin_answers(self):
        res = self.client.post("/api/questions", json={
            "student_id": self.sid, "title": "Listening qiyin",
            "body": "IELTS listening bo'limida raqamlarni eshitib qololmayapman.",
            "context": "ielts listening"})
        self.assertEqual(res.status_code, 200, res.text)
        qid = res.json()["id"]

        mine = self.client.get(f"/api/questions/{self.sid}").json()
        self.assertEqual(mine["total"], 1)
        self.assertEqual(mine["items"][0]["answer"], "")

        self.assertEqual(self.client.get("/api/admin/questions").status_code, 200)
        open_list = self.client.get("/api/admin/questions?status=open").json()
        self.assertEqual(open_list["total"], 1)

        answer = self.client.post(f"/api/admin/questions/{qid}/answer",
                                  json={"answer": "Raqamlarni oldindan yozib oling."},
                                  headers=self.headers)
        self.assertEqual(answer.status_code, 200, answer.text)
        self.assertTrue(answer.json()["answered_at"])
        self.assertEqual(self.client.get("/api/admin/questions?status=open").json()["total"], 0)
        self.assertIn("Raqamlarni", self.client.get(f"/api/questions/{self.sid}").json()["items"][0]["answer"])

    def test_other_students_cannot_see_questions(self):
        self.client.post("/api/questions", json={
            "student_id": self.sid, "title": "Savol", "body": "Matn yetarli uzun."})
        other = self.student("Boshqa o'quvchi")
        self.assertEqual(self.client.get(f"/api/questions/{other}").json()["total"], 0)

    def test_question_rate_limit_and_validation(self):
        for _ in range(admin_api.QUESTION_LIMIT):
            res = self.client.post("/api/questions", json={
                "student_id": self.sid, "title": "Savol", "body": "Matn yetarli uzun."})
            self.assertEqual(res.status_code, 200, res.text)
        blocked = self.client.post("/api/questions", json={
            "student_id": self.sid, "title": "Savol", "body": "Matn yetarli uzun."})
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(self.client.post("/api/questions", json={
            "student_id": "nope", "title": "Savol", "body": "Matn yetarli uzun."}).status_code, 404)
        self.assertEqual(self.client.post("/api/questions", json={
            "student_id": self.sid, "title": "ab", "body": "qisqa"}).status_code, 422)


def main_test():
    before = LIBRARY.stat().st_mtime_ns
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    after = LIBRARY.stat().st_mtime_ns
    if before != after:
        print("FAIL: content/library.sqlite3 was modified")
        return 1
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main_test())
