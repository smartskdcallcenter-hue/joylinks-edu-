"""Optional LLM integration (OpenAI-compatible or Gemini). Key comes from the browser."""
from __future__ import annotations

import json
import os
import re

import httpx


class AIError(Exception):
    pass


def resolve(settings: dict | None) -> dict:
    s = settings or {}
    key = (s.get("apiKey") or "").strip()
    provider = (s.get("provider") or "").strip().lower()
    if not provider:
        if key.startswith("AIza"):
            provider = "gemini"
        elif key.startswith("sk-") or key:
            provider = "openai"
    if provider == "gemini":
        key = key or (os.getenv("GEMINI_API_KEY") or "").strip()
    else:
        key = key or (os.getenv("OPENAI_API_KEY") or "").strip()
    provider = provider or "openai"
    if not key:
        raise AIError("no_key")
    model = (s.get("model") or "").strip()
    if not model:
        model = "gemini-2.5-flash" if provider == "gemini" else (os.getenv("AI_MODEL") or "gpt-4o-mini")
    return {
        "provider": provider,
        "key": key,
        "model": model,
        "baseUrl": (s.get("baseUrl") or "").strip(),
        "language": (s.get("language") or "uz").strip(),
    }


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        raw = text[start:end + 1]
        raw = raw.replace("\n", " ")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    raise AIError("invalid_json")


async def _openai(cfg: dict, system: str, user: str, max_tokens: int) -> str:
    base = cfg["baseUrl"] or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
    url = base.rstrip("/") + "/chat/completions"
    body = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.5,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {cfg['key']}"}
    async with httpx.AsyncClient(timeout=75, trust_env=False) as client:
        res = await client.post(url, json=body, headers=headers)
        if res.status_code >= 400:
            # some compatible servers do not support response_format
            body.pop("response_format", None)
            res = await client.post(url, json=body, headers=headers)
        if res.status_code >= 400:
            raise AIError(f"http_{res.status_code}: {res.text[:180]}")
        data = res.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise AIError("unexpected_response")


GEMINI_FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]


async def _gemini(cfg: dict, system: str, user: str, max_tokens: int) -> str:
    base = cfg["baseUrl"] or "https://generativelanguage.googleapis.com/v1beta"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": 0.5,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    models = [cfg["model"]] + [m for m in GEMINI_FALLBACK_MODELS if m != cfg["model"]]
    last_error = ""
    async with httpx.AsyncClient(timeout=75, trust_env=False) as client:
        for model in models:
            url = f"{base.rstrip('/')}/models/{model}:generateContent"
            res = await client.post(url, params={"key": cfg["key"]}, json=body)
            if res.status_code in (400, 404) and "model" in res.text.lower():
                last_error = f"http_{res.status_code}: {res.text[:180]}"
                continue
            if res.status_code >= 400:
                raise AIError(f"http_{res.status_code}: {res.text[:180]}")
            data = res.json()
            try:
                return data["candidates"][0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError, TypeError):
                raise AIError("unexpected_response")
    raise AIError(last_error or "model_unavailable")


async def complete_json(settings: dict | None, system: str, user: str, max_tokens: int = 900) -> dict:
    cfg = resolve(settings)
    raw = await (_gemini if cfg["provider"] == "gemini" else _openai)(cfg, system, user, max_tokens)
    return _extract_json(raw)


def _band(value, default=5.0) -> float:
    try:
        b = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(9.0, round(b * 2) / 2))


SPEAKING_TURN_SYSTEM = """You are a certified IELTS Speaking examiner running a realistic mock interview.
Follow the official format. Reply with natural examiner English only, 1-2 short sentences, and always end with a question or a clear next instruction.
The student's language feedback must be written in Uzbek (latin script), concise and actionable.
Return ONLY a JSON object with this exact schema:
{"reply": string, "feedback": string, "corrections": [{"original": string, "better": string, "note": string}], "band": number}
Rules:
- "band" is your current estimate (4.0-9.0, steps of 0.5) of the student's speaking based on their answers so far.
- "corrections" lists at most 3 concrete fixes from the student's last answer with Uzbek notes.
- Never mention being an AI."""


def _history_text(history: list[dict]) -> str:
    lines = []
    for h in history[-14:]:
        role = "Examiner" if h.get("role") == "examiner" else "Candidate"
        text = (h.get("text") or "").strip()
        if text:
            lines.append(f"{role}: {text}")
    return "\n".join(lines) or "(no turns yet)"


async def speaking_turn(settings: dict | None, topic: dict, part: int, history: list[dict]) -> dict:
    cue = ""
    if topic.get("cueCard"):
        cue = f"\nPart 2 cue card: {topic['cueCard']}"
    user = (
        f"IELTS Speaking Part {part}. Topic: {topic.get('title', '')}.{cue}\n"
        f"Conversation so far:\n{_history_text(history)}\n\n"
        "Continue the interview now: react briefly to the candidate's last answer, then ask the next appropriate question."
    )
    data = await complete_json(settings, SPEAKING_TURN_SYSTEM, user, max_tokens=600)
    data["reply"] = str(data.get("reply") or "Could you tell me more about that?")
    data["feedback"] = str(data.get("feedback") or "")
    data["corrections"] = [
        {"original": str(c.get("original", "")), "better": str(c.get("better", "")), "note": str(c.get("note", ""))}
        for c in (data.get("corrections") or [])[:4] if isinstance(c, dict)
    ]
    data["band"] = _band(data.get("band"))
    return data


SPEAKING_SUMMARY_SYSTEM = """You are a senior IELTS Speaking examiner writing the end-of-test report.
Evaluate against the four official criteria: Fluency and Coherence, Lexical Resource, Grammatical Range and Accuracy, Pronunciation.
Pronunciation can only be estimated from the transcript; note that honestly.
Write feedback, strengths and improvements in Uzbek (latin script). Be specific and encouraging.
Return ONLY JSON with schema:
{"band": number, "criteria": {"fluency": number, "lexical": number, "grammar": number, "pronunciation": number},
 "feedback": string, "strengths": [string], "improvements": [string]}
Bands use 0.5 steps between 4.0 and 9.0."""


async def speaking_summary(settings: dict | None, topic: dict, history: list[dict]) -> dict:
    rounds = "\n".join(
        f"Candidate answer {i+1}: {h.get('text','')}"
        for i, h in enumerate([h for h in history if h.get("role") == "student"])
        if h.get("text")
    )
    user = (
        f"IELTS Speaking mock, topic: {topic.get('title','')} (Part {topic.get('part',1)}).\n"
        f"Candidate answers:\n{rounds or '(no answers)'}\n\n"
        "Produce the final report."
    )
    data = await complete_json(settings, SPEAKING_SUMMARY_SYSTEM, user, max_tokens=900)
    crit = data.get("criteria") or {}
    return {
        "band": _band(data.get("band")),
        "criteria": {
            "fluency": _band(crit.get("fluency")),
            "lexical": _band(crit.get("lexical")),
            "grammar": _band(crit.get("grammar")),
            "pronunciation": _band(crit.get("pronunciation")),
        },
        "feedback": str(data.get("feedback") or ""),
        "strengths": [str(x) for x in (data.get("strengths") or [])][:5],
        "improvements": [str(x) for x in (data.get("improvements") or [])][:5],
    }


WRITING_SYSTEM = """You are an experienced IELTS Writing examiner.
Score the essay against Task Achievement/Response, Coherence and Cohesion, Lexical Resource, Grammatical Range and Accuracy.
Feedback, improvements and notes must be in Uzbek (latin script); quote English phrases when needed.
Return ONLY JSON:
{"band": number, "criteria": {"task": number, "coherence": number, "lexical": number, "grammar": number},
 "feedback": string, "improvements": [string], "corrections": [{"original": string, "better": string, "note": string}]}
Bands use 0.5 steps between 3.0 and 9.0. Be strict but fair; penalise under-length answers."""


async def writing_feedback(settings: dict | None, prompt: dict, text: str) -> dict:
    user = (
        f"IELTS Writing Task {prompt.get('task', 2)}. Minimum words: {prompt.get('minWords', 250)}.\n"
        f"Prompt: {prompt.get('prompt', '')}\n\n"
        f"Candidate essay:\n{text}\n\nEvaluate it now."
    )
    data = await complete_json(settings, WRITING_SYSTEM, user, max_tokens=1100)
    crit = data.get("criteria") or {}
    return {
        "band": _band(data.get("band")),
        "criteria": {
            "task": _band(crit.get("task")),
            "coherence": _band(crit.get("coherence")),
            "lexical": _band(crit.get("lexical")),
            "grammar": _band(crit.get("grammar")),
        },
        "feedback": str(data.get("feedback") or ""),
        "improvements": [str(x) for x in (data.get("improvements") or [])][:6],
        "corrections": [
            {"original": str(c.get("original", "")), "better": str(c.get("better", "")), "note": str(c.get("note", ""))}
            for c in (data.get("corrections") or [])[:6] if isinstance(c, dict)
        ],
    }
