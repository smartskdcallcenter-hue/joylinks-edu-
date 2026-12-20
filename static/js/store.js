import { api, getToken, setToken } from "./api.js";

const K_STUDENT = "eduprep.student.v1";
const K_AI = "eduprep.ai.v1";

function read(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function write(key, value) {
  try {
    if (value == null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage may be unavailable */
  }
}

export const store = {
  get student() {
    return read(K_STUDENT, null);
  },
  get token() {
    return getToken();
  },
  setSession(student, token) {
    write(K_STUDENT, student);
    setToken(token);
  },
  setStudent(student) {
    write(K_STUDENT, student);
  },
  clearStudent() {
    write(K_STUDENT, null);
    setToken("");
  },
  get ai() {
    return read(K_AI, { provider: "", apiKey: "", model: "", baseUrl: "" });
  },
  setAi(ai) {
    write(K_AI, ai);
  },
  get hasAiKey() {
    return Boolean((this.ai.apiKey || "").trim());
  },
};

let catalogPromise = null;
let progressPromise = null;
let progressCache = null;
let subscriptionPromise = null;

export function loadCatalog(force = false) {
  if (!catalogPromise || force) {
    catalogPromise = api.get("/api/catalog");
  }
  return catalogPromise;
}

export function loadProgress(force = false) {
  const student = store.student;
  if (!student) return Promise.reject(new Error("no student"));
  if (!progressPromise || force) {
    progressPromise = api
      .get("/api/progress/" + encodeURIComponent(student.id))
      .then((p) => {
        progressCache = p;
        return p;
      })
      .catch((err) => {
        progressPromise = null;
        throw err;
      });
  }
  return progressPromise;
}

export function cachedProgress() {
  return progressCache;
}

export function invalidateProgress() {
  progressPromise = null;
}

export function loadSubscription(force = false) {
  if (!subscriptionPromise || force) {
    subscriptionPromise = api.get("/api/subscription").catch((err) => {
      subscriptionPromise = null;
      throw err;
    });
  }
  return subscriptionPromise;
}

export function invalidateSubscription() {
  subscriptionPromise = null;
}

export async function hasAccess() {
  try {
    const sub = await loadSubscription();
    return Boolean(sub.access);
  } catch {
    return false;
  }
}

export function findCourse(catalog, id) {
  return (catalog?.courses || []).find((c) => c.id === id);
}

export function findLessonMeta(catalog, id) {
  for (const course of catalog?.courses || []) {
    const lesson = course.lessons.find((l) => l.id === id);
    if (lesson) return { course, lesson };
  }
  return null;
}

export function findMockMeta(catalog, id) {
  for (const course of catalog?.courses || []) {
    const mock = course.mocks.find((m) => m.id === id);
    if (mock) return { course, mock };
  }
  return null;
}

export function nextLessonAfter(catalog, lessonId) {
  const found = findLessonMeta(catalog, lessonId);
  if (!found) return null;
  const { course } = found;
  const idx = course.lessons.findIndex((l) => l.id === lessonId);
  return course.lessons[idx + 1] || null;
}

export function initials(name) {
  return (name || "?")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();
}
