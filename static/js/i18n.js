// Runtime translation layer: pages keep their Uzbek source text, the DOM is translated on the fly.
const STORAGE_KEY = "eduprep.lang";
const LANGS = [
  { id: "uz", label: "O'zbekcha" },
  { id: "en", label: "English" },
  { id: "ru", label: "Русский" },
];
const ATTRS = ["placeholder", "title", "aria-label"];
const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "CODE", "PRE"]);
const ARRAY_LANGS = ["en", "ru"];
const originals = new WeakMap();
const attrOriginals = new WeakMap();
let current = "uz";
let dict = { exact: {}, patterns: [] };
let index = new Map();
let observer = null;
let titleOriginal = "";
let paintingTitle = false;

/** Fold quote/dash variants and whitespace so dictionary keys stay easy to author. */
function norm(value) {
  return String(value)
    .replace(/[\u2018\u2019\u02BC\u02BB\u201C\u201D`]/g, "'")
    .replace(/[\u2013\u2014]/g, "-")
    .replace(/\s+/g, " ")
    .trim();
}

function buildIndex() {
  index = new Map();
  for (const [key, value] of Object.entries(dict.exact)) index.set(norm(key), value);
}

/** Dictionary entries are either { en, ru } objects or ["en", "ru"] arrays. */
function pick(entry, lang) {
  if (entry == null) return null;
  const value = Array.isArray(entry) ? entry[ARRAY_LANGS.indexOf(lang)] : entry[lang];
  return typeof value === "string" && value ? value : null;
}

function lookup(raw) {
  const text = norm(raw);
  if (!text) return null;
  const hit = pick(index.get(text), current);
  if (hit) return hit;
  let out = text;
  for (const [pattern, map] of dict.patterns) {
    const replacement = pick(map, current);
    if (!replacement) continue;
    out = out.replace(pattern, replacement);
  }
  return out === text ? null : out;
}

export function getLang() {
  return current;
}

export function languages() {
  return LANGS;
}

/** Translate one string for the active language; returns the input when unknown. */
export function t(text) {
  if (!text || current === "uz") return text;
  return lookup(text) ?? text;
}

function translateValue(raw) {
  if (!raw || current === "uz") return null;
  return lookup(raw);
}

function translateTextNode(node) {
  if (!originals.has(node)) originals.set(node, node.nodeValue);
  const original = originals.get(node);
  const next = translateValue(original);
  if (next === null) return;
  const value = original.match(/^\s*/)[0] + next + original.match(/\s*$/)[0];
  if (value !== node.nodeValue) node.nodeValue = value;
}

function translateAttrs(el) {
  let store = attrOriginals.get(el);
  if (!store) {
    store = {};
    attrOriginals.set(el, store);
  }
  for (const name of ATTRS) {
    if (!el.hasAttribute(name)) continue;
    if (store[name] === undefined) store[name] = el.getAttribute(name);
    const next = translateValue(store[name]);
    if (next !== null && next !== el.getAttribute(name)) el.setAttribute(name, next);
  }
}

function accept(node) {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.parentNode?.tagName === "TEXTAREA" ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
  }
  if (node.hasAttribute?.("data-no-translate") || node.isContentEditable) return NodeFilter.FILTER_REJECT;
  if (SKIP_TAGS.has(node.tagName)) return NodeFilter.FILTER_REJECT;
  return NodeFilter.FILTER_ACCEPT;
}

export function translateDom(root = document.body) {
  if (!root) return;
  if (root.nodeType === Node.TEXT_NODE) {
    translateTextNode(root);
    return;
  }
  translateAttrs(root);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, { acceptNode: accept });
  let node = walker.nextNode();
  while (node) {
    if (node.nodeType === Node.TEXT_NODE) translateTextNode(node);
    else translateAttrs(node);
    node = walker.nextNode();
  }
}

function restoreAttrs(el) {
  const store = attrOriginals.get(el);
  if (!store) return;
  for (const [name, value] of Object.entries(store)) {
    if (el.getAttribute(name) !== value) el.setAttribute(name, value);
  }
}

function restoreTextNode(node) {
  const original = originals.get(node);
  if (original !== undefined && node.nodeValue !== original) node.nodeValue = original;
}

function restoreDom(root = document.body) {
  if (!root) return;
  if (root.nodeType === Node.TEXT_NODE) {
    restoreTextNode(root);
    return;
  }
  restoreAttrs(root);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, { acceptNode: accept });
  let node = walker.nextNode();
  while (node) {
    if (node.nodeType === Node.TEXT_NODE) restoreTextNode(node);
    else restoreAttrs(node);
    node = walker.nextNode();
  }
}

function applyTitle() {
  if (!titleOriginal) return;
  const next = current === "uz" ? titleOriginal : translateValue(titleOriginal);
  if (next !== null && document.title !== next) {
    paintingTitle = true;
    document.title = next;
  }
}

function watchTitle() {
  const el = document.querySelector("title");
  if (!el) return;
  titleOriginal = el.textContent || "";
  new MutationObserver(() => {
    if (paintingTitle) {
      paintingTitle = false;
      return;
    }
    titleOriginal = el.textContent || "";
    applyTitle();
  }).observe(el, { childList: true, characterData: true, subtree: true });
}

function observe() {
  observer = new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === "childList") {
        record.addedNodes.forEach((node) => translateDom(node));
      } else if (record.type === "characterData") {
        translateTextNode(record.target);
      } else if (record.type === "attributes") {
        translateAttrs(record.target);
      }
    }
  });
  observer.observe(document.body, {
    childList: true, subtree: true, characterData: true,
    attributes: true, attributeFilter: ATTRS,
  });
}

function paintSelectors() {
  document.querySelectorAll("[data-lang-select]").forEach((select) => {
    if (!select.options.length) {
      select.innerHTML = LANGS.map((l) => `<option value="${l.id}">${l.label}</option>`).join("");
    }
    select.value = current;
  });
}

export function setLang(lang) {
  if (!LANGS.some((l) => l.id === lang)) return;
  current = lang;
  try {
    window.localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* storage may be unavailable */
  }
  document.documentElement.lang = lang;
  paintSelectors();
  if (lang === "uz") restoreDom(document.body);
  else translateDom(document.body);
  applyTitle();
}

export async function initI18n() {
  let saved = null;
  try {
    saved = window.localStorage.getItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
  current = LANGS.some((l) => l.id === saved) ? saved : "uz";
  document.documentElement.lang = current;
  try {
    const mod = await import("/js/translations.js");
    dict = { exact: mod.EXACT || {}, patterns: mod.PATTERNS || [] };
  } catch {
    /* missing dictionary keeps the Uzbek source text */
  }
  buildIndex();
  paintSelectors();
  document.addEventListener("change", (event) => {
    if (event.target.matches?.("[data-lang-select]")) setLang(event.target.value);
  });
  translateDom(document.body);
  observe();
  watchTitle();
}
