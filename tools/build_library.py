from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import sqlite3
import urllib.request
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DATABASE = CONTENT / "library.sqlite3"
ARCHIVE = ROOT / "tools" / ".cache" / "corpora" / "wordnet.zip"
LICENSES = ROOT / "static" / "licenses"
WORDNET_URL = "https://raw.githubusercontent.com/nltk/nltk_data/96f9b3252457a2b97e52aec64c3dfceeb5c312d5/packages/corpora/wordnet.zip"
WORDNET_SHA256 = "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59"
DOCUMENTS = ("sat_lessons.json", "sat_mocks.json", "ielts_lessons.json", "ielts_mocks.json", "speaking.json")
EXCLUDED_DOMAINS = {"noun.animal", "noun.plant", "noun.substance"}
EXCLUDED_LABELS = re.compile(r"\b(obsolete|archaic|vulgar|offensive|derogatory|racial slur|ethnic slur|slang term for)\b", re.I)
HEADWORD = re.compile(r"[a-z]{3,}")

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE documents (name TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE learning_items (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, course TEXT NOT NULL, source_id TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(kind, course, source_id));
CREATE TABLE questions (id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES learning_items(id), section TEXT NOT NULL, source_id TEXT NOT NULL, payload TEXT NOT NULL);
CREATE INDEX questions_item ON questions(item_id);
CREATE TABLE words (id INTEGER PRIMARY KEY, word TEXT NOT NULL UNIQUE COLLATE NOCASE, frequency REAL NOT NULL, level TEXT NOT NULL CHECK(level IN ('common','intermediate','advanced')));
CREATE INDEX words_frequency ON words(frequency DESC, word COLLATE NOCASE);
CREATE INDEX words_level_frequency ON words(level, frequency DESC, word COLLATE NOCASE);
CREATE TABLE senses (id INTEGER PRIMARY KEY, word_id INTEGER NOT NULL REFERENCES words(id), pos TEXT NOT NULL CHECK(pos IN ('n','v','a','r')), definition TEXT NOT NULL, examples TEXT NOT NULL, rank INTEGER NOT NULL, source_id TEXT NOT NULL, UNIQUE(word_id, source_id));
CREATE INDEX senses_word_pos ON senses(word_id, pos);
CREATE TABLE synonyms (sense_id INTEGER NOT NULL REFERENCES senses(id), word TEXT NOT NULL, rank INTEGER NOT NULL, PRIMARY KEY(sense_id, word));
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def import_documents(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM questions")
    conn.execute("DELETE FROM learning_items")
    conn.execute("DELETE FROM documents")
    hashes = {}
    for name in DOCUMENTS:
        raw = (CONTENT / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        doc = json.loads(raw)
        conn.execute("INSERT INTO documents VALUES (?, ?)", (name, encode(doc)))
        course = doc.get("course", "ielts")
        for key, kind in (("lessons", "lesson"), ("mocks", "mock"), ("writingPrompts", "writing"), ("topics", "speaking")):
            for item in doc.get(key, []):
                item_id = conn.execute(
                    "INSERT INTO learning_items(kind,course,source_id,payload) VALUES (?,?,?,?)",
                    (kind, course, item["id"], encode(item)),
                ).lastrowid
                sections = item.get("sections", []) if kind == "mock" else [item]
                for section in sections:
                    for index, question in enumerate(section.get("questions", [])):
                        if not isinstance(question, dict):
                            continue
                        conn.execute(
                            "INSERT INTO questions(item_id,section,source_id,payload) VALUES (?,?,?,?)",
                            (item_id, section.get("id", ""), question.get("id", str(index)), encode(question)),
                        )
    conn.execute("INSERT OR REPLACE INTO metadata VALUES (?,?)", ("documentHashes", encode(hashes)))


def sync_documents() -> None:
    if not DATABASE.is_file():
        raise FileNotFoundError("Build the SQL library first: python tools/build_library.py")
    with closing(sqlite3.connect(DATABASE)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON")
        import_documents(conn)
    print("SQL course documents updated; vocabulary and learner data preserved.")


def build() -> None:
    for package, version in (("nltk", "3.9.2"), ("wordfreq", "3.1.1")):
        if importlib.metadata.version(package) != version:
            raise RuntimeError(f"Build requires {package}=={version}")
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists():
        with urllib.request.urlopen(WORDNET_URL, timeout=60) as response:
            ARCHIVE.write_bytes(response.read())
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != WORDNET_SHA256:
        raise ValueError("WordNet checksum mismatch; refusing to import unverified data")

    import nltk.data
    from nltk.corpus import wordnet as corpus
    from wordfreq import zipf_frequency

    nltk.data.path.insert(0, str(ARCHIVE.parent.parent))
    corpus.ensure_loaded()
    entries = {}
    frequencies = {}

    def eligible(word):
        if not HEADWORD.fullmatch(word):
            return False
        if word not in frequencies:
            frequencies[word] = zipf_frequency(word, "en", wordlist="large")
        return frequencies[word] >= 2.5

    for synset in corpus.all_synsets():
        if synset.lexname() in EXCLUDED_DOMAINS or synset.instance_hypernyms():
            continue
        if EXCLUDED_LABELS.search(synset.definition()):
            continue
        lemmas = [lemma for lemma in synset.lemmas() if eligible(lemma.name())]
        if len(lemmas) < 2:
            continue
        for lemma in lemmas:
            word = lemma.name()
            alternatives = sorted({other.name() for other in lemmas if other.name() != word}, key=lambda value: (-frequencies[value], value))
            if alternatives:
                entries.setdefault(word, []).append((lemma.count(), synset, alternatives))

    if len(entries) < 10000:
        raise ValueError(f"Only {len(entries)} eligible words; refusing an incomplete build")
    temp = DATABASE.with_suffix(".building.sqlite3")
    if temp.exists():
        raise FileExistsError(f"Unfinished build exists: {temp}")
    with closing(sqlite3.connect(temp)) as conn:
        conn.executescript(SCHEMA)
        with conn:
            import_documents(conn)
            for word in sorted(entries):
                frequency = frequencies[word]
                level = "common" if frequency >= 4.5 else "intermediate" if frequency >= 3.5 else "advanced"
                word_id = conn.execute("INSERT INTO words(word,frequency,level) VALUES (?,?,?)", (word, frequency, level)).lastrowid
                senses = sorted(entries[word], key=lambda entry: (-entry[0], entry[1].name()))
                for rank, (_, synset, alternatives) in enumerate(senses):
                    sense_id = conn.execute(
                        "INSERT INTO senses(word_id,pos,definition,examples,rank,source_id) VALUES (?,?,?,?,?,?)",
                        (word_id, "a" if synset.pos() == "s" else synset.pos(), synset.definition(), encode(synset.examples()), rank, synset.name()),
                    ).lastrowid
                    conn.executemany("INSERT INTO synonyms VALUES (?,?,?)", [(sense_id, alternative, index) for index, alternative in enumerate(alternatives)])
            metadata = {
                "version": "wordnet-3.0_wordfreq-3.1.1_selection-1",
                "sources": [
                    {"name": "Princeton WordNet 3.0", "license": "WordNet License: Princeton University, 2006. Ta'riflar, misollar va ma'noga bog'langan sinonimlar.", "notice": "/licenses/wordnet.txt"},
                    {"name": "wordfreq 3.1.1 — Robyn Speer va manba mualliflari", "license": "Chastota ma'lumotlari va ulardan hosil qilingan tanlov: CC BY-SA 4.0. Dastur kodi: Apache-2.0.", "notice": "/licenses/wordfreq-sources.txt"},
                    {"name": "Joylinks Edu lug'at tanlovi", "license": "CC BY-SA 4.0: chastota bo'yicha saralash, filtrlash, SQL shakliga o'tkazish. WordNet huquqlari saqlanadi.", "notice": "/licenses/vocabulary.txt"},
                ],
                "selection": "WordNet 3.0 ma'nolari va wordfreq 3.1.1 ingliz tili chastotalari asosida saralangan ochiq lug'at. Kamida bitta shu ma'nodagi sinonim va Zipf chastotasi 2.5+ talab qilingan. Atoqli nomlar, ayrim maxsus biologik/kimyoviy va eskirgan yoki haqoratli deb belgilangan ma'nolar chiqarilgan. Bu qo'lda to'liq tekshirilgan yoki imtihonda tushishi tasdiqlangan ro'yxat emas. Sinonimni ishlatishdan oldin ma'no va kontekstini tekshiring.",
                "wordnetSHA256": WORDNET_SHA256,
            }
            conn.executemany("INSERT INTO metadata VALUES (?,?)", [(key, encode(value)) for key, value in metadata.items()])
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or conn.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("SQL integrity validation failed")
        counts = {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in ("words", "senses", "synonyms", "learning_items", "questions")}
        conn.execute("ANALYZE")
        conn.commit()
    LICENSES.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as archive:
        (LICENSES / "wordnet.txt").write_bytes(archive.read("wordnet/LICENSE"))
    dist = importlib.metadata.distribution("wordfreq")
    (LICENSES / "wordfreq-sources.txt").write_text(dist.read_text("METADATA"), encoding="utf-8")
    (LICENSES / "wordfreq-code.txt").write_text(dist.read_text("LICENSE.txt"), encoding="utf-8")
    (LICENSES / "vocabulary.txt").write_text(
        "Joylinks Edu vocabulary database attribution\n\n"
        "Definitions, examples and sense-specific synonym relations: Princeton WordNet 3.0.\n"
        "Copyright 2006 Princeton University. See wordnet.txt for the full retained license.\n"
        "Source: " + WORDNET_URL + "\nSHA256: " + WORDNET_SHA256 + "\n\n"
        "Word frequencies: wordfreq 3.1.1, Robyn Speer and the source authors credited in wordfreq-sources.txt.\n"
        "Source: https://pypi.org/project/wordfreq/3.1.1/\n"
        "Frequency data and derived selection are licensed under Creative Commons Attribution-ShareAlike 4.0 International.\n"
        "License: https://creativecommons.org/licenses/by-sa/4.0/\n"
        "Changes by Joylinks Edu: lowercase lexical filtering, frequency cutoff and groups, sense filtering, SQL conversion.\n"
        "This derived vocabulary dataset is offered under CC BY-SA 4.0, with original WordNet notices retained.\n"
        "No endorsement by Princeton, wordfreq, College Board, IELTS or their authors is implied.\n"
        "Frequency is general English usage, not exam occurrence. This is not an official or fully editorially reviewed exam list.\n"
        "Course documents stored alongside the vocabulary are separate Joylinks Edu practice materials, not official exam papers.\n",
        encoding="utf-8",
    )
    temp.replace(DATABASE)
    print(json.dumps(counts))
    print(f"SQL library: {DATABASE.stat().st_size / 1024 / 1024:.1f} MiB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build content SQL. Build dependencies: nltk==3.9.2 wordfreq==3.1.1")
    parser.add_argument("--content-only", action="store_true", help="Refresh course documents without rebuilding vocabulary")
    args = parser.parse_args()
    sync_documents() if args.content_only else build()
