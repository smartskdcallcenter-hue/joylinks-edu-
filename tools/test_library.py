"""SQL library regression tests.

Run after the library build: .venv/Scripts/python.exe tools/test_library.py
Only the content database is read (mode=ro). TestClient deliberately does not
enter lifespan; learner database access is forbidden, including initialization.
"""
from __future__ import annotations

import sys

# Running this standalone test must not create bytecode in backend or packages.
sys.dont_write_bytecode = True

import json
import math
import sqlite3
import unittest
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "content" / "library.sqlite3"
sys.path.insert(0, str(ROOT))

QUESTION_SECRETS = {"answer", "answers", "accepted", "explain", "explanation", "explanations"}
WRITING_SECRETS = {"model", "band"}


class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DATABASE.is_file():
            raise unittest.SkipTest(f"SQL library not built; tests not run: {DATABASE}")

        resources = ExitStack()
        cls.addClassCleanup(resources.close)
        from backend import content, db, library

        # Guards are installed before importing the app or loading any content.
        # No TestClient context manager: it would run lifespan and init_db().
        for name in ("connect", "init_db"):
            resources.enter_context(patch.object(
                db, name, side_effect=AssertionError("Learner database access is forbidden in library tests")
            ))
        resources.enter_context(patch.object(content, "_STATE", {
            "courses": {}, "skills": {}, "writingPrompts": [], "speaking": {},
        }))
        from fastapi.testclient import TestClient
        from backend.main import app

        cls.content, cls.library = content, library
        cls.conn = sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)
        resources.callback(cls.conn.close)
        cls.conn.row_factory = sqlite3.Row
        cls.words = [dict(row) for row in cls.conn.execute(
            "SELECT id, word, level, frequency FROM words"
        )]
        cls.senses = [dict(row) for row in cls.conn.execute(
            "SELECT id, word_id, pos, definition, examples FROM senses ORDER BY rank, id"
        )]
        cls.synonyms = [dict(row) for row in cls.conn.execute(
            "SELECT sense_id, word FROM synonyms ORDER BY rank, word"
        )]
        cls.by_word, cls.by_sense = defaultdict(list), defaultdict(list)
        for sense in cls.senses:
            cls.by_word[sense["word_id"]].append(sense)
        for synonym in cls.synonyms:
            cls.by_sense[synonym["sense_id"]].append(synonym["word"])
        cls.documents = {row["name"]: json.loads(row["payload"]) for row in cls.conn.execute(
            "SELECT name, payload FROM documents"
        )}
        content.load()
        cls.client = TestClient(app)
        resources.callback(cls.client.close)

    def get_json(self, path, **params):
        response = self.client.get(path, params=params)
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.json()

    def assert_page(self, result, *, q="", level="", pos="", page=1, page_size=24):
        # Python prefix matching is an independent oracle, not a second LIKE query.
        prefix = q.strip().casefold()
        expected = [word for word in self.words
                    if word["word"].casefold().startswith(prefix)
                    and (not level or word["level"] == level)
                    and (not pos or any(s["pos"] == pos for s in self.by_word[word["id"]]))]
        expected.sort(key=(lambda w: w["word"].casefold()) if prefix else
                      (lambda w: (-w["frequency"], w["word"].casefold())))
        pages = max(1, math.ceil(len(expected) / page_size))
        current = min(page, pages)
        self.assertEqual({key: result[key] for key in ("total", "page", "pages", "pageSize")}, {
            "total": len(expected), "page": current, "pages": pages, "pageSize": page_size,
        })
        selected = expected[(current - 1) * page_size:current * page_size]
        self.assertEqual(len(result["items"]), len(selected))
        for actual, word in zip(result["items"], selected):
            senses = [{**sense, "examples": json.loads(sense["examples"]),
                       "synonyms": self.by_sense[sense["id"]]}
                      for sense in self.by_word[word["id"]] if not pos or sense["pos"] == pos]
            self.assertTrue(senses, word["word"])
            self.assertEqual(actual, {**word, "senses": senses})

    def assert_no_keys(self, value, forbidden):
        if isinstance(value, dict):
            self.assertFalse(forbidden.intersection(value), forbidden.intersection(value))
            for child in value.values():
                self.assert_no_keys(child, forbidden)
        elif isinstance(value, list):
            for child in value:
                self.assert_no_keys(child, forbidden)

    def raw_items(self, course, kind):
        return self.documents[f"{course}_{kind}.json"][kind]

    def test_database_integrity_and_unique_words(self):
        self.assertEqual([row[0] for row in self.conn.execute("PRAGMA integrity_check")], ["ok"])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertGreaterEqual(len(self.words), 10000)
        normalized = [word["word"].strip().casefold() for word in self.words]
        self.assertNotIn("", normalized)
        self.assertEqual(len(normalized), len(set(normalized)))
        self.assertEqual(len(self.words), len({word["id"] for word in self.words}))
        self.assertEqual({word["id"] for word in self.words}, set(self.by_word),
                         "Every word must have a sense; senses must not be orphaned")

    def test_every_sense_has_definition_and_distinct_synonyms(self):
        words = {word["id"]: word["word"].casefold() for word in self.words}
        self.assertTrue(self.senses)
        self.assertEqual({sense["id"] for sense in self.senses}, set(self.by_sense),
                         "Every sense needs synonyms; synonyms must not be orphaned")
        for sense in self.senses:
            with self.subTest(sense=sense["id"]):
                self.assertIsInstance(sense["definition"], str)
                self.assertTrue(sense["definition"].strip())
                examples = json.loads(sense["examples"])
                self.assertIsInstance(examples, list)
                self.assertTrue(all(isinstance(example, str) for example in examples))
                synonyms = [word.strip().casefold() for word in self.by_sense[sense["id"]]]
                self.assertTrue(synonyms)
                self.assertNotIn("", synonyms)
                self.assertEqual(len(synonyms), len(set(synonyms)))
                self.assertNotIn(words[sense["word_id"]], synonyms)

    def test_frequency_levels_and_parts_of_speech(self):
        self.assertEqual({word["level"] for word in self.words}, {"common", "intermediate", "advanced"})
        self.assertEqual({sense["pos"] for sense in self.senses}, {"n", "v", "a", "r"})
        for word in self.words:
            with self.subTest(word=word["word"]):
                frequency = word["frequency"]
                self.assertIsInstance(frequency, (int, float))
                self.assertTrue(math.isfinite(frequency))
                self.assertGreaterEqual(frequency, 2.5)
                expected = "common" if frequency >= 4.5 else "intermediate" if frequency >= 3.5 else "advanced"
                self.assertEqual(word["level"], expected)

    def test_default_search_order_and_sense_payload(self):
        self.assert_page(self.get_json("/api/vocabulary"))
        self.assert_page(self.get_json("/api/vocabulary", q="   "), q="   ")

    def test_prefix_search_is_case_insensitive_and_trimmed(self):
        for prefix in ("con", "re", "a"):
            with self.subTest(prefix=prefix):
                baseline = self.get_json("/api/vocabulary", q=prefix)
                self.assertGreater(baseline["total"], 0)
                self.assert_page(baseline, q=prefix)
                for query in (prefix.upper(), prefix.title(), f"  {prefix.upper()}  "):
                    self.assertEqual(self.get_json("/api/vocabulary", q=query), baseline)
                second = self.get_json("/api/vocabulary", q=prefix, page=2)
                self.assert_page(second, q=prefix, page=2)
                if baseline["pages"] > 1:
                    self.assertTrue({w["id"] for w in baseline["items"]}.isdisjoint(
                        w["id"] for w in second["items"]))

    def test_wildcards_and_sql_injection_are_literal_no_matches(self):
        queries = ("%", "_", "con%", "con_", "%con", "_con", "\\", "con\\%", "con\\_",
                   "' OR 1=1 --", "%' OR 1=1 --", "con' OR '1'='1", "'; DROP TABLE words; --")
        for query in queries:
            with self.subTest(query=query):
                result = self.get_json("/api/vocabulary", q=query, page=100000)
                self.assertEqual(result, {"items": [], "total": 0, "page": 1, "pages": 1, "pageSize": 24})
        # A destructive-looking input must not change the content or break later searches.
        self.assertEqual(self.conn.execute("SELECT count(*) FROM words").fetchone()[0], len(self.words))
        self.assert_page(self.get_json("/api/vocabulary"))

    def test_level_pos_and_combined_filters(self):
        combinations = [{"level": level} for level in ("common", "intermediate", "advanced")]
        combinations += [{"pos": pos} for pos in ("n", "v", "a", "r")]
        combinations += [{"level": level, "pos": pos} for level in ("common", "intermediate", "advanced")
                         for pos in ("n", "v", "a", "r")]
        combinations += [{"q": "re", "level": "common", "pos": "v"}]
        for params in combinations:
            with self.subTest(**params):
                result = self.get_json("/api/vocabulary", **params)
                self.assertGreater(result["total"], 0)
                self.assert_page(result, **params)
        self.assert_page(self.get_json("/api/vocabulary", level="", pos=""))

    def test_pagination_disjoint_and_upper_page_clamped(self):
        for size in (1, 24, 60):
            with self.subTest(page_size=size):
                first = self.get_json("/api/vocabulary", page_size=size)
                second = self.get_json("/api/vocabulary", page=2, page_size=size)
                self.assert_page(first, page_size=size)
                self.assert_page(second, page=2, page_size=size)
                self.assertTrue({w["id"] for w in first["items"]}.isdisjoint(
                    w["id"] for w in second["items"]))
                last = self.get_json("/api/vocabulary", page=first["pages"], page_size=size)
                self.assert_page(last, page=first["pages"], page_size=size)
                clamped = self.get_json("/api/vocabulary", page=100000, page_size=size)
                self.assertEqual(clamped, last)
                self.assertGreater(len(last["items"]), 0)
                self.assertLessEqual(len(last["items"]), size)
        empty_query = "zzzzzzzznoheadword"
        empty = self.get_json("/api/vocabulary", q=empty_query, page=100000, page_size=60)
        self.assertEqual(empty, {"items": [], "total": 0, "page": 1, "pages": 1, "pageSize": 60})

    def test_invalid_query_values_return_422(self):
        cases = {
            "page": ("", "0", "-1", "100001", "abc", "1.5"),
            "page_size": ("", "0", "-1", "61", "abc", "1.5"),
            "level": ("beginner", "COMMON", "' OR 1=1 --"),
            "pos": ("noun", "s", "N", "' OR 1=1 --"),
            "q": ("a" * 81,),
        }
        for parameter, values in cases.items():
            for value in values:
                with self.subTest(parameter=parameter, value=value):
                    response = self.client.get("/api/vocabulary", params={parameter: value})
                    self.assertEqual(response.status_code, 422, response.text[:500])
                    self.assertTrue(any(error["loc"] == ["query", parameter]
                                        for error in response.json()["detail"]))
        self.assertEqual(self.client.get("/api/vocabulary", params={"q": "a" * 80}).status_code, 200)

    def test_stats_match_database(self):
        metadata = {row["key"]: json.loads(row["value"]) for row in self.conn.execute(
            "SELECT key, value FROM metadata"
        )}
        expected = {table: self.conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                    for table in ("words", "senses", "synonyms", "questions")}
        expected.update({
            "items": dict(self.conn.execute("SELECT kind, count(*) FROM learning_items GROUP BY kind")),
            "levels": dict(Counter(word["level"] for word in self.words)),
            "sources": metadata.get("sources", []),
            "selection": metadata.get("selection", ""),
            "version": metadata.get("version", ""),
        })
        self.assertEqual(self.get_json("/api/library/stats"), expected)
        self.assertEqual(self.library.stats(), expected)
        self.assertEqual(expected["items"]["lesson"], 100)
        self.assertEqual(expected["items"]["mock"], 104)
        self.assertEqual(sum(expected["levels"].values()), expected["words"])

    def test_catalog_counts_and_question_counts(self):
        catalog = self.get_json("/api/catalog")
        self.assertEqual(len(catalog["courses"]), 2)
        self.assertEqual({course["id"] for course in catalog["courses"]}, {"sat", "ielts"})
        mock_ids, lesson_ids = [], []
        for course in catalog["courses"]:
            course_id = course["id"]
            lessons = {item["id"]: item for item in self.raw_items(course_id, "lessons")}
            mocks = {item["id"]: item for item in self.raw_items(course_id, "mocks")}
            with self.subTest(course=course_id):
                self.assertEqual(len(course["lessons"]), 50)
                self.assertEqual({item["id"] for item in course["lessons"]}, set(lessons))
                self.assertEqual({item["id"] for item in course["mocks"]}, set(mocks))
                for lesson in course["lessons"]:
                    lesson_ids.append(lesson["id"])
                    self.assertEqual(lesson["questionCount"], len(lessons[lesson["id"]]["questions"]))
                for mock in course["mocks"]:
                    mock_ids.append(mock["id"])
                    raw = mocks[mock["id"]]
                    self.assertEqual(mock["questionCount"], sum(len(section.get("questions", []))
                                                               for section in raw.get("sections", [])))
                    self.assertEqual(len(mock["writingTasks"]), len(raw.get("writing", [])))
                    self.assert_no_keys(mock, QUESTION_SECRETS | WRITING_SECRETS)
        self.assertEqual(len(lesson_ids), len(set(lesson_ids)))
        self.assertEqual(len(mock_ids), 104)
        self.assertEqual(len(mock_ids), len(set(mock_ids)))
        self.assert_no_keys(catalog["writingPrompts"], {"model"})

    def test_all_lesson_endpoints_hide_question_secrets(self):
        seen = set()
        count = 0
        for course in ("sat", "ielts"):
            for raw in self.raw_items(course, "lessons"):
                with self.subTest(lesson=raw["id"]):
                    safe = self.get_json(f"/api/lesson/{raw['id']}")
                    self.assertEqual(safe["id"], raw["id"])
                    self.assertEqual(len(safe["questions"]), len(raw["questions"]))
                    self.assert_no_keys(safe["questions"], QUESTION_SECRETS)
                    for question, original in zip(safe["questions"], raw["questions"]):
                        seen.update(QUESTION_SECRETS.intersection(original))
                        self.assertEqual(question, {k: v for k, v in original.items() if k not in QUESTION_SECRETS})
                    # Lesson-level teaching explanations are not answer explanations.
                    if "explain" in raw:
                        self.assertEqual(safe["explain"], raw["explain"])
                    self.assertEqual(self.content.get_lesson(raw["id"])[1], raw)
                    count += 1
        self.assertEqual(count, 100)
        self.assertTrue({"answer", "accepted", "explain"}.issubset(seen))

    def test_all_mock_endpoints_hide_question_and_writing_secrets(self):
        seen, writing_count, count = set(), 0, 0
        for course in ("sat", "ielts"):
            for raw in self.raw_items(course, "mocks"):
                with self.subTest(mock=raw["id"]):
                    safe = self.get_json(f"/api/mock/{raw['id']}")
                    self.assertEqual(safe["id"], raw["id"])
                    self.assertEqual(len(safe.get("sections", [])), len(raw.get("sections", [])))
                    for section, original in zip(safe.get("sections", []), raw.get("sections", [])):
                        self.assertEqual(section["id"], original["id"])
                        self.assert_no_keys(section["questions"], QUESTION_SECRETS)
                        expected = [{k: v for k, v in q.items() if k not in QUESTION_SECRETS}
                                    for q in original.get("questions", [])]
                        self.assertEqual(section["questions"], expected)
                        for question in original.get("questions", []):
                            seen.update(QUESTION_SECRETS.intersection(question))
                    self.assert_no_keys(safe.get("writing", []), WRITING_SECRETS)
                    expected_writing = [{k: v for k, v in task.items() if k not in WRITING_SECRETS}
                                        for task in raw.get("writing", [])]
                    self.assertEqual(safe.get("writing", []), expected_writing)
                    writing_count += len(expected_writing)
                    self.assertEqual(self.content.get_mock(raw["id"])[1], raw)
                    count += 1
        self.assertEqual(count, 104)
        self.assertGreater(writing_count, 0)
        self.assertTrue({"answer", "accepted", "explain"}.issubset(seen))

    def test_writing_band_and_model_are_hidden_when_present(self):
        # Some authored tasks omit band. Exercise both secrets non-vacuously,
        # patching only in-memory state, never the content files or learner DB.
        raw = {"id": "test-redaction", "sections": [], "writing": [{
            "id": "task-redaction", "task": 2, "prompt": "Test prompt", "minWords": 250,
            "model": "Private model answer", "band": 9,
        }]}
        state = {"courses": {"ielts": {"name": "IELTS", "mocks": [raw]}}}
        with patch.object(self.content, "_STATE", state):
            safe = self.get_json("/api/mock/test-redaction")
            self.assertEqual(safe["writing"], [{
                "id": "task-redaction", "task": 2, "prompt": "Test prompt", "minWords": 250,
            }])
            self.assertEqual(raw["writing"][0]["model"], "Private model answer")
            self.assertEqual(raw["writing"][0]["band"], 9)

    def test_unknown_lesson_and_mock_return_404(self):
        for kind in ("lesson", "mock"):
            with self.subTest(kind=kind):
                self.assertEqual(self.client.get(f"/api/{kind}/__does_not_exist__").status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
