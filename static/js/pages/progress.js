import { api } from "../api.js";
import { loadCatalog, loadProgress, findLessonMeta, findMockMeta } from "../store.js";
import { go } from "../router.js";
import {
  esc, setPage, setActiveNav, setShellStats, ring, bar, barRow, compact,
  pctPill, bandPill, formatDate, icons,
} from "../ui.js";

const WEEKDAYS = ["Yak", "Dush", "Sesh", "Chor", "Pay", "Jum", "Shan"];

const KIND_LABEL = { lesson: "Dars", mock: "Mock", writing: "Yozuv", speaking: "Nutq", game: "O'yin" };

function recentLink(r) {
  if (r.kind === "mock") return `/result/${r.id}`;
  if (r.kind === "lesson") return `/lesson/${r.item}`;
  if (r.kind === "writing") return "/writing";
  if (r.kind === "game") return "/games";
  return "/speaking";
}

function recentTitle(r, catalog) {
  if (r.kind === "lesson") return findLessonMeta(catalog, r.item)?.lesson?.title || r.item;
  if (r.kind === "mock") return findMockMeta(catalog, r.item)?.mock?.title || r.item;
  if (r.kind === "writing") {
    const p = (catalog.writingPrompts || []).find((x) => x.id === r.item);
    return p ? "Writing: " + (p.title || "Task") : r.item.includes("::") ? "Mock insho tahlili" : "Writing mashqi";
  }
  if (r.kind === "speaking") return "Speaking sessiyasi";
  if (r.kind === "game") return r.item === "game:vocab" ? "Lug'at o'yini" : "Gap tuzish o'yini";
  return r.item;
}

export async function Progress() {
  const [catalog, progress] = await Promise.all([loadCatalog(), loadProgress(true)]);
  let board = null;
  try {
    board = await api.get("/api/leaderboard");
  } catch {
    /* reyting ixtiyoriy */
  }
  setActiveNav("progress");
  setPage("Progress", "Daraja, XP, seriya va ko'nikmalar tahlili");
  setShellStats(progress);

  const app = document.getElementById("app");
  const level = progress.level || {};
  const maxWeek = Math.max(60, ...(progress.week || []).map((d) => d.xp));
  const weak = (progress.mastery || []).filter((m) => m.total >= 2);
  const recent = progress.recent || [];

  app.innerHTML = `
    <section class="hero">
      <div class="hero-main">
        <span class="eyebrow">Sizning darajangiz</span>
        <h1>${level.level || 1}-daraja — ${esc(level.title || "Boshlovchi")}</h1>
        <p>Har bir dars, mock va insho XP beradi. XP yig'ilib, keyingi darajaga olib chiqadi — SAT ham, IELTS ham noldan boshlanadi va eng yuqori natijaga qarab o'sadi.</p>
        <div class="hero-actions">
          ${level.nextTitle
            ? `<span class="pill accent">Keyingi daraja: ${esc(level.nextTitle)} · ${level.nextXp - progress.xp} XP qoldi</span>`
            : `<span class="pill good">Eng yuqori daraja!</span>`}
          <span class="pill">${compact(progress.xp)} XP</span>
          <span class="pill">${progress.streak} kunlik seriya</span>
        </div>
        ${bar(level.progress || 0, "teal")}
      </div>
      <div class="hero-side">
        <div class="stat-tile">
          <div class="ico">${icons.spark}</div>
          <div><div class="val">${compact(progress.xp)} XP</div><div class="lbl">jami tajriba</div></div>
        </div>
        <div class="stat-tile">
          <div class="ico">${icons.chart}</div>
          <div><div class="val">${level.progress ?? 0}%</div><div class="lbl">keyingi darajaga</div></div>
        </div>
        <div class="stat-tile">
          <div class="ico">${icons.check}</div>
          <div><div class="val">${progress.streak} kun</div><div class="lbl">uzluksiz mashq</div></div>
        </div>
      </div>
    </section>

    <div class="grid two">
      <article class="card">
        <div class="card-title"><h2>Haftalik faollik</h2><span class="pill">${compact(progress.xp)} XP</span></div>
        <div class="bars">
          ${(progress.week || []).map((d) => {
            const dt = new Date(d.date + "T00:00:00");
            const h = Math.max(4, Math.round((d.xp / maxWeek) * 100));
            return `<div class="bar-col" title="${d.xp} XP"><div class="b" style="height:${h}%"></div><div class="d">${WEEKDAYS[dt.getDay()].slice(0, 3)}</div></div>`;
          }).join("")}
        </div>
        <p class="tiny muted" style="margin-top:10px">Har kuni 20–30 daqiqa mashq qilish eng samarali. Seriya uzilsa, bugun bitta dars bilan qayta boshlang.</p>
      </article>

      <article class="card">
        <div class="card-title"><h2>Daraja zinapoyasi</h2><span class="pill accent">${level.level || 1}/7</span></div>
        ${[["Boshlovchi", 0], ["Izlanuvchi", 200], ["O'suvchi", 500], ["Tirishqoq", 900], ["Ilg'or", 1400], ["Ustoz", 2000], ["Chempion", 2800]].map(([title, xp], i) => {
          const reached = progress.xp >= xp;
          const current = (level.level || 1) === i + 1;
          return `<div class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line-soft)">
            <div class="row" style="gap:10px">
              <span class="stage-n" style="background:${reached ? "rgba(52,211,153,.16)" : "rgba(124,92,255,.12)"};color:${reached ? "var(--good)" : "var(--muted)"}">${i + 1}</span>
              <span style="${current ? "font-weight:700" : ""}">${title}</span>
            </div>
            <span class="tiny muted">${xp} XP</span>
          </div>`;
        }).join("")}
      </article>
    </div>

    ${progress.courses.map((pc) => {
      const course = catalog.courses.find((c) => c.id === pc.id);
      if (!course) return "";
      const isIelts = pc.id === "ielts";
      return `<article class="card section-gap">
        <div class="spread" style="margin-bottom:14px">
          <div class="row" style="gap:14px">
            ${ring(pc.pct, { size: 72, cls: isIelts ? "ielts" : "" })}
            <div>
              <h2>${esc(pc.name)}</h2>
              <div class="tiny muted">${pc.completedLessons}/${pc.totalLessons} dars · ${pc.mocksDone}/${pc.mocksTotal} mock</div>
              ${pc.nextLesson ? `<div class="tiny muted">Keyingi: ${esc(pc.nextLesson.title)}</div>` : `<div class="tiny muted">Barcha darslar tugallangan — mocklarga o'ting.</div>`}
            </div>
          </div>
          <div class="row">
            ${pc.nextLesson ? `<button class="btn sm ${isIelts ? "teal" : "primary"}" data-go="/lesson/${esc(pc.nextLesson.id)}">Davom ettirish</button>` : ""}
            <button class="btn sm ghost" data-go="/course/${esc(pc.id)}">Kurs</button>
          </div>
        </div>
        ${(pc.stages || []).filter((st) => st.total > 0).map((st) => `<div class="bar-row">
          <div class="lbl"><span>${st.n}-bosqich · ${esc(st.title)}</span><b>${st.done}/${st.total}</b></div>
          ${bar(st.pct, isIelts ? "teal" : "")}
        </div>`).join("")}
        ${course.mocks.length ? `<div class="row" style="flex-wrap:wrap;margin-top:12px;gap:8px">
          ${course.mocks.map((m) => {
            const b = pc.mockBest?.[m.id];
            return `<span class="pill ${b ? "good" : ""}">${esc(m.title)}: ${b ? esc(b.headline || b.pct + "%") : "—"}</span>`;
          }).join("")}
        </div>` : ""}
      </article>`;
    }).join("")}

    <article class="card section-gap">
      <div class="card-title"><h2>Ko'nikmalar mastery</h2><span class="pill warn">kuchsizlari yuqorida</span></div>
      ${weak.length ? weak.map((m) => `<div class="mastery-row">
        <div class="mastery-name">${esc(m.name)}<small>${esc((m.course || "").toUpperCase())} · ${esc(m.section || "")}</small></div>
        ${bar(m.pct, m.pct >= 70 ? "good" : m.pct < 40 ? "bad" : "")}
        <div class="mastery-pct">${m.pct}%</div>
      </div>${m.advice ? `<div class="advice" style="margin:-4px 0 8px">${esc(m.advice)}</div>` : ""}`).join("")
      : `<p class="muted">Darslar va mocklarni tugatganingizdan so'ng har bir ko'nikma bo'yicha aniqlik shu yerda ko'rinadi.</p>`}
    </article>

    ${board ? `<article class="card section-gap">
      <div class="card-title"><h2>Oylik reyting</h2><span class="pill accent">Top ${(board.leaders || []).length}</span></div>
      ${(board.leaders || []).map((l, i) => `<div class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line-soft)">
        <div class="row" style="gap:10px">
          <span class="stage-n" style="background:${i === 0 ? "rgba(52,211,153,.16)" : "rgba(124,92,255,.12)"};color:${i === 0 ? "var(--good)" : "var(--muted)"}">${i + 1}</span>
          <span style="${i === 0 ? "font-weight:700" : ""}">${esc(l.name)}</span>
        </div>
        <span class="tiny muted">${compact(l.xp)} XP</span>
      </div>`).join("")}
      ${board.gift ? `<div class="note" style="margin-top:12px"><b>${esc(board.gift.title || "Sovg'a")}:</b> ${esc(board.gift.note || "")}</div>` : ""}
    </article>` : ""}

    <article class="card section-gap">
      <div class="card-title"><h2>Natijalar tarixi</h2><span class="pill">${recent.length}</span></div>
      ${recent.length ? recent.map((r) => {
        const badge = r.kind === "writing" || r.kind === "speaking"
          ? bandPill(parseFloat(String(r.headline || "").replace(/[^0-9.]/g, "")) || null)
          : pctPill(r.pct);
        return `<div class="recent-row" data-go="${recentLink(r)}" style="cursor:pointer">
          <span class="recent-kind">${esc(KIND_LABEL[r.kind] || r.kind)}</span>
          <div class="grow">
            <div>${esc(recentTitle(r, catalog))}</div>
            <div class="tiny muted">${esc((r.course || "").toUpperCase())} · ${formatDate(r.date)}${r.headline ? " · " + esc(r.headline) : ""}</div>
          </div>
          ${badge}
        </div>`;
      }).join("") : `<p class="muted">Hali natija yo'q. <button class="link-btn" data-go="/course/sat">SAT</button> yoki <button class="link-btn" data-go="/course/ielts">IELTS</button> kursidan boshlang.</p>`}
    </article>`;

  app.querySelectorAll("[data-go]").forEach((el) => {
    el.addEventListener("click", (e) => {
      e.stopPropagation();
      go(el.dataset.go);
    });
  });
}
