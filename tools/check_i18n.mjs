// Offline coverage check: reports collected Uzbek strings the dictionary cannot translate
// and translations that still contain Uzbek words.
import { readFileSync, writeFileSync } from "node:fs";
import { EXACT, PATTERNS } from "../static/js/translations.js";

const LANGS = ["en", "ru"];
const UZBEK_WORDS = new RegExp(
  "\\b(va|bilan|uchun|ham|yo'q|kerak|so'z|so'zlar|dars|darslar|savol|savollar|javob|javoblar|mashq|natija|ko'nikma|bo'lim|topshiriq|o'quvchi|aniqlik|tahlil|imtihon|yoki|lekin|shu|ular|siz|biz|keyingi|oldingi|boshqa|har|bir|bo'yicha|shuningdek|saqlanadi|rasmiy|emas|yozdingiz|tekshiring|qoldi|kiriting|tanlang|boshlang|ko'rinadi|o'qing|tinglang|gapiring|yuboring|saqlash|o'chirish|almashtirish|ulangan|ishlaydi|xatolik|tugadi|yakunlandi)\\b",
  "i",
);

function norm(value) {
  return String(value)
    .replace(/[\u2018\u2019\u02BC\u02BB\u201C\u201D`]/g, "'")
    .replace(/[\u2013\u2014]/g, "-")
    .replace(/\s+/g, " ")
    .trim();
}

const index = new Map();
for (const [key, value] of Object.entries(EXACT)) index.set(norm(key), value);

function pick(entry, lang) {
  if (entry == null) return null;
  const value = Array.isArray(entry) ? entry[LANGS.indexOf(lang)] : entry[lang];
  return typeof value === "string" && value ? value : null;
}

function translate(raw, lang) {
  const text = norm(raw);
  if (!text) return null;
  const hit = pick(index.get(text), lang);
  if (hit) return hit;
  let out = text;
  let applied = false;
  for (const [pattern, map] of PATTERNS) {
    const replacement = pick(map, lang);
    if (!replacement) continue;
    pattern.lastIndex = 0;
    if (!pattern.test(out)) continue;
    applied = true;
    pattern.lastIndex = 0;
    out = out.replace(pattern, replacement);
  }
  return applied ? out : null;
}

const files = process.argv.slice(2);
const report = { missing: {}, mixed: {} };
for (const file of files) {
  const data = JSON.parse(readFileSync(file, "utf8"));
  const list = Array.isArray(data) ? data : Object.keys(data);
  const missing = [];
  const mixed = [];
  for (const raw of list) {
    if (typeof raw !== "string") continue;
    if (!/[a-z]{3}/i.test(raw)) continue;
    let untranslated = false;
    for (const lang of LANGS) {
      const out = translate(raw, lang);
      if (!out) {
        untranslated = true;
      } else if (UZBEK_WORDS.test(out)) {
        mixed.push({ lang, raw, out });
      }
    }
    if (untranslated) missing.push(raw);
  }
  report.missing[file] = missing;
  report.mixed[file] = mixed;
  console.log(`${file}: ${missing.length} untranslated, ${mixed.length} mixed of ${list.length}`);
}

writeFileSync("tools/.cache/i18n_report.json", JSON.stringify(report, null, 1));
