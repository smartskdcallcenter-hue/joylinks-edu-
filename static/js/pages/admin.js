import { api } from "../api.js";
import { esc, setPage, setActiveNav, toast, formatDate, openModal, confirmDialog } from "../ui.js";

const ADMIN_HEADERS = { "X-Admin-Request": "1" };
const BLOCK_TYPES = [
  ["p", "Matn"], ["h", "Sarlavha"], ["list", "Ro'yxat"], ["formula", "Formula"],
  ["example", "Misol"], ["tip", "Maslahat"], ["wrong", "Xato"], ["quote", "Iqtibos"],
];
const QUESTION_TYPES = [["mcq", "Variantli (mcq)"], ["tfng", "True/False/Not given"], ["gap", "Bo'sh joy (gap)"]];
const KIND_LABEL = { lesson: "Dars", mock: "Mock" };

let csrf = "";
const state = {
  tab: "items", kind: "lesson", course: "", status: "", meta: null, draft: null, revision: 0,
  payStatus: "",
};

function authHeaders() {
  return { "X-Admin-Request": "1", "X-CSRF-Token": csrf };
}

function blankQuestion(id) {
  return { id, type: "mcq", prompt: "", options: ["", ""], answer: 0, accepted: [], explain: "", skill: "" };
}

function blankDraft(kind, course) {
  if (kind === "lesson") {
    return {
      kind, course, id: "", title: "", subtitle: "", section: "", skill: "", skillName: "",
      stage: 1, order: 0, minutes: 15, video: { id: "", title: "", query: "" },
      explain: [{ type: "p", text: "" }], questions: [blankQuestion("q1")],
    };
  }
  return {
    kind, course, id: "", title: "", subtitle: "", stage: 1, minutes: 60,
    sections: [{
      id: "s1", title: "", group: course === "sat" ? "rw" : "reading", instructions: "",
      passage: "", audioScript: "", questions: [blankQuestion("q1")],
    }],
    writing: [],
  };
}

export async function Admin() {
  setActiveNav("admin");
  setPage("Admin panel", "Topshiriq, savol va javoblarni boshqarish");
  const app = document.getElementById("app");
  const status = await api.get("/api/admin/status");
  csrf = status.csrf || "";
  if (status.authenticated) return renderPanel(app);
  if (status.configured) return renderLogin(app);
  return renderSetup(app, status.canSetup);
}

function passwordForm(title, note, buttonLabel) {
  return `
    <article class="card" style="max-width:520px;margin:0 auto">
      <div class="card-title"><h2>${esc(title)}</h2><span class="pill">Admin</span></div>
      <p class="muted">${note}</p>
      <form id="adminAuth" class="stack">
        <label class="field">
          <span>Parol</span>
          <input type="password" id="adminPass" autocomplete="current-password" minlength="6" maxlength="128" required>
          <span class="hint">Kamida 6 ta belgi.</span>
        </label>
        <label class="field" id="confirmWrap">
          <span>Parolni takrorlang</span>
          <input type="password" id="adminPass2" autocomplete="new-password" minlength="6" maxlength="128">
        </label>
        <button class="btn primary lg" type="submit">${esc(buttonLabel)}</button>
      </form>
    </article>`;
}

function renderSetup(app, canSetup) {
  app.innerHTML = canSetup
    ? passwordForm("Admin parolini o'rnating", "Bu bir martalik sozlash. Parol shu kompyuterda xeshlanib saqlanadi va tiklanmaydi.", "O'rnatish")
    : `<article class="card empty">
        <h2>Admin hali sozlanmagan</h2>
        <p class="muted">Birinchi parolni faqat shu kompyuterdan o'rnatish mumkin: ilovani <span class="mono">http://127.0.0.1:8000</span> manzilida oching va <span class="mono">#/admin</span> sahifasiga kiring.</p>
      </article>`;
  const form = app.querySelector("#adminAuth");
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const pass = app.querySelector("#adminPass").value;
    if (pass !== app.querySelector("#adminPass2").value) {
      toast("Parollar mos kelmadi.", "bad");
      return;
    }
    try {
      const res = await api.post("/api/admin/setup", { password: pass }, ADMIN_HEADERS);
      csrf = res.csrf;
      toast("Admin paroli o'rnatildi.", "good");
      renderPanel(app);
    } catch (err) {
      toast(err.message || "Xatolik", "bad");
    }
  });
}

function renderLogin(app) {
  app.innerHTML = passwordForm("Admin kirish", "Parolni kiriting. Noto'g'ri urinishlar 10 daqiqaga cheklanadi.", "Kirish");
  app.querySelector("#confirmWrap").remove();
  app.querySelector("#adminAuth").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api.post("/api/admin/login",
        { password: app.querySelector("#adminPass").value }, ADMIN_HEADERS);
      csrf = res.csrf;
      renderPanel(app);
    } catch (err) {
      toast(err.message || "Kirishda xatolik", "bad");
    }
  });
}

async function guard(app, fn) {
  try {
    await fn();
  } catch (err) {
    if (err.status === 401) {
      csrf = "";
      state.draft = null;
      toast("Sessiya tugadi. Qaytadan kiring.", "bad");
      return renderLogin(app);
    }
    toast(err.message || "Xatolik", "bad");
  }
}

async function renderPanel(app) {
  app.innerHTML = `
    <div class="row" style="margin-bottom:14px">
      <span class="pill good">Admin sessiyasi faol</span>
      <button class="btn ghost sm" id="adminLogout">Chiqish</button>
    </div>
    <div class="tabs">
      <button class="tab ${state.tab === "items" ? "active" : ""}" data-tab="items">Materiallar</button>
      <button class="tab ${state.tab === "students" ? "active" : ""}" data-tab="students">O'quvchilar</button>
      <button class="tab ${state.tab === "payments" ? "active" : ""}" data-tab="payments">To'lovlar</button>
      <button class="tab ${state.tab === "settings" ? "active" : ""}" data-tab="settings">Sozlamalar</button>
      <button class="tab ${state.tab === "questions" ? "active" : ""}" data-tab="questions">O'quvchi savollari</button>
    </div>
    <div id="adminBody"></div>`;
  app.querySelectorAll("[data-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      state.tab = tab.dataset.tab;
      state.draft = null;
      renderPanel(app);
    });
  });
  app.querySelector("#adminLogout").addEventListener("click", async () => {
    try {
      await api.post("/api/admin/logout", {}, authHeaders());
    } catch {
      /* the session is dropped locally regardless */
    }
    csrf = "";
    state.draft = null;
    renderLogin(app);
  });
  const body = app.querySelector("#adminBody");
  if (state.tab === "questions") await guard(app, () => renderQuestions(body));
  else if (state.tab === "students") await guard(app, () => renderStudents(body));
  else if (state.tab === "payments") await guard(app, () => renderPayments(body));
  else if (state.tab === "settings") await guard(app, () => renderSettings(body));
  else if (state.draft) await guard(app, () => renderEditor(body));
  else await guard(app, () => renderItems(body));
}

/* ---------------- items ---------------- */

async function renderItems(body) {
  const data = await api.get(
    `/api/admin/items?kind=${state.kind}&course=${state.course}`, authHeaders());
  state.meta = data;
  body.innerHTML = `
    <div class="admin-toolbar">
      <button class="btn ${state.kind === "lesson" ? "primary" : "ghost"} sm" data-kind="lesson">Darslar</button>
      <button class="btn ${state.kind === "mock" ? "primary" : "ghost"} sm" data-kind="mock">Mocklar</button>
      <select id="adminCourse" aria-label="Kurs">
        <option value="" ${state.course === "" ? "selected" : ""}>Barcha kurslar</option>
        <option value="sat" ${state.course === "sat" ? "selected" : ""}>SAT</option>
        <option value="ielts" ${state.course === "ielts" ? "selected" : ""}>IELTS</option>
      </select>
      <button class="btn primary sm" id="adminNew">+ Yangi ${KIND_LABEL[state.kind].toLowerCase()}</button>
    </div>
    <div class="card">
      ${data.items.length ? data.items.map((item) => `
        <div class="admin-item">
          <div class="meta">
            <b>${esc(item.title)}</b>
            <span>${esc(item.id)} · ${item.course.toUpperCase()} · bosqich ${item.stage} · ${item.questionCount} savol</span>
          </div>
          <div class="row">
            ${item.edited ? `<span class="pill accent">tahrirlangan</span>` : ""}
            <button class="btn ghost sm" data-edit="${esc(item.id)}">Tahrirlash</button>
          </div>
        </div>`).join("")
      : `<p class="muted">Bu filtrda material yo'q.</p>`}
    </div>`;

  body.querySelectorAll("[data-kind]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.kind = btn.dataset.kind;
      renderItems(body);
    });
  });
  body.querySelector("#adminCourse").addEventListener("change", (e) => {
    state.course = e.target.value;
    renderItems(body);
  });
  body.querySelector("#adminNew").addEventListener("click", () => {
    state.draft = blankDraft(state.kind, state.course || "sat");
    state.revision = 0;
    renderEditor(body);
  });
  body.querySelectorAll("[data-edit]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await guard(document.getElementById("app"), async () => {
        const item = await api.get(
          `/api/admin/item/${state.kind}/${encodeURIComponent(btn.dataset.edit)}`, authHeaders());
        state.draft = { ...item.payload, kind: state.kind, course: item.course };
        state.revision = item.revision;
        renderEditor(body);
      });
    });
  });
}

/* ---------------- editor ---------------- */

function optionsHtml(selected, list) {
  return list.map(([value, label]) =>
    `<option value="${esc(value)}" ${value === selected ? "selected" : ""}>${esc(label)}</option>`).join("");
}

function blockRow(block, index) {
  const type = block.type || "p";
  const body = type === "list"
    ? `<label class="field"><span>Bandlar (har qatorga bittadan)</span><textarea data-bf="items">${esc((block.items || []).join("\n"))}</textarea></label>`
    : type === "example"
      ? `<label class="field"><span>Misol sarlavhasi</span><input data-bf="title" value="${esc(block.title || "")}"></label>
         <label class="field"><span>Qatorlar (har qatorga bittadan)</span><textarea data-bf="lines">${esc((block.lines || []).join("\n"))}</textarea></label>`
      : `<label class="field"><span>Matn</span><textarea data-bf="text">${esc(block.text || "")}</textarea></label>`;
  return `
    <div class="editor-block" data-b>
      <div class="spread">
        <select data-bf="type" aria-label="Blok turi">${optionsHtml(type, BLOCK_TYPES)}</select>
        <button class="btn ghost sm danger" data-del-block="${index}">O'chirish</button>
      </div>
      ${body}
    </div>`;
}

function questionRow(q, index, scope) {
  const type = q.type || "mcq";
  const options = q.options || [];
  const answerPart = type === "gap"
    ? `<label class="field"><span>Qabul qilinadigan javoblar (har qatorga bittadan)</span>
         <textarea data-qf="accepted">${esc((q.accepted || []).join("\n"))}</textarea></label>`
    : `<div class="opt-edit">
         ${options.map((opt, oi) => `
           <div class="row">
             <input type="radio" name="ans-${scope}-${index}" data-ans value="${oi}" ${Number(q.answer) === oi ? "checked" : ""} aria-label="${oi + 1}-variant to'g'ri">
             <input type="text" data-opt value="${esc(opt)}" placeholder="${oi + 1}-variant">
           </div>`).join("")}
       </div>
       <button class="btn ghost sm" data-add-opt="${index}" data-scope="${scope}">+ Variant</button>`;
  return `
    <div class="editor-block q-row" data-q>
      <div class="spread">
        <strong>${index + 1}-savol</strong>
        <button class="btn ghost sm danger" data-del-q="${index}" data-scope="${scope}">O'chirish</button>
      </div>
      <div class="grid two">
        <label class="field"><span>ID</span><input data-qf="id" value="${esc(q.id || "")}"></label>
        <label class="field"><span>Tur</span><select data-qf="type">${optionsHtml(type, QUESTION_TYPES)}</select></label>
      </div>
      <label class="field"><span>Savol matni</span><textarea data-qf="prompt">${esc(q.prompt || "")}</textarea></label>
      ${answerPart}
      <div class="grid two">
        <label class="field"><span>Izoh (ixtiyoriy)</span><input data-qf="explain" value="${esc(q.explain || "")}"></label>
        <label class="field"><span>Ko'nikma ID (ixtiyoriy)</span><input data-qf="skill" value="${esc(q.skill || "")}"></label>
      </div>
    </div>`;
}

function sectionRow(section, index) {
  const scope = `s${index}`;
  return `
    <div class="editor-block sec-row" data-s="${index}">
      <div class="spread">
        <strong>${index + 1}-bo'lim</strong>
        <button class="btn ghost sm danger" data-del-sec="${index}">O'chirish</button>
      </div>
      <div class="grid two">
        <label class="field"><span>ID</span><input data-f="id" value="${esc(section.id || "")}"></label>
        <label class="field"><span>Sarlavha</span><input data-f="title" value="${esc(section.title || "")}"></label>
        <label class="field"><span>Guruh</span><input data-f="group" value="${esc(section.group || "")}" placeholder="rw / math / listening / reading"></label>
        <label class="field"><span>Ko'rsatma</span><input data-f="instructions" value="${esc(section.instructions || "")}"></label>
      </div>
      <label class="field"><span>Passage (ixtiyoriy)</span><textarea data-f="passage">${esc(section.passage || "")}</textarea></label>
      <label class="field"><span>Audio matni (ixtiyoriy)</span><textarea data-f="audioScript">${esc(section.audioScript || "")}</textarea></label>
      <div class="spread">
        <strong>Savollar</strong>
        <button class="btn ghost sm" data-add-q data-scope="${scope}">+ Savol</button>
      </div>
      ${(section.questions || []).map((q, qi) => questionRow(q, qi, scope)).join("")}
    </div>`;
}

function writingRow(task, index) {
  return `
    <div class="editor-block w-row" data-w>
      <div class="spread">
        <strong>${index + 1}-vazifa</strong>
        <button class="btn ghost sm danger" data-del-w="${index}">O'chirish</button>
      </div>
      <div class="grid two">
        <label class="field"><span>ID</span><input data-f="id" value="${esc(task.id || "")}"></label>
        <label class="field"><span>Tur</span>
          <select data-f="task">${optionsHtml(String(task.task || 2), [["1", "Task 1"], ["2", "Task 2"]])}</select>
        </label>
        <label class="field"><span>Minimal so'z</span><input type="number" data-f="minWords" value="${Number(task.minWords) || 250}"></label>
      </div>
      <label class="field"><span>Topshiriq matni</span><textarea data-f="prompt">${esc(task.prompt || "")}</textarea></label>
    </div>`;
}

function readFields(root) {
  const out = {};
  root.querySelectorAll("[data-f]").forEach((el) => { out[el.dataset.f] = el.value; });
  return out;
}

function readQuestion(row) {
  const q = { type: row.querySelector('[data-qf="type"]').value };
  row.querySelectorAll("[data-qf]").forEach((el) => { q[el.dataset.qf] = el.value; });
  q.options = [...row.querySelectorAll("[data-opt]")].map((el) => el.value);
  const picked = row.querySelector("[data-ans]:checked");
  q.answer = picked ? Number(picked.value) : 0;
  q.accepted = (q.accepted || "").split("\n").map((s) => s.trim()).filter(Boolean);
  return q;
}

function readBlock(row) {
  const block = { type: row.querySelector('[data-bf="type"]').value };
  row.querySelectorAll("[data-bf]").forEach((el) => {
    if (el.dataset.bf === "type") return;
    block[el.dataset.bf] = el.value;
  });
  if (block.items !== undefined) block.items = block.items.split("\n").map((s) => s.trim()).filter(Boolean);
  if (block.lines !== undefined) block.lines = block.lines.split("\n").map((s) => s.trim()).filter(Boolean);
  return block;
}

function readDraft(body) {
  const d = state.draft;
  Object.assign(d, readFields(body.querySelector(".admin-head")));
  if (d.kind === "lesson") {
    d.explain = [...body.querySelectorAll("#explainList [data-b]")].map(readBlock);
    d.questions = [...body.querySelectorAll("#questionList [data-q]")].map(readQuestion);
  } else {
    d.sections = [...body.querySelectorAll("#sectionList [data-s]")].map((sec) => ({
      ...readFields(sec),
      questions: [...sec.querySelectorAll("[data-q]")].map(readQuestion),
    }));
    d.writing = [...body.querySelectorAll("#writingList [data-w]")].map(readFields);
  }
  return d;
}

function nextQuestionId(list) {
  const used = new Set(list.map((q) => q.id));
  let n = list.length + 1;
  while (used.has(`q${n}`)) n += 1;
  return `q${n}`;
}

function renderEditor(body) {
  const d = state.draft;
  const isNew = !state.revision;
  const meta = state.meta || { skills: {}, sections: {}, stages: {} };
  const sections = meta.sections?.[d.course] || [];
  const skills = Object.entries(meta.skills || {}).filter(([, s]) => s.course === d.course);
  const courseOptions = optionsHtml(d.course, [["sat", "SAT"], ["ielts", "IELTS"]]);

  const lessonFields = d.kind === "lesson" ? `
    <label class="field"><span>Bo'lim</span>
      <select data-f="section">
        <option value="">— tanlanmagan —</option>
        ${sections.map((s) => `<option value="${esc(s.id)}" ${s.id === d.section ? "selected" : ""}>${esc(s.name || s.id)}</option>`).join("")}
      </select>
    </label>
    <label class="field"><span>Ko'nikma</span>
      <select data-f="skill">
        <option value="">— tanlanmagan —</option>
        ${skills.map(([id, s]) => `<option value="${esc(id)}" ${id === d.skill ? "selected" : ""}>${esc(s.name || id)}</option>`).join("")}
      </select>
    </label>
    <label class="field"><span>Ko'nikma nomi</span><input data-f="skillName" value="${esc(d.skillName || "")}"></label>
    <label class="field"><span>Tartib</span><input type="number" data-f="order" value="${Number(d.order) || 0}"></label>
    <label class="field"><span>YouTube video ID</span><input data-f="videoId" value="${esc(d.video?.id || "")}"></label>
    <label class="field"><span>Video sarlavhasi</span><input data-f="videoTitle" value="${esc(d.video?.title || "")}"></label>` : "";

  body.innerHTML = `
    <div class="row" style="margin-bottom:12px">
      <button class="btn ghost sm" data-back>Ro'yxatga qaytish</button>
      <span class="pill">${KIND_LABEL[d.kind]}</span>
      ${isNew ? `<span class="pill accent">yangi</span>` : `<span class="pill accent">v${state.revision}</span>`}
    </div>
    <article class="card admin-head">
      <div class="card-title"><h2>${isNew ? "Yangi material" : "Materialni tahrirlash"}</h2></div>
      <div class="grid two">
        <label class="field"><span>ID</span>
          <input data-f="id" value="${esc(d.id || "")}" ${isNew ? "" : "readonly"}>
          <span class="hint">Kichik harf, raqam va chiziqcha.</span>
        </label>
        <label class="field"><span>Kurs</span>
          <select data-f="course" ${isNew ? "" : "disabled"}>${courseOptions}</select>
        </label>
        <label class="field"><span>Sarlavha</span><input data-f="title" value="${esc(d.title || "")}"></label>
        <label class="field"><span>Qisqacha tavsif</span><input data-f="subtitle" value="${esc(d.subtitle || "")}"></label>
        <label class="field"><span>Bosqich</span><input type="number" data-f="stage" min="1" max="8" value="${Number(d.stage) || 1}"></label>
        <label class="field"><span>Daqiqa</span><input type="number" data-f="minutes" min="1" max="300" value="${Number(d.minutes) || 15}"></label>
        ${lessonFields}
      </div>
    </article>

    ${d.kind === "lesson" ? `
      <article class="card section-gap">
        <div class="card-title"><h3>Tushuntirish</h3><button class="btn ghost sm" id="addBlock">+ Blok</button></div>
        <div id="explainList">${(d.explain || []).map(blockRow).join("")}</div>
      </article>
      <article class="card section-gap">
        <div class="card-title"><h3>Savollar</h3><button class="btn ghost sm" id="addQuestion">+ Savol</button></div>
        <div id="questionList">${(d.questions || []).map((q, i) => questionRow(q, i, "L")).join("")}</div>
      </article>` : `
      <article class="card section-gap">
        <div class="card-title"><h3>Bo'limlar</h3><button class="btn ghost sm" id="addSection">+ Bo'lim</button></div>
        <div id="sectionList">${(d.sections || []).map(sectionRow).join("")}</div>
      </article>
      <article class="card section-gap">
        <div class="card-title"><h3>Writing vazifalari</h3><button class="btn ghost sm" id="addWriting">+ Vazifa</button></div>
        <div id="writingList">${(d.writing || []).map(writingRow).join("")}</div>
      </article>`}

    <div class="exam-actions">
      <button class="btn primary lg" id="saveItem">Saqlash</button>
      <button class="btn ghost" data-back>Bekor qilish</button>
    </div>`;

  const rerender = () => renderEditor(body);
  const courseSelect = body.querySelector('[data-f="course"]');
  courseSelect?.addEventListener("change", () => {
    readDraft(body);
    state.draft.course = courseSelect.value;
    state.draft.section = "";
    state.draft.skill = "";
    rerender();
  });

  body.querySelectorAll("[data-back]").forEach((el) => el.addEventListener("click", () => {
    state.draft = null;
    renderItems(body);
  }));

  body.querySelector("#addBlock")?.addEventListener("click", () => {
    readDraft(body).explain.push({ type: "p", text: "" });
    rerender();
  });
  body.querySelectorAll("[data-del-block]").forEach((el) => el.addEventListener("click", () => {
    readDraft(body).explain.splice(Number(el.dataset.delBlock), 1);
    rerender();
  }));
  body.querySelectorAll('[data-bf="type"]').forEach((el) => el.addEventListener("change", () => {
    const draft = readDraft(body);
    const rows = [...body.querySelectorAll("#explainList [data-b]")];
    const index = rows.indexOf(el.closest("[data-b]"));
    draft.explain[index] = { type: el.value, text: "", items: [], lines: [], title: "" };
    rerender();
  }));

  const questionsOf = (draft, scope) => (scope === "L" ? draft.questions : draft.sections[Number(scope.slice(1))].questions);
  body.querySelector("#addQuestion")?.addEventListener("click", () => {
    const draft = readDraft(body);
    draft.questions.push(blankQuestion(nextQuestionId(draft.questions)));
    rerender();
  });
  body.querySelectorAll('[data-add-q][data-scope]').forEach((el) => el.addEventListener("click", () => {
    const draft = readDraft(body);
    const list = questionsOf(draft, el.dataset.scope);
    list.push(blankQuestion(nextQuestionId(list)));
    rerender();
  }));
  body.querySelectorAll("[data-del-q]").forEach((el) => el.addEventListener("click", () => {
    const draft = readDraft(body);
    questionsOf(draft, el.dataset.scope).splice(Number(el.dataset.delQ), 1);
    rerender();
  }));
  body.querySelectorAll("[data-add-opt]").forEach((el) => el.addEventListener("click", () => {
    const draft = readDraft(body);
    questionsOf(draft, el.dataset.scope)[Number(el.dataset.addOpt)].options.push("");
    rerender();
  }));
  body.querySelectorAll('[data-qf="type"]').forEach((el) => el.addEventListener("change", () => {
    const draft = readDraft(body);
    const section = el.closest("[data-s]");
    const scope = section ? `s${Number(section.dataset.s)}` : "L";
    const container = section || body.querySelector("#questionList");
    const index = [...container.querySelectorAll("[data-q]")].indexOf(el.closest("[data-q]"));
    const list = questionsOf(draft, scope);
    list[index] = { ...list[index], type: el.value };
    if (el.value === "gap" && !list[index].accepted?.length) list[index].accepted = [""];
    if (el.value !== "gap" && (!list[index].options || list[index].options.length < 2)) list[index].options = ["", ""];
    rerender();
  }));

  body.querySelector("#addSection")?.addEventListener("click", () => {
    const draft = readDraft(body);
    draft.sections.push({
      id: `s${draft.sections.length + 1}`, title: "", group: "", instructions: "",
      passage: "", audioScript: "", questions: [blankQuestion("q1")],
    });
    rerender();
  });
  body.querySelectorAll("[data-del-sec]").forEach((el) => el.addEventListener("click", () => {
    readDraft(body).sections.splice(Number(el.dataset.delSec), 1);
    rerender();
  }));
  body.querySelector("#addWriting")?.addEventListener("click", () => {
    const draft = readDraft(body);
    draft.writing.push({ id: `w${draft.writing.length + 1}`, task: "2", prompt: "", minWords: 250 });
    rerender();
  });
  body.querySelectorAll("[data-del-w]").forEach((el) => el.addEventListener("click", () => {
    readDraft(body).writing.splice(Number(el.dataset.delW), 1);
    rerender();
  }));

  body.querySelector("#saveItem").addEventListener("click", () => guard(document.getElementById("app"), async () => {
    const draft = readDraft(body);
    const id = (draft.id || "").trim();
    if (!id) {
      toast("ID kiriting.", "bad");
      return;
    }
    const payload = { ...draft };
    delete payload.kind;
    payload.stage = Number(payload.stage) || 1;
    payload.minutes = Number(payload.minutes) || 15;
    if (draft.kind === "lesson") {
      payload.order = Number(payload.order) || 0;
      payload.explain = payload.explain.filter((b) =>
        (b.text || "").trim() || (b.items || []).length || (b.lines || []).length);
      const video = { id: payload.videoId || "", title: payload.videoTitle || "", query: payload.videoQuery || "" };
      delete payload.videoId;
      delete payload.videoTitle;
      delete payload.videoQuery;
      payload.video = video;
      payload.questions = payload.questions.map(cleanQuestion);
    } else {
      payload.sections = payload.sections.map((s) => ({ ...s, questions: s.questions.map(cleanQuestion) }));
      payload.writing = payload.writing.map((w) => ({ ...w, task: Number(w.task) || 2, minWords: Number(w.minWords) || 250 }));
    }
    const res = await api.put(`/api/admin/item/${draft.kind}/${encodeURIComponent(id)}`,
      { payload, revision: state.revision }, authHeaders());
    state.revision = res.revision;
    state.draft = null;
    state.course = "";
    toast("Material saqlandi.", "good");
    renderItems(body);
  }));
}

function cleanQuestion(q) {
  const out = { id: q.id, type: q.type, prompt: q.prompt };
  if (q.explain) out.explain = q.explain;
  if (q.skill) out.skill = q.skill;
  if (q.type === "gap") {
    out.accepted = q.accepted || [];
  } else {
    out.options = q.options || [];
    out.answer = Number(q.answer) || 0;
  }
  return out;
}

/* ---------------- students, payments, settings ---------------- */

function askValue(title, { type = "text", placeholder = "", hint = "" } = {}) {
  return new Promise((resolve) => {
    let settled = false;
    const { close, root } = openModal(
      `<div class="spread"><h2>${esc(title)}</h2><button class="modal-close" data-x>&times;</button></div>
       <label class="field" style="margin-top:10px">
         <input type="${type}" data-value placeholder="${esc(placeholder)}">
         ${hint ? `<span class="hint">${esc(hint)}</span>` : ""}
       </label>
       <div class="row" style="justify-content:flex-end;margin-top:18px">
         <button class="btn ghost" data-cancel>Bekor qilish</button>
         <button class="btn primary" data-ok>Saqlash</button>
       </div>`,
      { onClose: () => { if (!settled) { settled = true; resolve(null); } } }
    );
    const input = root.querySelector("[data-value]");
    setTimeout(() => input.focus(), 30);
    root.querySelector("[data-x]").onclick = close;
    root.querySelector("[data-cancel]").onclick = close;
    root.querySelector("[data-ok]").onclick = () => {
      settled = true;
      const value = input.value.trim();
      close();
      resolve(value || null);
    };
  });
}

async function renderStudents(body) {
  const data = await api.get("/api/admin/students", authHeaders());
  body.innerHTML = `
    <div class="admin-toolbar"><span class="pill">${data.students.length} ta o'quvchi</span></div>
    <div class="card">
      ${data.students.length ? data.students.map((s) => `
        <div class="admin-item" style="align-items:flex-start;flex-direction:column;gap:8px">
          <div class="spread" style="width:100%">
            <b>${esc(s.name)}</b>
            <span class="pill ${s.access ? "good" : "warn"}">${s.access ? "dostup bor" : "dostup yo'q"}</span>
          </div>
          <span class="tiny muted">
            ${esc(s.phone || "telefon biriktirilmagan")} · ${s.xp} XP · ${s.results || 0} natija
            ${s.plan ? ` · ${esc(s.plan)}` : ""}${s.expires_at ? ` · ${formatDate(s.expires_at)} gacha` : ""}
            ${s.lastActivity ? ` · so'nggi faollik ${formatDate(s.lastActivity)}` : ""}
          </span>
          <div class="row" style="flex-wrap:wrap;gap:8px">
            <button class="btn sm ${s.access ? "ghost" : "primary"}" data-access="${esc(s.id)}" data-on="${s.access ? "0" : "1"}">
              ${s.access ? "Dostupni olish" : "Dostup berish"}
            </button>
            <button class="btn sm ghost" data-pass="${esc(s.id)}">Parol berish</button>
            <button class="btn sm ghost" data-phone="${esc(s.id)}">Telefon</button>
          </div>
        </div>`).join("")
      : `<p class="muted">Hozircha ro'yxatdan o'tgan o'quvchi yo'q.</p>`}
    </div>`;

  body.querySelectorAll("[data-access]").forEach((el) => el.addEventListener("click", async () => {
    const turnOn = el.dataset.on === "1";
    if (!turnOn) {
      const yes = await confirmDialog("Dostupni olasizmi? O'quvchi pullik darslarni ko'ra olmay qoladi.", { ok: "Olish", danger: true });
      if (!yes) return;
    }
    await guard(document.getElementById("app"), async () => {
      await api.post(`/api/admin/students/${encodeURIComponent(el.dataset.access)}/access`,
        { access: turnOn, plan: "", days: 0 }, authHeaders());
      toast(turnOn ? "Dostup berildi." : "Dostup olindi.", "good");
      await renderStudents(body);
    });
  }));

  body.querySelectorAll("[data-pass]").forEach((el) => el.addEventListener("click", async () => {
    const password = await askValue("Yangi parol", { type: "password", hint: "Kamida 6 ta belgi." });
    if (!password) return;
    await guard(document.getElementById("app"), async () => {
      await api.post(`/api/admin/students/${encodeURIComponent(el.dataset.pass)}/password`, { password }, authHeaders());
      toast("Parol o'rnatildi.", "good");
    });
  }));

  body.querySelectorAll("[data-phone]").forEach((el) => el.addEventListener("click", async () => {
    const phone = await askValue("Telefon raqam", { placeholder: "998901234567", hint: "Faqat raqamlar, 7–15 ta." });
    if (!phone) return;
    await guard(document.getElementById("app"), async () => {
      await api.post(`/api/admin/students/${encodeURIComponent(el.dataset.phone)}/phone`, { phone }, authHeaders());
      toast("Telefon yangilandi.", "good");
      await renderStudents(body);
    });
  }));
}

async function renderPayments(body) {
  const data = await api.get(`/api/admin/payments?status=${state.payStatus}`, authHeaders());
  body.innerHTML = `
    <div class="admin-toolbar">
      ${[["", "Barchasi"], ["pending", "Kutilmoqda"], ["approved", "Tasdiqlangan"], ["rejected", "Rad etilgan"]].map(([value, label]) =>
        `<button class="btn ${state.payStatus === value ? "primary" : "ghost"} sm" data-pay="${value}">${label}</button>`).join("")}
      <span class="pill">${data.payments.length} ta</span>
    </div>
    <div class="card">
      ${data.payments.length ? data.payments.map((p) => `
        <div class="admin-item" style="align-items:flex-start;flex-direction:column;gap:8px">
          <div class="spread" style="width:100%">
            <b>${esc(p.studentName || p.student_id)} · ${esc(p.plan)}</b>
            <span class="pill ${p.status === "approved" ? "good" : p.status === "rejected" ? "bad" : "warn"}">${esc(p.status)}</span>
          </div>
          <span class="tiny muted">${esc(p.studentPhone || "")} · ${formatDate(p.created_at)}${p.amount ? ` · ${p.amount} so'm` : ""}</span>
          ${p.note ? `<span class="tiny">${esc(p.note)}</span>` : ""}
          ${p.status === "pending" ? `<div class="row" style="gap:8px">
            <button class="btn sm primary" data-review="${esc(p.id)}" data-status="approved">Tasdiqlash</button>
            <button class="btn sm ghost" data-review="${esc(p.id)}" data-status="rejected">Rad etish</button>
          </div>` : ""}
        </div>`).join("")
      : `<p class="muted">To'lov so'rovlari yo'q.</p>`}
    </div>`;

  body.querySelectorAll("[data-pay]").forEach((el) => el.addEventListener("click", () => {
    state.payStatus = el.dataset.pay;
    guard(document.getElementById("app"), () => renderPayments(body));
  }));
  body.querySelectorAll("[data-review]").forEach((el) => el.addEventListener("click", () => {
    guard(document.getElementById("app"), async () => {
      await api.post(`/api/admin/payments/${encodeURIComponent(el.dataset.review)}/review`,
        { status: el.dataset.status }, authHeaders());
      toast(el.dataset.status === "approved" ? "To'lov tasdiqlandi, dostup ochildi." : "So'rov rad etildi.", "good");
      await renderPayments(body);
    });
  }));
}

async function renderSettings(body) {
  const data = await api.get("/api/admin/settings", authHeaders());
  const plans = data.plans || [];
  const pay = data.payment || {};
  const gift = data.gift || {};
  body.innerHTML = `
    <article class="card">
      <div class="card-title"><h3>Tariflar</h3><span class="pill">obuna paneli</span></div>
      ${plans.map((p, i) => `
        <div class="grid three" data-plan="${i}" style="margin-bottom:10px">
          <label class="field"><span>Nom</span><input data-p="title" value="${esc(p.title || "")}"></label>
          <label class="field"><span>Kun</span><input type="number" data-p="days" value="${Number(p.days) || 30}"></label>
          <label class="field"><span>Narx (so'm)</span><input type="number" data-p="price" value="${Number(p.price) || 0}"></label>
        </div>`).join("")}
    </article>

    <article class="card section-gap">
      <div class="card-title"><h3>To'lov ma'lumotlari</h3></div>
      <div class="grid three">
        <label class="field"><span>Karta raqam</span><input data-pay="card" value="${esc(pay.card || "")}"></label>
        <label class="field"><span>Karta egasi</span><input data-pay="holder" value="${esc(pay.holder || "")}"></label>
        <label class="field"><span>Telegram</span><input data-pay="telegram" value="${esc(pay.telegram || "")}"></label>
      </div>
    </article>

    <article class="card section-gap">
      <div class="card-title"><h3>Oylik sovg'a</h3></div>
      <div class="grid two">
        <label class="field"><span>Sovg'a nomi</span><input data-gift="title" value="${esc(gift.title || "")}"></label>
        <label class="field"><span>Izoh</span><input data-gift="note" value="${esc(gift.note || "")}"></label>
      </div>
    </article>

    <div class="exam-actions">
      <button class="btn primary lg" id="saveSettings">Saqlash</button>
    </div>`;

  body.querySelector("#saveSettings").addEventListener("click", () => guard(document.getElementById("app"), async () => {
    const nextPlans = plans.map((p, i) => {
      const row = body.querySelector(`[data-plan="${i}"]`);
      return {
        id: p.id,
        title: row.querySelector('[data-p="title"]').value.trim(),
        days: Number(row.querySelector('[data-p="days"]').value) || 30,
        price: Number(row.querySelector('[data-p="price"]').value) || 0,
      };
    });
    const payment = {};
    body.querySelectorAll("[data-pay]").forEach((el) => { payment[el.dataset.pay] = el.value.trim(); });
    const giftOut = {};
    body.querySelectorAll("[data-gift]").forEach((el) => { giftOut[el.dataset.gift] = el.value.trim(); });
    await api.put("/api/admin/settings", { plans: nextPlans, payment, gift: giftOut }, authHeaders());
    toast("Sozlamalar saqlandi.", "good");
    await renderSettings(body);
  }));
}

/* ---------------- student questions ---------------- */

async function renderQuestions(body) {
  const data = await api.get(
    `/api/admin/questions?status=${state.status}&page=1&page_size=50`, authHeaders());
  body.innerHTML = `
    <div class="admin-toolbar">
      ${[["", "Barchasi"], ["open", "Javobsiz"], ["answered", "Javoblangan"]].map(([value, label]) =>
        `<button class="btn ${state.status === value ? "primary" : "ghost"} sm" data-status="${value}">${label}</button>`).join("")}
      <span class="pill">${data.total} ta</span>
    </div>
    ${data.items.length ? data.items.map((q) => `
      <article class="card section-gap">
        <div class="card-title">
          <h3>${esc(q.title)}</h3>
          <span class="pill ${q.answer ? "good" : "warn"}">${q.answer ? "javob berilgan" : "javob kutmoqda"}</span>
        </div>
        <p class="tiny muted">${esc(q.student_name)} · ${formatDate(q.created_at)}${q.context ? ` · ${esc(q.context)}` : ""}</p>
        <p>${esc(q.body)}</p>
        <div class="admin-answer">
          <label class="field"><span>Javob</span>
            <textarea data-answer="${esc(q.id)}">${esc(q.answer || "")}</textarea>
          </label>
          <div class="row">
            <button class="btn primary sm" data-send="${esc(q.id)}">${q.answer ? "Javobni yangilash" : "Javob yuborish"}</button>
          </div>
        </div>
      </article>`).join("")
    : `<div class="card empty"><p class="muted">Savollar yo'q.</p></div>`}`;

  body.querySelectorAll("[data-status]").forEach((el) => el.addEventListener("click", () => {
    state.status = el.dataset.status;
    renderQuestions(body);
  }));
  body.querySelectorAll("[data-send]").forEach((el) => el.addEventListener("click", async () => {
    const id = el.dataset.send;
    const answer = body.querySelector(`[data-answer="${CSS.escape(id)}"]`).value.trim();
    if (!answer) {
      toast("Javobni yozing.", "bad");
      return;
    }
    await guard(document.getElementById("app"), async () => {
      await api.post(`/api/admin/questions/${encodeURIComponent(id)}/answer`, { answer }, authHeaders());
      toast("Javob yuborildi.", "good");
      renderQuestions(body);
    });
  }));
}
