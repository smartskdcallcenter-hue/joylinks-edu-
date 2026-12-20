from __future__ import annotations

import json
import random
import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "content" / "library.sqlite3"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def documents() -> dict:
    with closing(connect()) as conn:
        return {row["name"]: json.loads(row["payload"]) for row in conn.execute(
            "SELECT name, payload FROM documents"
        )}


def stats() -> dict:
    with closing(connect()) as conn:
        meta = {row["key"]: json.loads(row["value"]) for row in conn.execute("SELECT key, value FROM metadata")}
        levels = dict(conn.execute("SELECT level, count(*) FROM words GROUP BY level").fetchall())
        counts = dict(conn.execute("SELECT kind, count(*) FROM learning_items GROUP BY kind").fetchall())
        return {
            "words": conn.execute("SELECT count(*) FROM words").fetchone()[0],
            "senses": conn.execute("SELECT count(*) FROM senses").fetchone()[0],
            "synonyms": conn.execute("SELECT count(*) FROM synonyms").fetchone()[0],
            "questions": conn.execute("SELECT count(*) FROM questions").fetchone()[0],
            "items": counts,
            "levels": levels,
            "sources": meta.get("sources", []),
            "selection": meta.get("selection", ""),
            "version": meta.get("version", ""),
        }


def search(q: str = "", level: str = "", pos: str = "", page: int = 1, page_size: int = 24) -> dict:
    clauses, args = [], []
    q = q.strip().lower()
    if q:
        clauses.append("w.word LIKE ? ESCAPE '\\'")
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        args.append(escaped + "%")
    if level:
        clauses.append("w.level = ?")
        args.append(level)
    if pos:
        clauses.append("EXISTS (SELECT 1 FROM senses sp WHERE sp.word_id = w.id AND sp.pos = ?)")
        args.append(pos)
    where = " AND ".join(clauses) or "1 = 1"
    with closing(connect()) as conn:
        total = conn.execute(f"SELECT count(*) FROM words w WHERE {where}", args).fetchone()[0]
        pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, pages)
        order = "w.word COLLATE NOCASE" if q else "w.frequency DESC, w.word COLLATE NOCASE"
        rows = conn.execute(
            f"SELECT w.id, w.word, w.level, w.frequency FROM words w WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
            [*args, page_size, (page - 1) * page_size],
        ).fetchall()
        items = [dict(row) for row in rows]
        if items:
            ids = [w["id"] for w in items]
            placeholders = ",".join("?" for _ in ids)
            senses = conn.execute(
                f"SELECT id, word_id, pos, definition, examples FROM senses WHERE word_id IN ({placeholders}) ORDER BY rank, id",
                ids,
            ).fetchall()
            synonyms = conn.execute(
                f"SELECT y.sense_id, y.word FROM synonyms y JOIN senses s ON s.id = y.sense_id "
                f"WHERE s.word_id IN ({placeholders}) ORDER BY y.rank, y.word",
                ids,
            ).fetchall()
            by_sense = {}
            for syn in synonyms:
                by_sense.setdefault(syn["sense_id"], []).append(syn["word"])
            by_word = {}
            for row in senses:
                sense = dict(row)
                sense["examples"] = json.loads(sense["examples"])
                sense["synonyms"] = by_sense.get(sense["id"], [])
                if not pos or sense["pos"] == pos:
                    by_word.setdefault(sense["word_id"], []).append(sense)
            for word in items:
                word["senses"] = by_word.get(word["id"], [])
    return {"items": items, "total": total, "page": page, "pages": pages, "pageSize": page_size}


def senses_by_ids(ids: list[int]) -> dict[int, dict]:
    if not ids:
        return {}
    placeholders = ",".join("?" for _ in ids)
    with closing(connect()) as conn:
        rows = conn.execute(
            f"SELECT s.id, w.word, s.definition, s.examples FROM senses s"
            f" JOIN words w ON w.id = s.word_id WHERE s.id IN ({placeholders})",
            ids,
        ).fetchall()
    return {
        row["id"]: {
            "word": row["word"],
            "definition": row["definition"],
            "examples": json.loads(row["examples"]),
        }
        for row in rows
    }


def game_sentences(count: int = 6) -> list[dict]:
    """Word-order puzzles built from real example sentences; the answer stays on the server."""
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT s.id, w.word, s.examples FROM senses s JOIN words w ON w.id = s.word_id"
            " WHERE s.examples != '[]' ORDER BY RANDOM() LIMIT 500"
        ).fetchall()
    items, seen = [], set()
    for row in rows:
        for index, sentence in enumerate(json.loads(row["examples"])):
            words = sentence.split()
            if not 5 <= len(words) <= 12 or sentence in seen:
                continue
            seen.add(sentence)
            tokens = words[:]
            random.shuffle(tokens)
            items.append({"id": f"{row['id']}:{index}", "word": row["word"], "tokens": tokens})
            break
        if len(items) >= count:
            break
    return items


def game_words(count: int = 6) -> list[dict]:
    """Definition puzzles: one correct meaning plus three distractors."""
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT s.id, w.word, s.definition FROM senses s JOIN words w ON w.id = s.word_id"
            " ORDER BY RANDOM() LIMIT ?",
            (count * 5,),
        ).fetchall()
    picked = rows[:count]
    pool = [row["definition"] for row in rows[count:]]
    items = []
    for row in picked:
        options = [row["definition"], *random.sample(pool, min(3, len(pool)))]
        random.shuffle(options)
        items.append({"id": str(row["id"]), "word": row["word"], "options": options})
    return items
