import { loadCatalog, loadProgress, hasAccess } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, ring, bar, formatDate, icons,
} from "../ui.js";

export async function Course({ id }) {
  const catalog = await loadCatalog();
  const course = catalog.courses.find((c) => c.id === id);
  if (!course) {
    go("/home");
    return;
  }
  setActiveNav(course.id === "sat" ? "sat" : "ielts");
  setPage(course.name, course.tagline);
  const app = document.getElementById("app");
  const progress = await loadProgress();
  const access = await hasAccess();
  const locked = (item) => !item.free && !access;
  const pc = progress.courses.find((c) => c.id === course.id) || {};
  const best = pc.lessonBest || {};
  const next = pc.nextLesson;
  const isIelts = course.id === "ielts";

  const stages = course.stages?.length
    ? course.stages
    : [{ n: 1, title: "Darslar", desc: "" }];

  const lessonsByStage = (n) => course.lessons.filter((l) => (l.stage || 1) === n);

  app.innerHTML = `
    <div class="page-head">
      <div>
        <span class="eyebrow">${isIelts ? "IELTS Academic" : "Digital SAT"}</span>
        <h1>${esc(course.name)} tayyorlov</h1>
        <p class="muted" style="max-width:65ch">${esc(course.tagline)}</p>
      </div>
      <div class="row">
        ${ring(pc.pct || 0, { size: 86, cls: isIelts ? "ielts" : "" })}
        <div>
          <div class="tiny muted">Darslar</div>
          <div style="font-size:20px;font-weight:700">${pc.completedLessons || 0}/${pc.totalLessons || course.lessons.length}</div>
          <div class="tiny muted">Mocklar: ${pc.mocksDone || 0}/${pc.mocksTotal || course.mocks.length}</div>
        </div>
      </div>
    </div>

    ${next ? `<div class="card flat row" style="margin-bottom:18px">
      <div class="grow">
        <div class="tiny muted">Keyingi qadam</div>
        <div style="font-weight:650">${esc(next.title)}</div>
        <div class="tiny muted">${esc(next.skillName || "")} · ~${next.minutes || 10} daqiqa</div>
      </div>
      ${locked(next)
        ? `<button class="btn ghost" data-go="/subscription">Obuna bilan ochiladi</button>`
        : `<button class="btn ${isIelts ? "teal" : "primary"}" data-go="/lesson/${esc(next.id)}">${icons.arrow}<span>Davom ettirish</span></button>`}
    </div>` : ""}

    <a class="btn ghost" href="#/vocabulary">Lug'at va ma'noga mos sinonimlar</a>
    <h2 style="margin:22px 0 12px">Yo'l xaritasi</h2>
    ${stages.map((st) => {
      const lessons = lessonsByStage(st.n);
      if (!lessons.length) return "";
      const sp = pc.stages?.find((x) => x.n === st.n);
      return `<section class="stage">
        <div class="stage-head">
          <div>
            <div class="stage-name"><span class="stage-n">${st.n}</span>${esc(st.title)}</div>
            <div class="tiny muted" style="margin-left:36px">${esc(st.desc || "")}</div>
          </div>
          <span class="pill">${sp ? sp.done + "/" + sp.total : "0/" + lessons.length}</span>
        </div>
        ${bar(sp?.pct || 0, isIelts ? "teal" : "")}
        <div class="lesson-list" style="margin-top:12px">
          ${lessons.map((l) => {
            const b = best[l.id];
            const done = b?.passed;
            const isNext = next?.id === l.id;
            const lock = locked(l);
            return `<div class="lesson-row ${lock ? "locked" : ""}">
              <span class="lesson-state ${done ? "done" : isNext ? "now" : ""}">${done ? "✓" : isNext ? "▶" : ""}</span>
              <div class="lesson-main">
                <div class="lesson-title">${esc(l.title)}</div>
                <div class="lesson-meta">
                  <span>${esc(l.skillName || l.sectionName || "")}</span><span>·</span><span>${l.questionCount} savol</span><span>·</span><span>~${l.minutes} daq</span>
                  ${b ? `<span>·</span><span class="lesson-best">${b.pct}%</span>` : ""}
                  ${l.free ? `<span>·</span><span class="pill good">Bepul</span>` : ""}
                </div>
              </div>
              ${lock
                ? `<button class="btn sm ghost" data-go="/subscription">Obuna bilan ochiladi</button>`
                : `<button class="btn sm ${done ? "ghost" : isIelts ? "teal" : "primary"}" data-go="/lesson/${esc(l.id)}">
                    ${done ? "Takrorlash" : isNext ? "Davom ettirish" : "Boshlash"}
                  </button>`}
            </div>`;
          }).join("")}
        </div>
      </section>`;
    }).join("")}

    <h2 style="margin:26px 0 12px">Mock imtihonlar <span class="pill" style="vertical-align:middle">${course.mocks.length}</span></h2>
    ${stages.map((st) => {
      const mocks = course.mocks.filter((m) => (m.stage || 1) === st.n);
      if (!mocks.length) return "";
      const first = mocks.slice(0, 3);
      const rest = mocks.slice(3);
      const card = (m, hidden) => {
        const b = pc.mockBest?.[m.id];
        const lock = locked(m);
        return `<article class="card mock-card ${hidden ? "hidden" : ""} ${lock ? "locked" : ""}" data-mockcard="${st.n}">
          <div class="mock-info">
            <h3>${esc(m.title)} ${m.free ? `<span class="pill good">Bepul</span>` : ""}</h3>
            <div class="tiny muted">${esc(m.subtitle || "")} · ${m.questionCount} savol · ~${m.minutes} daqiqa</div>
            <div class="mock-sections">
              ${m.sections.map((s) => `<span class="pill">${esc(s.title)} · ${s.questions}</span>`).join("")}
              ${m.writingTasks?.length ? `<span class="pill accent">Writing · ${m.writingTasks.length} topshiriq</span>` : ""}
            </div>
          </div>
          <div class="mock-score">
            ${b ? `<div class="tiny muted">Eng yaxshi</div><div class="val">${esc(b.headline || b.pct + "%")}</div><div class="tiny muted">${formatDate(b.date)}</div>` : `<div class="tiny muted">Hali topshirilmagan</div>`}
            ${lock
              ? `<button class="btn ghost sm" style="margin-top:8px" data-go="/subscription">Obuna bilan ochiladi</button>`
              : `<button class="btn ${b ? "ghost" : isIelts ? "teal" : "primary"} sm" style="margin-top:8px" data-go="/mock/${esc(m.id)}">${b ? "Qayta topshirish" : "Boshlash"}</button>`}
          </div>
        </article>`;
      };
      return `<section class="stage">
        <div class="stage-head">
          <div class="stage-name"><span class="stage-n">${st.n}</span>Mock bosqichi</div>
          <span class="pill">${mocks.length} mock</span>
        </div>
        <div class="grid" style="margin-top:12px">
          ${first.map((m) => card(m, false)).join("")}
          ${rest.map((m) => card(m, true)).join("")}
        </div>
        ${rest.length ? `<button class="btn ghost sm" data-more="${st.n}">+ yana ${rest.length} ta mock</button>` : ""}
      </section>`;
    }).join("")}

    ${isIelts ? `<div class="grid two section-gap">
      <article class="card">
        <div class="card-title"><h3>Speaking mashqi</h3><span class="pill accent">AI</span></div>
        <p class="muted">Imtihon formatida ovozli suhbat: Part 1, 2, 3.</p>
        <button class="btn teal sm" data-go="${access ? "/speaking" : "/subscription"}">${access ? "Suhbatni boshlash" : "Obuna bilan ochiladi"}</button>
      </article>
      <article class="card">
        <div class="card-title"><h3>Writing mashqi</h3><span class="pill">${catalog.writingPrompts?.length || 0} topshiriq</span></div>
        <p class="muted">Yozgan inshoni tekshirish va model javob bilan solishtirish.</p>
        <button class="btn ghost sm" data-go="${access ? "/writing" : "/subscription"}">${access ? "Yozish" : "Obuna bilan ochiladi"}</button>
      </article>
    </div>` : ""}
  `;

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", () => go(el.dataset.go));
  });

  app.querySelectorAll("[data-more]").forEach((btn) => {
    btn.addEventListener("click", () => {
      app.querySelectorAll(`[data-mockcard="${btn.dataset.more}"].hidden`)
        .forEach((card) => card.classList.remove("hidden"));
      btn.remove();
    });
  });
}
