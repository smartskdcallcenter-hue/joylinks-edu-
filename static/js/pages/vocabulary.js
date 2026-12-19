import { api } from "../api.js";
import { esc, setPage, setActiveNav, setCleanup, speak, stopSpeak, ttsSupported, icons } from "../ui.js";

const LEVELS = { common: "Ko'p ishlatiladigan", intermediate: "Kengaytirilgan", advanced: "Kamroq uchraydigan" };
const POS = { n: "Ot", v: "Fe'l", a: "Sifat", r: "Ravish" };
const number = (n) => Number(n).toLocaleString("en-US");

export async function Vocabulary() {
  setActiveNav("vocabulary");
  setPage("Lug'at", "SAT va IELTS uchun so'z boyligi");
  const app = document.getElementById("app");
  const query = new URLSearchParams(location.hash.split("?")[1] || "");
  let page = Math.min(100000, Math.max(1, Math.floor(Number(query.get("page"))) || 1));
  let sequence = 0;
  let disposed = false;
  let debounce;
  let items = [];
  setCleanup(() => {
    disposed = true;
    sequence += 1;
    clearTimeout(debounce);
    stopSpeak();
  });

  app.innerHTML = `
    <header class="page-head">
      <div><span class="eyebrow">Vocabulary library</span><h1>So'zdan kuchli natijaga</h1>
        <p>So'zni ma'nosi bilan o'rganing. Sinonimlar aynan shu ma'noga tegishli — har bir gapda o'zaro almashtirib bo'lmaydi.</p></div>
      <a class="btn ghost" href="#/home">Bosh sahifa</a>
    </header>
    <div class="grid three" id="libraryStats" aria-live="polite"><div class="card muted">SQL baza ma'lumotlari yuklanmoqda...</div></div>
    <section class="card section-gap">
      <form class="vocab-filters" id="vocabForm" role="search">
        <label class="field"><span>Inglizcha so'z yoki boshlanishi</span><input id="vocabQuery" type="search" maxlength="80" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Masalan: significant" value="${esc(query.get("q") || "")}"></label>
        <label class="field"><span>Qo'llanish chastotasi</span><select id="vocabLevel"><option value="">Barcha so'zlar</option>${Object.entries(LEVELS).map(([value, label]) => `<option value="${value}" ${query.get("level") === value ? "selected" : ""}>${label}</option>`).join("")}</select></label>
        <label class="field"><span>So'z turkumi</span><select id="vocabPos"><option value="">Barchasi</option>${Object.entries(POS).map(([value, label]) => `<option value="${value}" ${query.get("pos") === value ? "selected" : ""}>${label}</option>`).join("")}</select></label>
        <button class="btn primary" type="submit">Qidirish</button>
        <button class="btn ghost" type="button" id="resetVocab">Tozalash</button>
      </form>
      <p class="tiny muted" style="margin-top:12px">Ta'riflar inglizcha. Guruhlar so'zning umumiy ingliz tilidagi chastotasiga asoslangan, CEFR yoki rasmiy SAT/IELTS ro'yxati emas. Barcha so'zlarning imtihonda tushishi kafolatlanmaydi.</p>
    </section>
    <div class="spread section-gap"><h2>So'zlar va sinonimlar</h2><span class="pill" id="vocabCount" role="status">Yuklanmoqda</span></div>
    <div id="vocabResults" class="vocab-grid" aria-busy="true"></div>
    <nav class="vocab-pager section-gap" aria-label="Lug'at sahifalari">
      <button class="btn ghost" id="vocabPrev" disabled>Oldingi</button>
      <span id="vocabPage" aria-live="polite"></span>
      <button class="btn primary" id="vocabNext" disabled>Keyingi</button>
    </nav>
    <details class="card section-gap"><summary>Manbalar va foydalanish haqida</summary><div id="vocabSources" class="stack section-gap"></div></details>`;

  const form = app.querySelector("#vocabForm");
  const input = app.querySelector("#vocabQuery");
  const level = app.querySelector("#vocabLevel");
  const pos = app.querySelector("#vocabPos");
  const results = app.querySelector("#vocabResults");
  const prev = app.querySelector("#vocabPrev");
  const next = app.querySelector("#vocabNext");
  const counter = app.querySelector("#vocabCount");
  const pageLabel = app.querySelector("#vocabPage");

  const senseCard = (sense) => `<div class="vocab-sense">
    <span class="pill">${esc(POS[sense.pos] || sense.pos)}</span>
    <p lang="en">${esc(sense.definition)}</p>
    ${sense.examples.map((text) => `<p class="tiny muted" lang="en">“${esc(text)}”</p>`).join("")}
    <div class="tiny muted">Shu ma'nodagi sinonimlar</div>
    <div class="row">${sense.synonyms.map((word) => `<button class="synonym-chip" data-synonym="${esc(word)}" lang="en">${esc(word)}</button>`).join("")}</div>
  </div>`;

  async function search() {
    clearTimeout(debounce);
    const request = ++sequence;
    const params = new URLSearchParams({ q: input.value.trim(), level: level.value, pos: pos.value, page: String(page), page_size: "24" });
    history.replaceState(null, "", "#/vocabulary?" + params.toString());
    results.setAttribute("aria-busy", "true");
    results.style.opacity = ".5";
    counter.textContent = "Qidirilmoqda...";
    prev.disabled = next.disabled = true;
    try {
      const data = await api.get("/api/vocabulary?" + params);
      if (disposed || request !== sequence) return;
      items = data.items;
      page = data.page;
      params.set("page", String(page));
      history.replaceState(null, "", "#/vocabulary?" + params.toString());
      counter.textContent = `${number(data.total)} so'z`;
      pageLabel.textContent = `${page} / ${number(data.pages)} sahifa`;
      results.innerHTML = items.length ? items.map((word, index) => `<article class="card vocab-card">
        <div class="spread"><h2 lang="en">${esc(word.word)}</h2><button class="btn ghost sm" data-pronounce="${index}" aria-label="${esc(word.word)} talaffuzini tinglash" ${ttsSupported() ? "" : "disabled"}>${icons.play}<span>Tinglash</span></button></div>
        <div class="tiny muted">${esc(LEVELS[word.level])}</div>
        ${senseCard(word.senses[0])}
        ${word.senses.length > 1 ? `<details><summary>Yana ${word.senses.length - 1} ma'no</summary>${word.senses.slice(1).map(senseCard).join("")}</details>` : ""}
      </article>`).join("") : `<article class="card empty"><h3>So'z topilmadi</h3><p>Yozilishini tekshiring yoki filtrlarni tozalang. Ayrim sinonimlar alohida lug'at qatoriga kirmasligi mumkin.</p></article>`;
      prev.disabled = page <= 1;
      next.disabled = page >= data.pages;
    } catch (err) {
      if (disposed || request !== sequence) return;
      counter.textContent = "Yuklashda xatolik";
      results.innerHTML = `<div class="card"><p>${esc(err.message)}</p><button class="btn primary" data-retry>Qayta urinish</button></div>`;
      pageLabel.textContent = "";
    } finally {
      if (!disposed && request === sequence) {
        results.setAttribute("aria-busy", "false");
        results.style.opacity = "";
      }
    }
  }

  const resetPage = () => { page = 1; search(); };
  form.addEventListener("submit", (event) => { event.preventDefault(); resetPage(); });
  input.addEventListener("input", () => {
    clearTimeout(debounce);
    sequence += 1;
    prev.disabled = next.disabled = true;
    debounce = setTimeout(resetPage, 250);
  });
  level.addEventListener("change", resetPage);
  pos.addEventListener("change", resetPage);
  app.querySelector("#resetVocab").addEventListener("click", () => {
    input.value = level.value = pos.value = "";
    resetPage();
    input.focus();
  });
  prev.addEventListener("click", () => { page -= 1; search(); });
  next.addEventListener("click", () => { page += 1; search(); });
  results.addEventListener("click", (event) => {
    const synonym = event.target.closest("[data-synonym]");
    const pronunciation = event.target.closest("[data-pronounce]");
    if (synonym) {
      input.value = synonym.dataset.synonym;
      level.value = pos.value = "";
      resetPage();
      form.scrollIntoView({ block: "start" });
      input.focus({ preventScroll: true });
    } else if (pronunciation) {
      speak(items[Number(pronunciation.dataset.pronounce)].word);
    } else if (event.target.closest("[data-retry]")) search();
  });

  const loadStats = async () => {
    try {
      const data = await api.get("/api/library/stats");
      if (disposed) return;
      app.querySelector("#libraryStats").innerHTML = `
        <div class="card rstat"><div class="v">${number(data.words)}</div><div class="l">Noyob inglizcha so'z</div></div>
        <div class="card rstat"><div class="v">${number(data.senses)}</div><div class="l">Ma'no va ta'rif</div></div>
        <div class="card rstat"><div class="v">${number(data.synonyms)}</div><div class="l">Ma'noga bog'langan sinonim</div></div>`;
      app.querySelector("#vocabSources").innerHTML = `<p>${esc(data.selection)}</p>` + data.sources.map((source) => `<div><b>${esc(source.name)}</b><p class="tiny muted">${esc(source.license)}</p>${source.notice?.startsWith("/licenses/") ? `<a href="${esc(source.notice)}" target="_blank" rel="noopener">Manba va litsenziya</a>` : ""}</div>`).join("") + `<p class="tiny muted">SQL kutubxonasida shuningdek ${number(data.items.lesson || 0)} dars, ${number(data.items.mock || 0)} mashq-mock va ${number(data.questions)} savol saqlanadi. Mocklar rasmiy imtihon savollari emas.</p>`;
    } catch (err) {
      if (!disposed) app.querySelector("#libraryStats").textContent = err.message;
    }
  };
  await Promise.all([search(), loadStats()]);
}
