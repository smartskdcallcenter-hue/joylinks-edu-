"""Extract authored UI text from frontend sources: template-literal text chunks, tag attributes and quoted strings."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "static"
TEMPLATE = re.compile(r"`(?:[^`\\]|\\.)*`", re.S)
QUOTED = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')
ATTR = re.compile(r'(?:placeholder|title|aria-label|alt)\s*=\s*"([^"]*)"')
TAG = re.compile(r"<[^>]*>", re.S)
EXPR = re.compile(r"\$\{[^{}]*\}")
CODEISH = re.compile(r"[{}();=<>]|^\.|^#|^/|^\s*$|^[a-z0-9-]+$|^[A-Z_]+$")
SKIP_FILES = {"translations.js"}


def chunks(text: str):
    for match in TEMPLATE.finditer(text):
        body = match.group(0)[1:-1]
        for attr in ATTR.findall(body):
            yield attr
        body = EXPR.sub("\u0001", body)
        body = TAG.sub("\u0002", body)
        for piece in re.split(r"[\u0001\u0002\n]+", body):
            yield piece
    stripped = TEMPLATE.sub(" ", text)
    for match in QUOTED.finditer(stripped):
        yield match.group(0)[1:-1]


def main():
    found: dict[str, set[str]] = {}
    files = [p for p in SRC.rglob("*.js") if p.name not in SKIP_FILES and ".cache" not in p.parts]
    files.append(SRC / "index.html")
    for path in sorted(files):
        text = path.read_text(encoding="utf-8")
        for raw in chunks(text):
            s = raw.strip().strip("·").strip()
            if len(s) < 2 or not re.search(r"[A-Za-z]", s):
                continue
            if CODEISH.search(s):
                continue
            if not re.search(r"[A-Za-z]{2,}", s):
                continue
            found.setdefault(s, set()).add(path.name)
    out = {k: sorted(v) for k, v in sorted(found.items(), key=lambda kv: kv[0].lower())}
    target = ROOT / "tools" / ".cache" / "authored.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(out), "authored strings ->", target)


if __name__ == "__main__":
    main()
