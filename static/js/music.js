// Original synthesized English-style background songs: no recordings or network requests.
const STORAGE_KEY = "eduprep.music";
const GESTURES = ["pointerdown", "pointerup", "keydown"];
// Voice levels are tuned for a 100% slider; the limiter absorbs the headroom.
const OUTPUT_GAIN = 2.2;

// chords: [bass note, ...pad notes] in MIDI numbers. scale: semitones above root.
const SONGS = [
  {
    title: "Rainy London", genre: "Lo-fi hip hop", bpm: 78, swing: 0.14, bars: 16,
    root: 57, scale: [0, 3, 5, 7, 10], leadDensity: 4,
    chords: [[45, 57, 60, 64, 67], [50, 57, 60, 62, 65], [43, 55, 59, 62, 65], [48, 55, 59, 60, 64]],
    pad: { type: "triangle", level: 0.045, cutoff: 1200 },
    lead: { type: "sine", level: 0.05, cutoff: 2200 },
    bass: { level: 0.09, len: 6, positions: [0, 10] },
    kick: [0, 10], snare: [4, 12], hat: [0, 2, 4, 6, 8, 10, 12, 14],
    kickLevel: 0.16, snareLevel: 0.05, hatLevel: 0.02,
  },
  {
    title: "Camden Indie", genre: "Indie pop", bpm: 112, swing: 0, bars: 16,
    root: 60, scale: [0, 2, 4, 7, 9], leadDensity: 5,
    chords: [[48, 60, 64, 67], [43, 59, 62, 67], [45, 60, 64, 69], [41, 60, 65, 69]],
    pad: { type: "sawtooth", level: 0.022, cutoff: 1500 },
    lead: { type: "triangle", level: 0.05, cutoff: 2600 },
    bass: { level: 0.08, len: 3, positions: [0, 6, 8, 14] },
    kick: [0, 8], snare: [4, 12], hat: [0, 2, 4, 6, 8, 10, 12, 14],
    kickLevel: 0.15, snareLevel: 0.05, hatLevel: 0.022,
  },
  {
    title: "Thames Jazz Hop", genre: "Jazz hop", bpm: 88, swing: 0.2, bars: 16,
    root: 62, scale: [0, 3, 5, 7, 10], leadDensity: 4,
    chords: [[50, 57, 60, 64, 65], [43, 57, 59, 62, 65], [48, 55, 59, 62, 64], [45, 57, 60, 64, 67]],
    pad: { type: "sine", level: 0.05, cutoff: 1800 },
    lead: { type: "sine", level: 0.045, cutoff: 2400 },
    bass: { level: 0.085, len: 5, positions: [0, 6, 8, 12] },
    kick: [0, 8], snare: [4, 12], hat: [0, 4, 6, 8, 12, 14],
    kickLevel: 0.13, snareLevel: 0.04, hatLevel: 0.018,
  },
  {
    title: "Shoreditch Synth", genre: "Synthwave", bpm: 100, swing: 0, bars: 16,
    root: 53, scale: [0, 3, 5, 7, 10], leadDensity: 6,
    chords: [[41, 56, 60, 65], [37, 56, 61, 65], [44, 56, 60, 63], [39, 55, 58, 63]],
    pad: { type: "sawtooth", level: 0.026, cutoff: 900 },
    lead: { type: "square", level: 0.028, cutoff: 1900 },
    bass: { level: 0.09, len: 2, positions: [0, 2, 4, 6, 8, 10, 12, 14] },
    kick: [0, 8], snare: [4, 12], hat: [0, 2, 4, 6, 8, 10, 12, 14],
    kickLevel: 0.16, snareLevel: 0.055, hatLevel: 0.016,
  },
  {
    title: "Cotswold Morning", genre: "Acoustic folk", bpm: 96, swing: 0, bars: 16,
    root: 55, scale: [0, 2, 4, 7, 9], leadDensity: 3,
    chords: [[43, 59, 62, 67], [40, 59, 64, 67], [48, 60, 64, 67], [50, 57, 62, 66]],
    pad: { type: "triangle", level: 0.04, cutoff: 1700 },
    lead: { type: "triangle", level: 0.05, cutoff: 2800 },
    bass: { level: 0.075, len: 8, positions: [0] },
    kick: [], snare: [], hat: [0, 4, 8, 12],
    kickLevel: 0, snareLevel: 0, hatLevel: 0.012,
  },
];

let initialized = false;
let enabled = true;
let volume = 15;
let ducked = false;
let pageActive = true;
let supported = true;
let unlocked = false;
let needsGesture = true;
let gesturesArmed = false;
let playing = false;
let context = null;
let master = null;
let limiter = null;
let noise = null;
let AudioContextClass = null;
let button = null;
let slider = null;
let label = null;
let timer = null;
let song = null;
let songIndex = -1;
let plan = [];
let stepIndex = 0;
let nextStepAt = 0;
let resumeAttempt = 0;
let resumeInFlight = false;
const voices = new Set();
// Real recordings from /api/music (static/audio/) take priority over the synth songs.
let tracks = [];
let fileMode = false;
let trackIndex = -1;
let audioEl = null;
let filePlayAttempt = 0;
let fileFailures = 0;

function visible() {
  return pageActive && !document.hidden;
}

function routePaused() {
  // Match the router's query stripping and empty-segment normalization.
  const parts = window.location.hash.replace(/^#/, "").split("?")[0].split("/").filter(Boolean);
  return parts[0] === "speaking" || parts[0] === "mock";
}

function shouldPlay() {
  return supported && enabled && volume > 0 && visible() && button?.getClientRects().length > 0 && !routePaused() && !ducked;
}

function savePreference() {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ enabled, volume }));
  } catch {
    // Private browsing and storage restrictions must not disable the controls.
  }
}

function loadPreference() {
  try {
    const saved = JSON.parse(window.localStorage.getItem(STORAGE_KEY));
    if (!saved || typeof saved !== "object") return;
    if (typeof saved.enabled === "boolean") enabled = saved.enabled;
    if (typeof saved.volume === "number" && Number.isFinite(saved.volume)) {
      volume = Math.max(0, Math.min(100, saved.volume));
    }
  } catch {
    // Malformed or unavailable storage falls back to enabled, quiet playback.
  }
}

function render() {
  let state;
  let detail;
  if (!supported) {
    state = "unavailable";
    detail = "Bu brauzerda fon musiqasi mavjud emas.";
  } else if (!enabled) {
    state = "off";
    detail = "Fon musiqasini yoqish.";
  } else if (volume === 0) {
    state = "muted";
    detail = "Fon musiqasini o'chirish. Hozir ovozsiz; eshitish uchun balandligini oshiring.";
  } else if (!visible() || routePaused() || ducked) {
    state = "paused";
    const reason = !visible() ? "sahifa ko'rinmayotgani uchun" : routePaused()
      ? "Speaking yoki mock paytida" : "nutq tinglanayotganida";
    detail = `Fon musiqasini o'chirish. Musiqa ${reason} vaqtincha to'xtatilgan.`;
  } else if (playing && (fileMode ? Boolean(audioEl && !audioEl.paused) : context?.state === "running")) {
    state = "playing";
    detail = "Fon musiqasini o'chirish. Hozir yangramoqda.";
  } else {
    state = "pending";
    detail = "Fon musiqasini o'chirish. Boshlash uchun sahifani bosing yoki klavishdan foydalaning.";
  }

  if (button) {
    button.type = "button";
    button.disabled = !supported;
    button.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M9 18V5l12-2v13M9 9l12-2"/><ellipse cx="6" cy="18" rx="3" ry="2"/><ellipse cx="18" cy="16" rx="3" ry="2"/></svg>';
    button.dataset.musicState = state;
    // Pressed represents the saved on/off preference, not temporary pauses.
    button.setAttribute("aria-pressed", String(supported && enabled));
    button.setAttribute("aria-label", detail);
    button.title = detail;
  }
  if (slider) {
    slider.disabled = !supported;
    slider.value = String(volume);
    slider.setAttribute("aria-label", "Fon musiqasi balandligi");
    slider.setAttribute("aria-valuetext", `${volume}%${volume === 0 ? " (ovozsiz)" : ""}`);
    slider.title = `Fon musiqasi balandligi: ${volume}%`;
  }
  if (label) {
    const track = fileMode ? tracks[trackIndex] : null;
    label.textContent = track ? `${track.title} · Audio` : song ? `${song.title} · ${song.genre}` : "";
    label.title = label.textContent;
  }

  const arm = supported && enabled && volume > 0 && visible() && (!unlocked || needsGesture);
  if (arm !== gesturesArmed) {
    gesturesArmed = arm;
    for (const name of GESTURES) {
      if (arm) document.addEventListener(name, onGesture, true);
      else document.removeEventListener(name, onGesture, true);
    }
  }
}

function adjustVolume() {
  if (fileMode) {
    if (audioEl) audioEl.volume = Math.max(0, Math.min(1, volume / 100));
    return;
  }
  if (!master || !context || context.state === "closed") return;
  master.gain.cancelScheduledValues(context.currentTime);
  master.gain.setTargetAtTime(Math.min(1, (volume / 100) * OUTPUT_GAIN), context.currentTime, 0.12);
}

function stopSound() {
  playing = false;
  if (timer !== null) {
    window.clearTimeout(timer);
    timer = null;
  }
  if (master && context && context.state !== "closed") {
    master.gain.cancelScheduledValues(context.currentTime);
    master.gain.setValueAtTime(0, context.currentTime);
  }
  for (const voice of voices) voice.stop();
  voices.clear();
  if (audioEl && !audioEl.paused) audioEl.pause();
}

function stopAndSuspend() {
  stopSound();
  if (context && context.state !== "suspended" && context.state !== "closed") {
    try {
      Promise.resolve(context.suspend()).catch(() => {});
    } catch {
      // Even if suspension fails, all sources and scheduling are already gone.
    }
  }
}

function failAudio() {
  supported = false;
  stopAndSuspend();
  render();
}

/* ---------------- synthesis ---------------- */

function midiToFreq(midi) {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

function noiseBuffer() {
  if (!noise) {
    noise = context.createBuffer(1, context.sampleRate, context.sampleRate);
    const data = noise.getChannelData(0);
    for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
  }
  return noise;
}

function register(source, nodes, at, endAt) {
  const voice = {
    stop() {
      try { source.stop(); } catch { /* Already ended. */ }
      source.disconnect();
      for (const node of nodes) node.disconnect();
    },
  };
  source.onended = () => {
    voices.delete(voice);
    source.disconnect();
    for (const node of nodes) node.disconnect();
  };
  voices.add(voice);
  source.start(at);
  source.stop(endAt);
}

// Sustained chord tone with a soft attack and a release that overlaps the next bar.
function padNote(type, midi, at, dur, level, cutoff) {
  const oscillator = context.createOscillator();
  const filter = context.createBiquadFilter();
  const envelope = context.createGain();
  oscillator.type = type;
  oscillator.frequency.value = midiToFreq(midi);
  filter.type = "lowpass";
  filter.frequency.value = cutoff;
  envelope.gain.setValueAtTime(0.0001, at);
  envelope.gain.linearRampToValueAtTime(level, at + 0.09);
  envelope.gain.setValueAtTime(level, at + dur * 0.7);
  envelope.gain.linearRampToValueAtTime(0.0001, at + dur);
  oscillator.connect(filter);
  filter.connect(envelope);
  envelope.connect(master);
  register(oscillator, [filter, envelope], at, at + dur + 0.05);
}

// Plucked melody or bass note.
function pluck(type, midi, at, dur, level, cutoff) {
  const oscillator = context.createOscillator();
  const filter = context.createBiquadFilter();
  const envelope = context.createGain();
  oscillator.type = type;
  oscillator.frequency.value = midiToFreq(midi);
  filter.type = "lowpass";
  filter.frequency.value = cutoff;
  envelope.gain.setValueAtTime(0.0001, at);
  envelope.gain.linearRampToValueAtTime(level, at + 0.012);
  envelope.gain.exponentialRampToValueAtTime(0.0001, at + dur);
  oscillator.connect(filter);
  filter.connect(envelope);
  envelope.connect(master);
  register(oscillator, [filter, envelope], at, at + dur + 0.05);
}

function kick(at, level) {
  const oscillator = context.createOscillator();
  const envelope = context.createGain();
  oscillator.type = "sine";
  oscillator.frequency.setValueAtTime(130, at);
  oscillator.frequency.exponentialRampToValueAtTime(45, at + 0.12);
  envelope.gain.setValueAtTime(level, at);
  envelope.gain.exponentialRampToValueAtTime(0.0001, at + 0.28);
  oscillator.connect(envelope);
  envelope.connect(master);
  register(oscillator, [envelope], at, at + 0.3);
}

function noiseHit(at, dur, level, type, freq) {
  const source = context.createBufferSource();
  const filter = context.createBiquadFilter();
  const envelope = context.createGain();
  source.buffer = noiseBuffer();
  filter.type = type;
  filter.frequency.value = freq;
  envelope.gain.setValueAtTime(level, at);
  envelope.gain.exponentialRampToValueAtTime(0.0001, at + dur);
  source.connect(filter);
  filter.connect(envelope);
  envelope.connect(master);
  register(source, [filter, envelope], at, at + dur + 0.05);
}

/* ---------------- song selection ---------------- */

function pickSong() {
  let next = Math.floor(Math.random() * SONGS.length);
  if (next === songIndex) next = (next + 1) % SONGS.length;
  songIndex = next;
  song = SONGS[next];
  plan = [];
  for (let bar = 0; bar < song.bars; bar += 1) {
    const tones = song.chords[bar % song.chords.length].slice(1).map((m) => m + 12);
    const passing = song.scale.map((semi) => song.root + semi);
    const notes = [];
    for (let pos = 0; pos < 16; pos += 2) {
      if (Math.random() > song.leadDensity / 8) continue;
      const pool = Math.random() < 0.7 ? tones : passing;
      notes.push({
        pos,
        midi: pool[Math.floor(Math.random() * pool.length)],
        len: Math.min(16 - pos, 2 + 2 * Math.floor(Math.random() * 3)),
      });
    }
    plan.push(notes);
  }
  stepIndex = 0;
}

function scheduleStep(index, at) {
  const bar = Math.floor(index / 16);
  const pos = index % 16;
  const chord = song.chords[bar % song.chords.length];
  const sixteenth = 60 / song.bpm / 4;
  if (pos === 0) {
    for (const midi of chord.slice(1)) {
      padNote(song.pad.type, midi, at, sixteenth * 15.5, song.pad.level, song.pad.cutoff);
    }
  }
  if (song.bass.positions.includes(pos)) {
    pluck("sine", chord[0], at, sixteenth * song.bass.len, song.bass.level, 900);
  }
  if (song.kick.includes(pos)) kick(at, song.kickLevel);
  if (song.snare.includes(pos)) noiseHit(at, 0.16, song.snareLevel, "bandpass", 1800);
  if (song.hat.includes(pos)) noiseHit(at, 0.05, song.hatLevel, "highpass", 7000);
  const note = plan[bar]?.find((n) => n.pos === pos);
  if (note) pluck(song.lead.type, note.midi, at, sixteenth * note.len, song.lead.level, song.lead.cutoff);
}

function tick() {
  timer = null;
  if (!playing || !shouldPlay() || context.state !== "running") {
    stopAndSuspend();
    render();
    return;
  }
  try {
    while (nextStepAt < context.currentTime + 0.4) {
      if (stepIndex >= song.bars * 16) {
        pickSong();
        render();
      }
      scheduleStep(stepIndex, nextStepAt);
      const sixteenth = 60 / song.bpm / 4;
      const swung = stepIndex % 2 === 0 ? sixteenth * (1 + song.swing) : sixteenth * (1 - song.swing);
      nextStepAt += swung;
      stepIndex += 1;
    }
  } catch {
    failAudio();
    return;
  }
  timer = window.setTimeout(tick, 150);
}

/* ---------------- recorded file playback ---------------- */

function ensureAudio() {
  if (audioEl) return audioEl;
  audioEl = new Audio();
  audioEl.preload = "auto";
  audioEl.addEventListener("playing", () => {
    playing = true;
    fileFailures = 0;
    render();
  });
  audioEl.addEventListener("pause", () => {
    playing = false;
    render();
  });
  audioEl.addEventListener("ended", () => {
    if (!fileMode || !shouldPlay()) return;
    nextTrack();
    playFile();
  });
  audioEl.addEventListener("error", () => {
    if (!fileMode) return;
    fileFailures += 1;
    if (fileFailures >= tracks.length) {
      // Every dropped file failed: go back to the synthesized songs.
      fileMode = false;
      stopSound();
      render();
      return;
    }
    nextTrack();
    if (shouldPlay()) playFile();
  });
  return audioEl;
}

function nextTrack() {
  if (!tracks.length) return;
  trackIndex = (trackIndex + 1) % tracks.length;
  if (audioEl) {
    audioEl.pause();
    audioEl.removeAttribute("src");
    delete audioEl.dataset.src;
  }
}

function playFile() {
  if (!tracks.length) return;
  const el = ensureAudio();
  if (trackIndex < 0) trackIndex = 0;
  const track = tracks[trackIndex];
  if (el.dataset.src !== track.url) {
    el.src = track.url;
    el.dataset.src = track.url;
  }
  el.volume = Math.max(0, Math.min(1, volume / 100));
  const attempt = ++filePlayAttempt;
  Promise.resolve(el.play()).then(() => {
    if (attempt !== filePlayAttempt) return;
    playing = true;
    unlocked = true;
    needsGesture = false;
    render();
  }).catch(() => {
    if (attempt !== filePlayAttempt) return;
    playing = false;
    needsGesture = true;
    render();
  });
}

function loadTracks() {
  fetch("/api/music", { cache: "no-store" })
    .then((response) => (response.ok ? response.json() : null))
    .then((data) => {
      const list = Array.isArray(data?.tracks)
        ? data.tracks.filter((track) => track && typeof track.url === "string")
        : [];
      if (!list.length) return;
      const wasPlaying = playing;
      tracks = list;
      fileMode = true;
      trackIndex = Math.floor(Math.random() * tracks.length);
      stopSound();
      render();
      // Swap an already-running synth song for the real playlist, no extra gesture.
      if (wasPlaying && shouldPlay() && !needsGesture) startSound();
    })
    .catch(() => {
      // No playlist endpoint or offline: keep the synthesized songs.
    });
}

function startSound() {
  if (fileMode) {
    if (!shouldPlay()) return;
    if (!playing) playFile();
    else adjustVolume();
    return;
  }
  if (!shouldPlay() || context?.state !== "running") return;
  if (!playing) {
    if (!song) pickSong();
    playing = true;
    nextStepAt = context.currentTime + 0.06;
    tick();
  }
  if (playing) adjustVolume();
}

function onContextStateChange() {
  if (context.state === "closed") {
    failAudio();
    return;
  }
  if (context.state !== "running") {
    stopSound();
    // An OS/browser interruption while listening requires a fresh interaction.
    if (shouldPlay()) needsGesture = true;
  } else if (!shouldPlay() && (!resumeInFlight || !visible() || !enabled)) {
    // Let a silent route unlock finish before suspending it again.
    stopAndSuspend();
  }
  render();
}

function requestResume() {
  // In particular, never resume a context while hidden, even to unlock it.
  if (!supported || !enabled || volume === 0 || !visible()) return;
  try {
    if (!context) {
      context = new AudioContextClass();
      master = context.createGain();
      limiter = context.createDynamicsCompressor();
      master.gain.value = 0;
      master.connect(limiter);
      limiter.connect(context.destination);
      context.addEventListener("statechange", onContextStateChange);
    }
  } catch {
    failAudio();
    return;
  }

  const attempt = ++resumeAttempt;
  resumeInFlight = true;
  const resumed = () => {
    if (attempt !== resumeAttempt) return;
    resumeInFlight = false;
    if (context.state === "running") {
      unlocked = true;
      needsGesture = false;
      // Recheck every blocker after async resume, never an old captured intent.
      if (shouldPlay()) startSound();
      else stopAndSuspend();
    } else {
      needsGesture = true;
      stopSound();
    }
    render();
  };
  const rejected = () => {
    if (attempt !== resumeAttempt) return;
    resumeInFlight = false;
    needsGesture = true;
    stopAndSuspend();
    render();
  };
  try {
    // Invoke directly in the trusted event stack, not after an await/timer.
    // Retry on another gesture even if an earlier resume promise never settled.
    Promise.resolve(context.resume()).then(resumed).catch(rejected);
  } catch {
    rejected();
  }
}

function reconcile(fromGesture = false) {
  if (!initialized) return;
  if (!shouldPlay()) {
    stopAndSuspend();
    // Unlock silently on a visible protected route, without creating voices.
    // This lets leaving that route resume later without a second interaction.
    if (!fileMode && fromGesture && (!unlocked || needsGesture)) requestResume();
    render();
    return;
  }
  if (fileMode) {
    if (playing) adjustVolume();
    else if (fromGesture || !needsGesture) playFile();
    render();
    return;
  }
  if (context?.state === "running" && unlocked && !needsGesture) {
    startSound();
  } else if (fromGesture || (unlocked && !needsGesture)) {
    requestResume();
  }
  render();
}

function onGesture(event) {
  if (!event.isTrusted) return;
  // Capture runs before the button's click handler: never start while the user
  // is trying to switch the default-enabled preference OFF for the first time.
  if (button && (event.composedPath?.().includes(button) || button.contains(event.target))) return;
  if (event.type === "keydown" && (event.repeat || event.isComposing ||
      ["Shift", "Control", "Alt", "Meta", "Escape"].includes(event.key))) return;
  if (event.type !== "keydown" && event.button !== 0) return;
  reconcile(true);
}

// Speech owners share one boolean; all other pause reasons remain independent.
export function setMusicDucked(active) {
  ducked = Boolean(active);
  reconcile();
}

/** Call once after #musicBtn and #musicVolume exist (repeat calls are harmless). */
export function initMusic() {
  if (initialized) return;
  initialized = true;
  loadPreference();
  AudioContextClass = window.AudioContext || window.webkitAudioContext;
  supported = typeof AudioContextClass === "function" || typeof Audio === "function";
  button = document.getElementById("musicBtn");
  slider = document.getElementById("musicVolume");
  label = document.getElementById("musicTrack");
  loadTracks();

  button?.addEventListener("click", (event) => {
    // The saved preference defaults to on, so the first tap should start the
    // music instead of silently switching it off (that looked like a bug).
    if (enabled && !unlocked && volume > 0) {
      reconcile(event.isTrusted);
      return;
    }
    enabled = !enabled;
    savePreference();
    reconcile(event.isTrusted);
  });
  slider?.addEventListener("input", (event) => {
    const value = Number(slider.value);
    if (!Number.isFinite(value)) return;
    volume = Math.max(0, Math.min(100, value));
    savePreference();
    reconcile(event.isTrusted);
  });
  document.addEventListener("eduprep:speech", (event) => {
    if (typeof event.detail?.active === "boolean") setMusicDucked(event.detail.active);
  });
  const shell = document.getElementById("shell");
  if (shell) new MutationObserver(() => reconcile()).observe(shell, { attributes: true, attributeFilter: ["class", "hidden"] });
  document.addEventListener("visibilitychange", () => reconcile());
  window.addEventListener("hashchange", () => reconcile());
  window.addEventListener("pagehide", () => {
    pageActive = false;
    reconcile();
  });
  window.addEventListener("pageshow", () => {
    pageActive = true;
    reconcile();
  });
  // No AudioContext, sources, or scheduler are created until a trusted gesture.
  render();
}
