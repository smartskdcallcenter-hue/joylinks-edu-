export function initTelegram() {
  const tg = window.Telegram?.WebApp;
  if (!tg) return;
  try {
    tg.ready();
    tg.expand();
    const nameInput = document.getElementById("loginName");
    const user = tg.initDataUnsafe?.user;
    if (nameInput && !nameInput.value && user) {
      const full = [user.first_name, user.last_name].filter(Boolean).join(" ").trim();
      if (full) nameInput.value = full.slice(0, 60);
    }
  } catch (e) {}
}
