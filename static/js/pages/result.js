import { api } from "../api.js";
import { loadCatalog, findLessonMeta, findMockMeta, store } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, icons, bandPill, pctPill, bar, barRow,
  toast, hydrateIcons, wordCount, ring,
} from "../ui.js";

function lettersFor(i) {
  return "ABCDEFGH"[i] || String(i + 1);
}

function reviewItem(item, index) {
  let answerHtml = "";
  if ((item.type === "mcq" || item.type === "tfng") && item.options?.length) {
    answerHtml = `<div class="opts" style="margin-top:8px">
      ${item.options.map((opt, i) => {
        const isAnswer = opt === item.answer;
        const isUser = opt === item.user && !isAnswer;
        return `<div class="opt ${isAnswer ? "correct" : isUser ? "wrong" : ""}" style="cursor:default">
          <span class="opt-letter">${lettersFor(i)}</span><span>${esc(opt)}</span>
          ${isAnswer ? `<span style="margin-left:auto;color:var(--good);display:inline-flex">${icons.check}</span>` : ""}
        </div>`;
      }).join("")}
    </div>`;
  } else {
    answerHtml = `<div class="review-ans">
      <span>Sizning javob: <b>${esc(item.user || "—")}</b></span>
      <span>To'g'ri javob: <b>${esc(item.answer)}</b></span>
    </div>`;
  }
  return `<div class="review-item ${item.correct ? "good" : "bad"}">
    <div class="review-top">
      <span class="q-num">${index + 1}</span>
      <span class="pill ${item.correct ? "good" : "bad"}">${item.correct ? "To'g'ri" : "Xato"}</span>
      ${item.section ? `<span class="pill">${esc(item.section)}</span>` : ""}
    </div>
    <div class="review-q">${esc(item.prompt)}</div>
    ${answerHtml}
    ${item.explain ? `<div class="review-exp"><b>Tushuntirish:</b> ${esc(item.explain)}</div>` : ""}
  </div>`;
}

function scoreBlock(data) {
  const isIelts = data.course === "ielts";
  if (data.kind === "mock" && !isIelts) {
    const score = data.score || {};
    return `<div class="tiny muted">SAT NATIJASI</div>
      <div class="big">${score.total ?? "—"}<small> / 1600</small></div>
      <div class="row" style="justify-content:center;margin-top:10px">
        <span class="pill">Reading &amp; Writing: ${score.rw ?? "—"} / 800</span>
        <span class="pill">Math: ${score.math ?? "—"} / 800</span>
        <span class="pill accent">${data.pct}% aniqlik</span>
      </div>
      <p class="tiny muted" style="margin-top:10px">Har bir bo'lim 200–800 oralig'ida baholanadi.</p>`;
  }
  if (data.kind === "mock" && isIelts) {
    const score = data.score || {};
    const bands = score.bands || {};
    const label = { listening: "Listening", reading: "Reading", writing: "Writing" };
    return `<div class="tiny muted">IELTS NATIJASI</div>
      <div class="big">Band ${Number(score.overall ?? 0).toFixed(1)}</div>
      <div class="row" style="justify-content:center;margin-top:10px">
        ${Object.keys(label).map((k) => bands[k] != null
          ? `<span class="pill ${k === "writing" ? "accent" : ""}">${label[k]}: ${Number(bands[k]).toFixed(1)}</span>`
          : "").join("")}
        <span class="pill">${data.pct}% aniqlik</span>
      </div>
      ${!bands.writing ? `<p class="tiny muted" style="margin-top:10px">Writing balli insho baholangach umumiy bandga qo'shiladi.</p>` : ""}`;
  }
  return `<div class="tiny muted">DARSDAGI NATIJA</div>
    <div class="big">${data.pct}%</div>
    <div class="row" style="justify-content:center;margin-top:10px">
      ${pctPill(data.pct)}
      <span class="pill">${data.correct}/${data.total} to'g'ri</span>
      <span class="pill ${data.passed ? "good" : "warn"}">${data.passed ? "O'tildi" : "Davom eting"}</span>
      <span class="pill accent">+${10 * data.correct + (data.passed ? 25 : 0)} XP</span>
    </div>`;
}

function criteriaRows(criteria) {
  if (!criteria) return "";
  const labels = {
    task: "Task Achievement",
    taskResponse: "Task Response",
    coherence: "Coherence & Cohesion",
    lexical: "Lexical Resource",
    grammar: "Grammatical Range",
    fluency: "Fluency & Coherence",
    pronunciation: "Pronunciation",
  };
  return `<div class="grid four" style="margin:12px 0 4px">
    ${Object.entries(criteria).map(([key, val]) => `<div class="rstat">
      <div class="v">${val == null ? "—" : Number(val).toFixed(1)}</div>
      <div class="l">${esc(labels[key] || key)}</div>
    </div>`).join("")}
  </div>`;
}

function feedbackPanel(res) {
  const checklist = (res.checklist || []).map((c) => `
    <div class="row" style="gap:8px;align-items:flex-start">
      <span style="color:${c.ok ? "var(--good)" : "var(--warn)"};display:inline-flex;margin-top:2px">${c.ok ? icons.check : icons.x}</span>
      <span>${esc(c.label)} <span class="tiny muted">— ${esc(c.detail || "")}</span></span>
    </div>`).join("");
  const improvements = (res.improvements || []).map((it) => `<li>${esc(it)}</li>`).join("");
  const corrections = (res.corrections || []).map((c) => `<li><b>${esc(c.original)}</b> → <b>${esc(c.better)}</b>${c.note ? `<span class="tiny muted"> — ${esc(c.note)}</span>` : ""}</li>`).join("");
  return `<div class="card flat analysis">
    <div class="spread">
      <div class="row">
        ${bandPill(res.band)}
        <span class="pill ${res.mode === "ai" ? "accent" : ""}">${res.mode === "ai" ? "AI tahlili" : "Lokal tahlil"}</span>
        ${res.warning ? `<span class="pill warn">${esc(res.warning)}</span>` : ""}
      </div>
    </div>
    ${criteriaRows(res.criteria)}
    <p style="margin-top:10px">${esc(res.feedback || "")}</p>
    ${checklist ? `<div class="stack" style="margin-top:12px">${checklist}</div>` : ""}
    ${improvements ? `<h3 style="margin:16px 0 8px">Yaxshilash uchun</h3><ul class="block-list">${improvements}</ul>` : ""}
    ${corrections ? `<h3 style="margin:16px 0 8px">Xatolar</h3><ul class="block-list">${corrections}</ul>` : ""}
    ${res.model ? `<details style="margin-top:14px">
      <summary style="cursor:pointer;font-weight:600">Model javobni ko'rish</summary>
      <div class="passage" style="margin-top:10px">${esc(res.model)}</div>
    </details>` : ""}
  </div>`;
}

function writingCard(task, index) {
  return `<article class="writing-task" data-writing="${esc(task.taskId)}">
    <div class="spread">
      <div class="row">
        <h3>Task ${task.task || index + 1}</h3>
        ${task.band != null ? bandPill(task.band) : `<span class="pill">Baholanmagan</span>`}
      </div>
      <span class="pill">${wordCount(task.text || "")} so'z · kamida ${task.minWords || 150}</span>
    </div>
    <div class="prompt-text">${esc(task.prompt || "")}</div>
    <textarea class="editor" data-text>${esc(task.text || "")}</textarea>
    <div class="editor-meta">
      <span data-wc>${wordCount(task.text || "")} so'z</span>
      <button class="btn sm teal" data-evaluate>${icons.spark}<span>${task.band != null ? "Qayta baholash" : "Baholash"}</span></button>
    </div>
    <div data-feedback>${task.band != null && task.feedback ? feedbackPanel(task) : ""}</div>
  </article>`;
}

export async function Result({ id }) {
  const catalog = await loadCatalog();
  const data = await api.get("/api/result/" + encodeURIComponent(id));
  const isMock = data.kind === "mock";
  const isIelts = data.course === "ielts";
  const found = isMock ? findMockMeta(catalog, data.itemId) : findLessonMeta(catalog, data.itemId);
  const title = isMock ? found?.mock?.title : found?.lesson?.title;

  setActiveNav(isMock ? (isIelts ? "ielts" : "sat") : found?.lesson?.course === "ielts" ? "ielts" : "sat");
  setPage("Natija tahlili", title || data.title || "");

  const app = document.getElementById("app");
  const review = data.review || [];
  const wrongCount = review.filter((r) => !r.correct).length;
  const sections = data.sections || [];
  const skills = Object.entries(data.skills || {}).map(([sk, v]) => ({
    skill: sk,
    name: catalog.skills?.[sk]?.name || sk,
    advice: catalog.skills?.[sk]?.advice || "",
    ...v,
    pct: v.total ? Math.round((v.correct / v.total) * 100) : 0,
  })).sort((a, b) => a.pct - b.pct);

  app.innerHTML = `
    <div class="row" style="margin-bottom:14px">
      <button class="btn ghost sm" data-go="${isMock ? "/course/" + esc(data.course) : "/course/" + esc(found?.lesson?.course || "sat")}">
        <span style="transform:rotate(180deg);display:inline-flex">${icons.arrow}</span> Kursga
      </button>
      ${isMock ? `<button class="btn ghost sm" data-go="/mock/${esc(data.itemId)}">Qayta topshirish</button>` : ""}
      <button class="btn ghost sm" data-go="/progress">Progress</button>
      <span class="pill">${esc((data.course || "").toUpperCase())}</span>
      <span class="pill">${isMock ? "Mock" : "Dars"}</span>
    </div>

    <section class="card result-hero">
      <div id="scoreBlock">${scoreBlock(data)}</div>
    </section>

    <div class="grid three section-gap">
      <div class="rstat"><div class="v">${data.correct}/${data.total}</div><div class="l">to'g'ri javob</div></div>
      <div class="rstat"><div class="v">${data.pct}%</div><div class="l">aniqlik</div></div>
      <div class="rstat"><div class="v">${wrongCount}</div><div class="l">xato — quyida tahlil</div></div>
    </div>

    ${sections.length ? `<article class="card section-gap">
      <div class="card-title"><h2>Bo'limlar bo'yicha</h2><span class="pill">${sections.length} bo'lim</span></div>
      ${(() => {
        const maxPct = Math.max(1, ...sections.map((s) => s.pct));
        return sections.map((s) => `<div class="bar-row">
          <div class="lbl"><span>${esc(s.title)}</span><b>${s.correct}/${s.total} · ${s.pct}%</b></div>
          ${bar((s.pct / maxPct) * 100, s.pct >= 70 ? "good" : s.pct < 40 ? "bad" : "")}
        </div>`).join("");
      })()}
    </article>` : ""}

    ${skills.length ? `<article class="card section-gap">
      <div class="card-title"><h2>Ko'nikmalar (skills)</h2><span class="pill warn">kuchsizlari yuqorida</span></div>
      ${skills.map((s) => `<div class="bar-row">
        <div class="lbl"><span>${esc(s.name)}</span><b>${s.correct}/${s.total} · ${s.pct}%</b></div>
        ${bar(s.pct, s.pct >= 70 ? "good" : s.pct < 40 ? "bad" : "")}
        ${s.advice ? `<div class="advice">${esc(s.advice)}</div>` : ""}
      </div>`).join("")}
    </article>` : ""}

    ${isIelts && isMock ? `<article class="card section-gap">
      <div class="card-title"><h2>Writing topshiriqlari</h2><span class="pill ${store.hasAiKey ? "accent" : ""}">${store.hasAiKey ? "AI baholash" : "lokal tahlil"}</span></div>
      ${(data.writing || []).length
        ? (data.writing || []).map(writingCard).join("")
        : `<p class="muted">Bu mockda writing javobi yozilmagan. Keyingi safar insho qismini ham to'ldiring — umumiy bandga qo'shiladi.</p>`}
    </article>` : ""}

    <article class="card section-gap">
      <div class="spread" style="margin-bottom:12px">
        <h2>Savollar tahlili</h2>
        <span class="pill ${wrongCount ? "warn" : "good"}">${wrongCount} xato</span>
      </div>
      <div class="tabs" id="reviewTabs">
        <button class="tab active" data-rev="all">Barchasi (${review.length})</button>
        <button class="tab" data-rev="wrong">Xatolar (${wrongCount})</button>
        ${sections.map((s) => `<button class="tab" data-rev="${esc(s.id)}">${esc(s.title)}</button>`).join("")}
      </div>
      <div id="reviewList"></div>
    </article>

    <div class="exam-actions">
      ${isMock
        ? `<button class="btn ${isIelts ? "teal" : "primary"}" data-go="/mock/${esc(data.itemId)}">Yana bir urinish</button>`
        : found?.lesson ? `<button class="btn ${isIelts ? "teal" : "primary"}" data-go="/lesson/${esc(found.lesson.id)}">Darsni takrorlash</button>` : ""}
      <button class="btn ghost" data-go="/course/${esc(isMock ? data.course : found?.lesson?.course || "sat")}">Kursga qaytish</button>
      <button class="btn ghost" data-go="/progress">To'liq progress</button>
    </div>`;

  const list = document.getElementById("reviewList");
  const paintReview = (mode) => {
    const items = review
      .map((item, i) => ({ item, i }))
      .filter(({ item }) => mode === "all" ? true : mode === "wrong" ? !item.correct : item.sectionId === mode);
    list.innerHTML = items.map(({ item, i }) => reviewItem(item, i)).join("") ||
      '<div class="card empty"><p class="muted">Bu bo\'limda xato yo\'q.</p></div>';
    hydrateIcons(list);
  };
  paintReview("all");
  document.querySelectorAll("[data-rev]").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("[data-rev]").forEach((t) => t.classList.toggle("active", t === tab));
      paintReview(tab.dataset.rev);
    });
  });

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", () => go(el.dataset.go));
  });
  hydrateIcons(app);

  const rerenderScore = (fresh) => {
    Object.assign(data, fresh);
    document.getElementById("scoreBlock").innerHTML = scoreBlock(data);
  };

  app.querySelectorAll("[data-writing]").forEach((card) => {
    const taskId = card.dataset.writing;
    const task = (data.writing || []).find((t) => t.taskId === taskId);
    const textarea = card.querySelector("[data-text]");
    const wc = card.querySelector("[data-wc]");
    textarea.addEventListener("input", () => {
      wc.textContent = `${wordCount(textarea.value)} so'z`;
    });
    card.querySelector("[data-evaluate]").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      const text = textarea.value.trim();
      if (wordCount(text) < 20) {
        toast("Kamida 20 so'z yozing.", "bad");
        return;
      }
      btn.disabled = true;
      btn.innerHTML = '<span class="loader"></span> Baholanmoqda';
      try {
        const res = await api.post("/api/writing/feedback", {
          student_id: store.student.id,
          itemId: taskId,
          task: task?.task,
          prompt: task?.prompt,
          minWords: task?.minWords,
          text,
          ai: store.ai,
        });
        card.querySelector("[data-feedback]").innerHTML = feedbackPanel(res);
        hydrateIcons(card);
        if (task) {
          task.band = res.band;
          task.evaluated = true;
        }
        const pill = card.querySelector(".spread .row .pill");
        if (pill) pill.outerHTML = bandPill(res.band);
        toast("Insho baholandi.", "good");
        try {
          const fresh = await api.get("/api/result/" + encodeURIComponent(data.resultId));
          rerenderScore(fresh);
        } catch {
          /* score refresh is optional */
        }
      } catch (err) {
        toast(err.message || "Baholashda xatolik.", "bad");
      } finally {
        btn.disabled = false;
        btn.innerHTML = `${icons.spark}<span>Qayta baholash</span>`;
      }
    });
  });
}
