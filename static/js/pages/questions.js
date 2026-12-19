import { api } from "../api.js";
import { store } from "../store.js";
import { esc, setPage, setActiveNav, toast, formatDate } from "../ui.js";

export async function Questions() {
  setActiveNav("questions");
  setPage("Savollarim", "O'qituvchiga savol yuboring va javoblarni kuzating");
  const app = document.getElementById("app");
  const student = store.student;
  if (!student) {
    app.innerHTML = `<div class="card empty"><p class="muted">Avval profil bilan kiring.</p></div>`;
    return;
  }

  const paint = async () => {
    const data = await api.get(`/api/questions/${encodeURIComponent(student.id)}`);
    app.innerHTML = `
      <article class="card">
        <div class="card-title"><h2>Savol yuborish</h2><span class="pill">${esc(student.name || "")}</span></div>
        <form id="askForm" class="stack">
          <label class="field">
            <span>Mavzu</span>
            <input id="askTitle" maxlength="200" placeholder="Masalan: Listening da raqamlarni eshitmayapman" required>
          </label>
          <label class="field">
            <span>Savol</span>
            <textarea id="askBody" maxlength="4000" placeholder="Nimani tushunmadingiz? Qaysi dars yoki mock haqida gap ketayotganini yozing." required></textarea>
          </label>
          <label class="field">
            <span>Manba (ixtiyoriy)</span>
            <input id="askContext" maxlength="200" placeholder="Masalan: IELTS Listening, 2-bosqich">
          </label>
          <div class="row">
            <button class="btn primary" type="submit">Yuborish</button>
            <span class="tiny muted">Bir daqiqada 5 ta savoldan ko'p yuborib bo'lmaydi.</span>
          </div>
        </form>
      </article>

      <article class="card section-gap">
        <div class="card-title"><h2>Mening savollarim</h2><span class="pill">${data.total} ta</span></div>
        ${data.items.length ? data.items.map((q) => `
          <div class="admin-item" style="align-items:flex-start;flex-direction:column">
            <div class="spread" style="width:100%">
              <b>${esc(q.title)}</b>
              <span class="pill ${q.answer ? "good" : "warn"}">${q.answer ? "javob berildi" : "javob kutilmoqda"}</span>
            </div>
            <span class="tiny muted">${formatDate(q.created_at)}${q.context ? ` · ${esc(q.context)}` : ""}</span>
            <p style="margin:6px 0 0">${esc(q.body)}</p>
            ${q.answer ? `<div class="note" style="margin-top:10px"><b>Javob:</b> ${esc(q.answer)}</div>` : ""}
          </div>`).join("")
        : `<p class="muted">Hozircha savol yubormagansiz.</p>`}
      </article>`;

    app.querySelector("#askForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = app.querySelector("#askTitle").value.trim();
      const body = app.querySelector("#askBody").value.trim();
      const context = app.querySelector("#askContext").value.trim();
      if (title.length < 3 || body.length < 5) {
        toast("Mavzu va savolni to'liqroq yozing.", "bad");
        return;
      }
      try {
        await api.post("/api/questions", { student_id: student.id, title, body, context });
        toast("Savol yuborildi.", "good");
        paint();
      } catch (err) {
        toast(err.message || "Yuborishda xatolik", "bad");
      }
    });
  };

  await paint();
}
