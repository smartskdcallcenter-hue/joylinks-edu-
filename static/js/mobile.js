let disposeMobile = null;

/** Initialize once after the shell exists. Returns an optional teardown function. */
export function initMobile() {
  if (disposeMobile) return disposeMobile;

  const sidebar = document.getElementById("sidebar");
  const menuBtn = document.getElementById("menuBtn");
  const tabMenu = document.getElementById("tabMenu");
  const shell = document.getElementById("shell");
  const main = shell?.querySelector(".main");
  if (!sidebar || !menuBtn || !shell || !main) return () => {};

  const login = document.getElementById("login");
  const modalRoot = document.getElementById("modalRoot");
  const topbar = shell.querySelector(".topbar");
  const media = window.matchMedia("(max-width: 900px)");
  const body = document.body;
  const focusSelector = 'a[href], button, input, select, textarea, summary, [tabindex], [contenteditable="true"]';
  const remember = (el, names) => Object.fromEntries(names.map((name) => [name, el.getAttribute(name)]));
  const restore = (el, attrs) => Object.entries(attrs).forEach(([name, value]) => {
    if (value === null) el.removeAttribute(name);
    else el.setAttribute(name, value);
  });
  const sidebarAttrs = remember(sidebar, ["role", "aria-modal", "aria-label", "aria-hidden", "tabindex", "inert"]);
  const menuAttrs = remember(menuBtn, ["aria-controls", "aria-expanded", "aria-haspopup"]);
  const oldTopbarHeight = shell.style.getPropertyValue("--topbar-height");
  const oldTopbarPriority = shell.style.getPropertyPriority("--topbar-height");

  const overlay = document.createElement("div");
  overlay.className = "sidebar-overlay";
  overlay.hidden = true;
  overlay.setAttribute("aria-hidden", "true");
  // Keep it in the shell so a hidden/login-only app never exposes the overlay.
  sidebar.after(overlay);

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "sidebar-close";
  closeBtn.setAttribute("aria-label", "Menyuni yopish");
  closeBtn.textContent = "\u00d7";
  sidebar.prepend(closeBtn);

  let opened = false;
  let returnFocus = null;
  let mainWasInert = false;
  let scrollState = null;

  const visible = (el) => el instanceof HTMLElement && el.isConnected &&
    !el.closest("[inert]") && el.getClientRects().length > 0 &&
    getComputedStyle(el).visibility !== "hidden";
  const hasModal = () => Boolean(modalRoot?.querySelector(".modal-back"));
  const shellAvailable = () => visible(shell) && !visible(login);
  const focus = (el) => {
    if (visible(el) && !el.matches(":disabled")) {
      el.focus({ preventScroll: true });
      return document.activeElement === el;
    }
    return false;
  };
  const restoreProperty = (el, name, value, priority = "") => {
    if (value) el.style.setProperty(name, value, priority);
    else el.style.removeProperty(name);
  };

  function updateTopbarHeight() {
    const height = topbar?.getBoundingClientRect().height;
    if (height) shell.style.setProperty("--topbar-height", `${Math.ceil(height)}px`);
  }

  function lockScroll() {
    scrollState = {
      x: window.scrollX,
      y: window.scrollY,
      top: body.style.getPropertyValue("--mobile-scroll-top"),
      priority: body.style.getPropertyPriority("--mobile-scroll-top"),
    };
    body.style.setProperty("--mobile-scroll-top", `${-scrollState.y}px`);
    body.classList.add("mobile-nav-open");
  }

  function unlockScroll() {
    if (!scrollState) return;
    body.classList.remove("mobile-nav-open");
    restoreProperty(body, "--mobile-scroll-top", scrollState.top, scrollState.priority);
    // Avoid the document's smooth scrolling when restoring the fixed body's offset.
    window.scrollTo({ left: scrollState.x, top: scrollState.y, behavior: "instant" });
    scrollState = null;
  }

  function closedState() {
    sidebar.classList.remove("open");
    overlay.hidden = true;
    menuBtn.setAttribute("aria-controls", sidebar.id);
    menuBtn.setAttribute("aria-expanded", "false");
    if (media.matches) menuBtn.setAttribute("aria-haspopup", "dialog");
    else restore(menuBtn, { "aria-haspopup": menuAttrs["aria-haspopup"] });
    restore(sidebar, sidebarAttrs);
    if (media.matches) {
      sidebar.inert = true;
      sidebar.setAttribute("aria-hidden", "true");
    }
  }

  function closeDrawer(restoreFocus = true) {
    if (!opened) return;
    opened = false;
    main.inert = mainWasInert;
    unlockScroll();

    // Move focus out before marking the mobile drawer aria-hidden/inert.
    if (restoreFocus && shellAvailable()) {
      const target = media.matches ? menuBtn : (sidebar.querySelector(".nav a.active") || sidebar.querySelector(".nav a"));
      if (!focus(returnFocus)) focus(target);
    } else if (sidebar.contains(document.activeElement)) {
      document.activeElement.blur();
    }
    returnFocus = null;
    closedState();
  }

  function openDrawer() {
    if (opened || !media.matches || !shellAvailable() || hasModal()) return;
    returnFocus = document.activeElement;
    mainWasInert = main.inert;
    opened = true;
    sidebar.inert = false;
    sidebar.removeAttribute("aria-hidden");
    sidebar.setAttribute("role", "dialog");
    sidebar.setAttribute("aria-modal", "true");
    sidebar.setAttribute("aria-label", sidebarAttrs["aria-label"] || "Menyu");
    sidebar.setAttribute("tabindex", "-1");
    sidebar.classList.add("open");
    overlay.hidden = false;
    menuBtn.setAttribute("aria-expanded", "true");
    lockScroll();
    focus(closeBtn);
    main.inert = true;
  }

  const onMenu = () => opened ? closeDrawer() : openDrawer();
  const onClose = () => closeDrawer();
  const onSidebarClick = (event) => {
    // Capture runs before switchProfile opens its confirmation modal.
    if (event.target instanceof Element && event.target.closest("a[href], #switchProfile")) closeDrawer();
  };
  const onKeydown = (event) => {
    if (!opened) return;
    if (!shellAvailable() || hasModal()) {
      closeDrawer(false);
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      closeDrawer();
    } else if (event.key === "Tab") {
      const items = [...sidebar.querySelectorAll(focusSelector)]
        .filter((el) => el.tabIndex >= 0 && !el.matches(":disabled") && visible(el));
      const first = items[0] || sidebar;
      const last = items[items.length - 1] || sidebar;
      const active = document.activeElement;
      if (!items.includes(active) || (event.shiftKey && active === first) || (!event.shiftKey && active === last)) {
        event.preventDefault();
        focus(event.shiftKey ? last : first);
      }
    }
  };
  const onFocus = (event) => {
    if (!opened) return;
    if (!shellAvailable() || hasModal()) closeDrawer(false);
    else if (!sidebar.contains(event.target)) focus(closeBtn);
  };
  const onBreakpoint = () => {
    closeDrawer();
    // Desktop links may own focus when a resize makes the sidebar a closed drawer.
    if (media.matches && sidebar.contains(document.activeElement)) focus(menuBtn);
    closedState();
    updateTopbarHeight();
  };
  const onVisibility = () => {
    if (opened && (!shellAvailable() || hasModal())) closeDrawer(false);
    updateTopbarHeight();
  };

  menuBtn.addEventListener("click", onMenu);
  closeBtn.addEventListener("click", onClose);
  overlay.addEventListener("click", onClose);
  sidebar.addEventListener("click", onSidebarClick, true);
  document.addEventListener("keydown", onKeydown, true);
  document.addEventListener("focusin", onFocus);
  window.addEventListener("hashchange", onClose);
  window.addEventListener("resize", updateTopbarHeight);
  if (media.addEventListener) media.addEventListener("change", onBreakpoint);
  else media.addListener(onBreakpoint);
  // The phone tab bar's last slot opens the same drawer as the topbar button.
  tabMenu?.addEventListener("click", onMenu);

  const visibilityObserver = new MutationObserver(onVisibility);
  visibilityObserver.observe(shell, { attributes: true, attributeFilter: ["class", "hidden"] });
  if (login) visibilityObserver.observe(login, { attributes: true, attributeFilter: ["class", "hidden"] });
  if (modalRoot) visibilityObserver.observe(modalRoot, { childList: true });
  const resizeObserver = typeof ResizeObserver !== "undefined" ? new ResizeObserver(updateTopbarHeight) : null;
  if (topbar) resizeObserver?.observe(topbar);
  onBreakpoint();

  disposeMobile = () => {
    closeDrawer();
    visibilityObserver.disconnect();
    resizeObserver?.disconnect();
    menuBtn.removeEventListener("click", onMenu);
    closeBtn.removeEventListener("click", onClose);
    overlay.removeEventListener("click", onClose);
    sidebar.removeEventListener("click", onSidebarClick, true);
    tabMenu?.removeEventListener("click", onMenu);
    document.removeEventListener("keydown", onKeydown, true);
    document.removeEventListener("focusin", onFocus);
    window.removeEventListener("hashchange", onClose);
    window.removeEventListener("resize", updateTopbarHeight);
    if (media.removeEventListener) media.removeEventListener("change", onBreakpoint);
    else media.removeListener(onBreakpoint);
    restore(sidebar, sidebarAttrs);
    restore(menuBtn, menuAttrs);
    restoreProperty(shell, "--topbar-height", oldTopbarHeight, oldTopbarPriority);
    sidebar.classList.remove("open");
    overlay.remove();
    closeBtn.remove();
    disposeMobile = null;
  };
  return disposeMobile;
}
