"""Local (no API key) speaking/writing analysis, used also as AI fallback."""
from __future__ import annotations

import re

FILLERS = ["um", "uh", "erm", "hmm", "you know", "i mean", "kind of", "sort of", "like"]
LINKERS = [
    "because", "however", "although", "though", "for example", "for instance",
    "on the other hand", "in my opinion", "moreover", "furthermore", "therefore",
    "so that", "which", "whereas", "in addition", "as a result", "firstly",
    "finally", "such as", "not only", "besides", "consequently", "in contrast",
]

SPELLING = {
    "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "cant": "can't", "wont": "won't",
    "isnt": "isn't", "arent": "aren't", "wasnt": "wasn't", "werent": "weren't", "couldnt": "couldn't",
    "shouldnt": "shouldn't", "wouldnt": "wouldn't", "havent": "haven't", "hasnt": "hasn't",
    "thier": "their", "recieve": "receive", "teh": "the", "wich": "which",
    "becuase": "because", "definately": "definitely", "seperate": "separate",
    "occured": "occurred", "untill": "until", "writting": "writing",
    "grammer": "grammar", "goverment": "government", "enviroment": "environment",
    "comunication": "communication", "knowlege": "knowledge", "beleive": "believe",
    "accomodation": "accommodation", "succesful": "successful",
    "neccessary": "necessary", "tommorow": "tomorrow", "recomend": "recommend",
    "adress": "address", "arguement": "argument", "begining": "beginning",
    "concious": "conscious", "embarass": "embarrass", "foriegn": "foreign",
    "happend": "happened", "independant": "independent", "publically": "publicly",
    "realy": "really", "similiar": "similar", "truely": "truly",
    "usualy": "usually", "wierd": "weird", "freind": "friend", "enought": "enough",
    "diffrent": "different", "confortable": "comfortable",
    "responsable": "responsible", "sucsess": "success",
    "language": "language", "intresting": "interesting", "gramatic": "grammar",
    "situaton": "situation", "opinon": "opinion", "somethink": "something",
    "everithing": "everything", "nowdays": "nowadays", "benifit": "benefit",
}

# (regex, better, uzbek explanation). "better" may reference groups with \1.
GRAMMAR_PATTERNS = [
    # --- verb forms / agreement ---
    (r"\bi'?m agree\b", "I agree", "«agree» fe'li bilan «am» ishlatilmaydi"),
    (r"\bi am agree\b", "I agree", "«agree» fe'li bilan «am» ishlatilmaydi"),
    (r"\b(he|she|it) is agree\b", r"\1 agrees", "3-shaxs birlikda «agrees»"),
    (r"\b(he|she|it) don'?t\b", r"\1 doesn't", "3-shaxs birlikda «doesn't»"),
    (r"\b(he|she|it) have\b", r"\1 has", "3-shaxs birlikda «has»"),
    (r"\b(he|she|it) (go|do)\b", r"\1 \2es", "3-shaxs birlikda «-es» qo'shiladi"),
    (r"\b(he|she|it) (like|want|need|think|make|take|come|know|see|feel|live|work|study|play|help|start|try|enjoy|prefer|watch)\b",
     r"\1 \2s", "3-shaxs birlikda fe'lga «-s» qo'shiladi"),
    (r"\b(didn'?t|doesn'?t|don'?t) (has|had)\b", r"\1 have", "«do/does/did» dan keyin «have»"),
    (r"\b(have|has|had) went\b", r"\1 gone", "«go» fe'lining 3-shakli — «gone»"),
    (r"\b(have|has|had) came\b", r"\1 come", "«come» fe'lining 3-shakli — «come»"),
    (r"\b(have|has|had) saw\b", r"\1 seen", "«see» fe'lining 3-shakli — «seen»"),
    (r"\b(have|has|had) did\b", r"\1 done", "«do» fe'lining 3-shakli — «done»"),
    (r"\bshould (to|of)\b", "should", "modal fe'ldan keyin «to» kerak emas"),
    (r"\bmust (to|of)\b", "must", "modal fe'ldan keyin «to» kerak emas"),
    (r"\bcan able to\b", "can / be able to", "ikkitasini birga ishlatmang"),
    (r"\bwill (to|of)\b", "will", "«will» dan keyin «to» kerak emas"),
    (r"\bif i will\b", "if I ...", "shart gapda «will» kerak emas"),
    (r"\bwhen i will\b", "when I ...", "«when» dan keyin «will» kerak emas"),
    (r"\binfinitiv?e\b", "infinitive", "imo xatosi"),
    # --- articles ---
    (r"\ba (apple|idea|answer|example|old|interesting|important|easy|expensive|amazing|english|umbrella|orange|hour|opinion|advice|exam|advantage|issue|area|activity)\b",
     r"an \1", "unli tovush oldidan «an» ishlatiladi"),
    (r"\ban (university|user|european|one|useful|uniform)\b", r"a \1", "«university» «yu» tovushi bilan boshlanadi"),
    (r"\bi am (student|teacher|doctor|engineer|driver|programmer|nurse)\b",
     r"I am a \1", "kasb oldidan «a/an» kerak"),
    (r"\bthe both\b", "both", "«both» dan oldin «the» kerak emas"),
    # --- singular / plural ---
    (r"\bpeoples\b", "people", "«people» allaqachon ko'plik"),
    (r"\bpersons\b", "people", "odatda «people» ishlatiladi"),
    (r"\binformations\b", "information", "«information» sanalmaydi"),
    (r"\badvices\b", "advice", "«advice» sanalmaydi"),
    (r"\bhomeworks\b", "homework", "«homework» sanalmaydi"),
    (r"\bknowledges\b", "knowledge", "«knowledge» sanalmaydi"),
    (r"\bequipments\b", "equipment", "«equipment» sanalmaydi"),
    (r"\bfurnitures\b", "furniture", "«furniture» sanalmaydi"),
    (r"\bresearches\b", "research", "«research» odatda sanalmaydi"),
    (r"\bmoneys\b", "money", "«money» sanalmaydi"),
    (r"\bpeople is\b", "people are", "«people» ko'plik — «are»"),
    (r"\beveryone are\b", "everyone is", "«everyone» birlik — «is»"),
    (r"\bthere is (many|several|a lot of|two|three|four|five)\b", "there are ...", "ko'plik bilan «there are»"),
    (r"\bmuch people\b", "many people", "sanaladigan ot bilan «many»"),
    (r"\bmuch (students|friends|books|things|problems|children|years|places|people)\b", r"many \1", "sanaladigan ot bilan «many»"),
    (r"\bless (people|students|books|things|problems|friends|children|cars|places)\b", r"fewer \1", "sanaladigan ot bilan «fewer»"),
    (r"\ba lot of people is\b", "a lot of people are", "«people» ko'plik"),
    (r"\bmost of people\b", "most people", "«most people» — «of» kerak emas"),
    (r"\bone of the (\w+) (is|was)\b", r"one of the \1 are", "«one of the ...» dan keyin ko'plik fe'l"),
    # --- comparatives ---
    (r"\bmore better\b", "better", "«better» allaqachon comparative"),
    (r"\bmore easier\b", "easier", "«easier» allaqachon comparative"),
    (r"\bmore bigger\b", "bigger", "«bigger» allaqachon comparative"),
    (r"\bmost easiest\b", "easiest", "«easiest» allaqachon superlative"),
    (r"\bmost fastest\b", "fastest", "«fastest» allaqachon superlative"),
    (r"\bmore (cheaper|faster|slower|higher|lower|older|younger|stronger)\b", r"\1", "qo'sh comparative ishlatilmaydi"),
    # --- prepositions ---
    (r"\bdepend of\b", "depend on", "«depend on»"),
    (r"\blisten music\b", "listen to music", "«listen to»"),
    (r"\bexplain me\b", "explain to me", "«explain to somebody»"),
    (r"\bexplain about\b", "explain", "«explain» dan keyin «about» kerak emas"),
    (r"\bdiscuss about\b", "discuss", "«discuss» dan keyin «about» kerak emas"),
    (r"\bmarried with\b", "married to", "«married to»"),
    (r"\binterested about\b", "interested in", "«interested in»"),
    (r"\bgood in (english|math|maths|sport|science|it|history)\b", r"good at \1", "«good at»"),
    (r"\bin the same time\b", "at the same time", "«at the same time»"),
    (r"\bin the weekend\b", "at the weekend", "«at the weekend»"),
    (r"\bin (monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", r"on \1", "hafta kunlari bilan «on»"),
    (r"\bto home\b", "home", "«go home» — «to» kerak emas"),
    (r"\breturn back\b", "return", "«return» o'zi qaytishni bildiradi"),
    (r"\brepeat again\b", "repeat", "«repeat» o'zi takrorlashni bildiradi"),
    (r"\bdifferent than\b", "different from", "«different from»"),
    (r"\bsame like\b", "same as", "«same as»"),
    (r"\bprefer (\w+) than\b", r"prefer \1 to", "«prefer A to B»"),
    (r"\bdespite of\b", "despite", "«despite» bilan «of» ishlatilmaydi"),
    (r"\bsince (\d+) (years|months)\b", r"for \1 \2", "davomiylik uchun «for», boshlanish nuqtasi uchun «since»"),
    (r"\bfor (\d+) years ago\b", r"\1 years ago", "«ago» bilan «for» kerak emas"),
    # --- word choice / collocations ---
    (r"\bi am boring\b", "I am bored", "«bored» — o'zingiz zeriksangiz"),
    (r"\bi am interesting in\b", "I am interested in", "«interested in»"),
    (r"\bmake homework\b", "do homework", "«do homework»"),
    (r"\bmake a photo\b", "take a photo", "«take a photo»"),
    (r"\bdo a mistake\b", "make a mistake", "«make a mistake»"),
    (r"\btake a decision\b", "make a decision", "«make a decision»"),
    (r"\bsay me\b", "tell me", "«tell somebody»"),
    (r"\btell about\b", "talk about", "«talk about» yoki «tell me about»"),
    (r"\bi very like\b", "I really like", "«really like»"),
    (r"\bvery enjoy\b", "really enjoy", "«really enjoy»"),
    (r"\bopen the light\b", "turn on the light", "chiroq uchun «turn on»"),
    (r"\bclose the light\b", "turn off the light", "chiroq uchun «turn off»"),
    (r"\bon the picture\b", "in the picture", "«in the picture»"),
    (r"\bhow is it called\b", "what is it called", "«What is it called?»"),
    (r"\bi have (\d+) years\b", "I am ... years old", "yosh: «I am ... years old»"),
    (r"\bi am living here since\b", "I have been living here since", "«since» bilan Present Perfect Continuous"),
    (r"\bin my opinion i think\b", "In my opinion / I think", "ikkitadan bittasini tanlang"),
    (r"\bi think that in my opinion\b", "In my opinion / I think", "ikkitadan bittasini tanlang"),
    (r"\balot\b", "a lot", "«a lot» alohida yoziladi"),
    (r"\binformations about\b", "information about", "«information» sanalmaydi"),
    (r"\bmore informations\b", "more information", "«information» sanalmaydi"),
    (r"\bhow much people\b", "how many people", "sanaladigan ot bilan «how many»"),
    # --- register ---
    (r"\bgonna\b", "going to", "imtihonda to'liq shakldan foydalaning"),
    (r"\bwanna\b", "want to", "imtihonda to'liq shakldan foydalaning"),
    (r"\bcoz\b|\bcuz\b", "because", "imtihonda «because» yozing"),
    (r"\bkinda\b", "kind of", "«kind of» alohida"),
    (r"\bthru\b", "through", "imtihonda to'liq shakl"),
]

WEAK_WORDS = {"good", "bad", "nice", "thing", "things", "very", "a lot", "stuff", "big", "really", "lot"}


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z']+", text.lower())


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]


def _count_phrase(text: str, phrases: list[str]) -> int:
    low = " " + text.lower() + " "
    return sum(low.count(" " + p + " ") for p in phrases)


def _round_half(x: float) -> float:
    return max(3.5, min(8.5, round(x * 2) / 2))


def _clamp_band(x: float, lo: float = 4.0, hi: float = 7.5) -> float:
    x = max(lo, min(hi, x))
    return round(x * 2) / 2


def _safe_expand(match: re.Match, template: str) -> str:
    try:
        return match.expand(template)
    except (re.error, IndexError):
        return template


PAST_TO_BASE = {
    "went": "go", "saw": "see", "had": "have", "made": "make", "took": "take",
    "came": "come", "gave": "give", "found": "find", "thought": "think",
    "bought": "buy", "got": "get", "wrote": "write", "spoke": "speak",
}


def _grammar_issues(text: str) -> list[dict]:
    low = text.lower()
    out: list[dict] = []
    seen: set[str] = set()

    def add(original: str, better: str, note: str) -> None:
        key = original.lower()
        if key in seen or len(out) >= 12:
            return
        seen.add(key)
        out.append({"original": original, "better": better, "note": note})

    for pattern, better, note in GRAMMAR_PATTERNS:
        for m in re.finditer(pattern, low):
            add(text[m.start():m.end()], _safe_expand(m, better), note)

    for m in re.finditer(r"\bdidn'?t ([a-z]+ed|" + "|".join(PAST_TO_BASE) + r")\b", low):
        verb = m.group(1)
        base = PAST_TO_BASE.get(verb)
        if base is None:
            base = verb[:-2] if verb.endswith("ed") else verb
        add(text[m.start():m.end()], f"didn't {base}", "«didn't» dan keyin fe'l 1-shaklda bo'ladi")

    for word, correct in SPELLING.items():
        if word == correct:
            continue
        if any(word in item["original"].lower() for item in out):
            continue
        m = re.search(r"\b" + word + r"\b", low)
        if m:
            add(text[m.start():m.end()], correct, "imo xatosi")
    return out


def _error_density(issues: int, sentences: int) -> float:
    return issues / max(1, sentences)


def analyze_speaking_text(text: str, duration: int = 0) -> dict:
    words = _words(text)
    n = len(words)
    sents = _sentences(text)
    unique = len(set(words))
    ttr = unique / n if n else 0
    fillers = _count_phrase(text, FILLERS)
    linkers = _count_phrase(text, LINKERS)
    weak = sum(1 for w in words if w in WEAK_WORDS)
    issues = _grammar_issues(text)
    avg_sent = n / len(sents) if sents else 0
    density = _error_density(len(issues), len(sents))

    band = None
    if n >= 15:
        band = 3.5
        if n >= 25:
            band += 0.5
        if n >= 45:
            band += 0.5
        if n >= 80:
            band += 0.5
        if ttr >= 0.55:
            band += 0.5
        elif ttr >= 0.45:
            band += 0.25
        if linkers >= 3:
            band += 0.5
        if 6 <= avg_sent <= 22 and len(sents) >= 3:
            band += 0.25
        if fillers / max(1, n / 10) > 0.6:
            band -= 0.5
        if density >= 0.75:
            band -= 1.0
        elif len(issues) >= 2:
            band -= 0.5
        band = _clamp_band(band, 3.5, 8.0)

    notes = []
    if n < 15:
        notes.append("Javob juda qisqa — to'liq baho uchun kamida 2–3 gap gapiring.")
    elif n < 25:
        notes.append("Javobni kengaytiring: sabab + misol qo'shsangiz 3–4 gap bo'ladi.")
    if fillers >= 2:
        notes.append("um/uh kabi to'ldiruvchilar ko'p — ular o'rniga qisqa pauza qiling.")
    if linkers < 2:
        notes.append("Bog'lovchi qo'shing: because, however, for example, as a result.")
    if issues:
        top = ", ".join(f"{i['original']} → {i['better']}" for i in issues[:4])
        notes.append("Xatolar: " + top + ".")
    if ttr < 0.5 and n >= 20:
        notes.append("So'zlar takrorlanmoqda — sinonim ishlating (good → beneficial, big → significant).")
    if not notes:
        notes.append("Yaxshi javob: fikr kengaytirilgan, xatolar kam. Shu tempda davom eting.")

    return {
        "words": n,
        "sentences": len(sents),
        "ttr": round(ttr, 2),
        "fillers": fillers,
        "linkers": linkers,
        "weakWords": weak,
        "issues": issues[:8],
        "errorDensity": round(density, 2),
        "band": band,
        "feedback": " ".join(notes),
    }


def speaking_turn(topic: dict | None, history: list[dict]) -> dict:
    """Pick the next examiner line without AI, plus honest per-answer feedback."""
    if not topic:
        return {"reply": "Could you tell me a little more about that?", "feedback": "Javobingizni davom ettiring.",
                "corrections": [], "band": None}
    part = topic.get("part", 1)
    examiner_turns = sum(1 for h in history if h.get("role") == "examiner")
    user_turns = [h for h in history if h.get("role") == "student"]
    last = analyze_speaking_text(user_turns[-1].get("text", "")) if user_turns else None

    reply = ""
    if part == 1:
        qs = topic.get("questions") or []
        reply = qs[examiner_turns] if examiner_turns < len(qs) else "Thank you. That's the end of Part 1. Shall we move on to Part 2?"
    elif part == 2:
        follow = topic.get("followUps") or []
        if examiner_turns == 0:
            reply = "Here is your topic. You have one minute to prepare, then speak for up to two minutes."
        elif examiner_turns - 1 < len(follow):
            reply = follow[examiner_turns - 1]
        else:
            reply = "Thank you. We have finished Part 2 — let's move on to Part 3."
    else:
        qs = topic.get("questions") or topic.get("followUps") or []
        reply = qs[examiner_turns % len(qs)] if qs else "What is your view on that?"

    feedback = last["feedback"] if last else "Boshlaymiz — savolga to'liq javob bering."
    return {
        "reply": reply,
        "feedback": feedback,
        "corrections": (last or {}).get("issues", [])[:6],
        "band": (last or {}).get("band"),
    }


def speaking_summary(history: list[dict], topic: dict | None) -> dict:
    answers = [h.get("text", "") for h in history if h.get("role") == "student" and h.get("text", "").strip()]
    joined = " ".join(answers)
    stats = analyze_speaking_text(joined)
    per = [analyze_speaking_text(a)["band"] for a in answers]
    per = [b for b in per if b is not None]
    band = _round_half(sum(per) / len(per)) if per else 4.0

    n = stats["words"]
    fluency = _clamp_band(
        3.5 + (0.5 if n >= 40 else 0) + (0.5 if n >= 90 else 0) + (0.5 if n >= 150 else 0)
        - (0.5 if stats["fillers"] >= 3 else 0) - (0.5 if n < 30 else 0)
    )
    lexical = _clamp_band(
        4.0 + (0.5 if stats["ttr"] >= 0.5 else 0) + (0.5 if stats["ttr"] >= 0.6 else 0)
        + (0.5 if stats["linkers"] >= 4 else 0) - (0.5 if n < 40 else 0)
    )
    grammar = _clamp_band(5.5 - 0.5 * min(4, len(stats["issues"]) // 2)
                          + (0.5 if stats["sentences"] >= 6 else 0)
                          - (0.5 if stats["errorDensity"] >= 0.75 else 0))

    strengths, improvements = [], []
    if n >= 60:
        strengths.append("Javoblaringiz yetarlicha kengaytirilgan.")
    if stats["linkers"] >= 3:
        strengths.append("Bog'lovchi so'zlardan foydalangansiz.")
    if stats["ttr"] >= 0.5:
        strengths.append("So'z boyligi yaxshi darajada.")
    if not strengths:
        strengths.append("Suhbatni boshladingiz — bu eng muhim qadam.")

    if n < 60:
        improvements.append("Har bir javobni kamida 3–4 gapga kengaytiring (sabab + misol).")
    if stats["fillers"] >= 2:
        improvements.append("um/uh o'rniga qisqa pauza qiling.")
    if stats["linkers"] < 3:
        improvements.append("Bog'lovchilar: because, however, for example, as a result.")
    if stats["issues"]:
        improvements.append("Aniq xatolar: " + "; ".join(
            f"{i['original']} → {i['better']}" for i in stats["issues"][:4]) + ".")
    if stats["ttr"] < 0.5:
        improvements.append("Sinonimlar va aniqroq so'zlardan foydalaning (good → beneficial).")
    if not improvements:
        improvements.append("Part 2 da 2 daqiqa to'xtovsiz gapirishni mashq qiling.")

    title = topic.get("title", "") if topic else ""
    return {
        "band": band,
        "criteria": {
            "fluency": fluency,
            "lexical": lexical,
            "grammar": grammar,
            "pronunciation": None,
        },
        "feedback": (
            f"\"{title}\" mavzusida {len(answers)} ta javob berdingiz, jami {n} so'z. "
            "Bu taxminiy baho: AI kaliti ulanmagani uchun talaffuz va mazmun baholanmadi. "
            "Aniq band uchun Sozlamalarda Gemini kalitini ulang."
        ),
        "strengths": strengths,
        "improvements": improvements,
        "corrections": stats["issues"][:6],
        "stats": {
            "words": n,
            "answers": len(answers),
            "ttr": stats["ttr"],
            "fillers": stats["fillers"],
            "linkers": stats["linkers"],
            "errors": len(stats["issues"]),
        },
    }


def writing_analysis(text: str, min_words: int = 250, task: int = 2) -> dict:
    words = _words(text)
    n = len(words)
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    sents = _sentences(text)
    avg_sent = n / len(sents) if sents else 0
    linkers = _count_phrase(text, LINKERS)
    contractions = len(re.findall(r"\b\w+'(?:t|s|re|ve|ll|d|m)\b", text.lower()))
    issues = _grammar_issues(text)
    repeated = {w: words.count(w) for w in set(words) if len(w) > 4 and words.count(w) >= 6}
    checklist = [
        {"label": f"So'z soni (kamida {min_words})", "ok": n >= min_words, "detail": f"{n} so'z"},
        {"label": "Paragraflar bo'linishi", "ok": len(paragraphs) >= (3 if task == 1 else 4),
         "detail": f"{len(paragraphs)} paragraf"},
        {"label": "Bog'lovchilar (kamida 4)", "ok": linkers >= 4, "detail": f"{linkers} ta"},
        {"label": "Qisqartmalarsiz yozish", "ok": contractions == 0,
         "detail": "qisqartma topilmadi" if contractions == 0 else f"{contractions} ta qisqartma"},
        {"label": "Gap uzunligi balansi", "ok": avg_sent <= 25,
         "detail": f"o'rtacha {round(avg_sent, 1)} so'z"},
        {"label": "Grammatik xatolar", "ok": len(issues) == 0,
         "detail": f"{len(issues)} ta topildi" if issues else "topilmadi"},
    ]
    coherence = _clamp_band(
        4.0 + (0.5 if len(paragraphs) >= (3 if task == 1 else 4) else 0)
        + (0.5 if linkers >= 5 else 0) - (0.5 if len(paragraphs) == 1 else 0), 3.5, 7.5
    )
    lexical = _clamp_band(
        4.0 + (0.5 if n >= min_words else 0) + (0.5 if len(repeated) <= 2 else 0)
        - (0.5 if len(repeated) >= 4 else 0), 3.5, 7.5
    )
    grammar = _clamp_band(
        5.5 - 0.5 * min(4, len(issues) // 2)
        + (0.5 if contractions == 0 else 0) - (0.5 if avg_sent > 28 else 0), 3.5, 7.5
    )
    band = _round_half((coherence + lexical + grammar) / 3)

    improvements = []
    if n < min_words:
        improvements.append(f"So'z sonini kamida {min_words} ga yetkazing (hozir {n}).")
    if len(paragraphs) < (3 if task == 1 else 4):
        improvements.append("Matnni aniq paragraflarga bo'ling: kirish, 2 ta asosiy fikr, xulosa.")
    if linkers < 4:
        improvements.append("Bog'lovchilarni ko'proq ishlating: furthermore, whereas, consequently.")
    if contractions:
        improvements.append("Akademik yozuvda qisqartmalardan qoching (don't → do not).")
    if repeated:
        top = sorted(repeated.items(), key=lambda x: -x[1])[:3]
        improvements.append("Takrorlanayotgan so'zlar: " + ", ".join(f"{w} ({c}x)" for w, c in top) + ".")
    if issues:
        improvements.append("Grammatika: " + "; ".join(
            f"{i['original']} → {i['better']}" for i in issues[:5]) + ".")
    if not improvements:
        improvements.append("Tuzilma yaxshi. Endi aniq misollar va statistika bilan fikrni mustahkamlang.")

    return {
        "band": band,
        "criteria": {
            "task": None,
            "coherence": coherence,
            "lexical": lexical,
            "grammar": grammar,
        },
        "checklist": checklist,
        "corrections": issues[:8],
        "improvements": improvements,
        "feedback": (
            f"{n} so'z, {len(paragraphs)} paragraf, {linkers} bog'lovchi, {len(issues)} grammatik xato. "
            "Bu taxminiy baho: Task Response (mazmun) faqat AI bilan baholanadi. "
            "To'liq tahlil uchun Sozlamalarda AI kalitini ulang."
        ),
        "stats": {"words": n, "paragraphs": len(paragraphs), "linkers": linkers,
                  "avgSentence": round(avg_sent, 1), "contractions": contractions,
                  "errors": len(issues)},
    }
