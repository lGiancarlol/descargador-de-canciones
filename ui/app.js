const $ = (id) => document.getElementById(id);

const els = {
  appShell: $("appShell"),
  btnAppUpdate: $("btnAppUpdate"),
  btnAppUpdateLabel: $("btnAppUpdateLabel"),
  btnSoundToggle: $("btnSoundToggle"),
  soundIconOn: $("soundIconOn"),
  soundIconOff: $("soundIconOff"),
  btnColorPicker: $("btnColorPicker"),
  colorPopover: $("colorPopover"),
  btnThemeDark: $("btnThemeDark"),
  btnThemeLight: $("btnThemeLight"),
  colorPresets: $("colorPresets"),
  btnResetColor: $("btnResetColor"),
  customColorInput: $("customColorInput"),
  customColorHex: $("customColorHex"),
  coverAccentToggle: $("coverAccentToggle"),
  transportLabel: $("transportLabel"),
  transportPct: $("transportPct"),
  globalRailFill: $("globalRailFill"),
  envAlert: $("envAlert"),
  envAlertText: $("envAlertText"),
  lineCountPill: $("lineCountPill"),
  songsInput: $("songsInput"),
  dropZone: $("dropZone"),
  btnPaste: $("btnPaste"),
  btnClearInput: $("btnClearInput"),
  folderPath: $("folderPath"),
  btnChooseFolder: $("btnChooseFolder"),
  btnOpenFolder: $("btnOpenFolder"),
  optionsBox: $("optionsBox"),
  soloAudioToggle: $("soloAudioToggle"),
  formatSelect: $("formatSelect"),
  optCover: $("optCover"),
  optAlbumFolder: $("optAlbumFolder"),
  optExpandPlaylists: $("optExpandPlaylists"),
  btnDownload: $("btnDownload"),
  btnDownloadLabel: $("btnDownloadLabel"),
  btnStop: $("btnStop"),
  viewTabs: $("viewTabs"),
  viewTabsPill: $("viewTabsPill"),
  tabQueue: $("tabQueue"),
  tabHistory: $("tabHistory"),
  tabQueueCount: $("tabQueueCount"),
  tabHistoryCount: $("tabHistoryCount"),
  queueSummary: $("queueSummary"),
  btnRetryFailed: $("btnRetryFailed"),
  btnClearQueue: $("btnClearQueue"),
  btnPruneHistory: $("btnPruneHistory"),
  btnClearHistory: $("btnClearHistory"),
  queueView: $("queueView"),
  historyView: $("historyView"),
  playlistBanner: $("playlistBanner"),
  playlistBannerText: $("playlistBannerText"),
  batchStrip: $("batchStrip"),
  batchStats: $("batchStats"),
  batchPct: $("batchPct"),
  batchProgressRole: $("batchProgressRole"),
  batchBarFill: $("batchBarFill"),
  liveFeed: $("liveFeed"),
  liveNowWrap: $("liveNowWrap"),
  liveNowText: $("liveNowText"),
  liveLastWrap: $("liveLastWrap"),
  liveLastText: $("liveLastText"),
  queueViewport: $("queueViewport"),
  historyViewport: $("historyViewport"),
  emptyQueue: $("emptyQueue"),
  emptySamples: $("emptySamples"),
  btnJumpHistory: $("btnJumpHistory"),
  trackList: $("trackList"),
  historyToolbar: $("historyToolbar"),
  historySearch: $("historySearch"),
  historyFilterBar: $("historyFilterBar"),
  hCountAll: $("hCountAll"),
  hCountListo: $("hCountListo"),
  hCountRevisar: $("hCountRevisar"),
  emptyHistory: $("emptyHistory"),
  historyList: $("historyList"),
  historyFilterEmpty: $("historyFilterEmpty"),
  miniPlayer: $("miniPlayer"),
  audioEngine: $("audioEngine"),
  btnPrevTrack: $("btnPrevTrack"),
  btnPlayPause: $("btnPlayPause"),
  playerIconPlay: $("playerIconPlay"),
  playerIconPause: $("playerIconPause"),
  btnNextTrack: $("btnNextTrack"),
  playerCoverWrap: $("playerCoverWrap"),
  playerCover: $("playerCover"),
  playerTitle: $("playerTitle"),
  playerSub: $("playerSub"),
  playerCurrentTime: $("playerCurrentTime"),
  playerSeek: $("playerSeek"),
  playerDuration: $("playerDuration"),
  btnMute: $("btnMute"),
  volIconOn: $("volIconOn"),
  volIconMute: $("volIconMute"),
  playerVolume: $("playerVolume"),
  btnPlayerReveal: $("btnPlayerReveal"),
  btnPlayerClose: $("btnPlayerClose"),
  toastStack: $("toastStack"),
};

const state = {
  carpeta: "",
  solo_audio: true,
  expandir_playlists: true,
  subcarpeta_album: true,
  incrustar_portada: true,
  formato: "mp3_v0",
  color_acento: "#22c55e",
  tema: "dark",
  color_caratula: false,
  sonido_fin: true,
  trabajando: false,
  preparando: false,
  mensaje_preparando: "",
  deteniendo: false,
  actualizando_app: false,
  actualizacion_app: { disponible: false, version: "", sha: "", nota: "" },
  ultima_completada: null,
  problema_entorno: "",
  canciones: [],
  historial: [],
  resumen: {
    total: 0,
    terminadas: 0,
    activas: 0,
    listo: 0,
    revisar: 0,
    duplicada: 0,
    error: 0,
    cancelado: 0,
    progreso: 0,
  },
  activeView: "queue",
  historyFilter: "all",
  historyQuery: "",
};

const rowNodes = new Map();
const historyNodes = new Map();
const progressAnim = new Map();
const exitingIds = new Set();

let globalDisplayPct = 0;
let lastPaintedGlobalPct = -1;
let lastGlobalRounded = -1;
let lastBatchStatsKey = "";
let lastLiveNowKey = "";
let rafId = 0;
let lastFrameTime = 0;
let lastUserScrollAt = 0;
let lastCompletedId = "";
let playingHistId = "";
let seekingPlayer = false;
let coverAccentOverride = null;
let lastVolume = 0.85;
let sse = null;

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

const PHASE_CREEP = {
  buscando_audio: { cap: 13.5, rate: 2.2 },
  buscando: { cap: 17.0, rate: 2.4 },
  preparando: { cap: 21.5, rate: 3.0 },
  descargando: { cap: 26.0, rate: 1.8 },
  convirtiendo: { cap: 98.4, rate: 1.9 },
};

function parseLines(text) {
  const seen = new Set();
  const out = [];
  for (const raw of text.split(/\r?\n/)) {
    const clean = raw.trim();
    if (clean && !seen.has(clean)) {
      seen.add(clean);
      out.push(clean);
    }
  }
  return out;
}

function normalizeSearch(str) {
  return (str || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function updateLineCount() {
  const count = parseLines(els.songsInput.value).length;
  els.lineCountPill.textContent = count === 1 ? "1 tema" : `${count} temas`;
  els.lineCountPill.classList.toggle("has-items", count > 0);
}

function showToast(message, variant = "info", action = null) {
  const toast = document.createElement("div");
  toast.className = `toast is-${variant}`;
  const span = document.createElement("span");
  span.textContent = message;
  toast.appendChild(span);

  if (action) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "toast-action";
    btn.textContent = action.label;
    btn.onclick = () => {
      action.onClick();
      toast.remove();
    };
    toast.appendChild(btn);
  }

  els.toastStack.appendChild(toast);

  while (els.toastStack.children.length > 3) {
    els.toastStack.firstElementChild.remove();
  }

  window.setTimeout(() => {
    if (!toast.isConnected) return;
    toast.classList.add("is-leaving");
    window.setTimeout(() => toast.remove(), 220);
  }, action ? 4800 : 3200);
}

async function apiPost(path, body = {}) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ ok: false, error: "Respuesta no válida" }));
  return { status: res.status, ...data };
}

const DEFAULT_ACCENT = "#22c55e";

function hexToRgb(hex) {
  const clean = (hex || DEFAULT_ACCENT).replace("#", "");
  if (!/^[0-9a-f]{6}$/i.test(clean)) return { r: 34, g: 197, b: 94 };
  return {
    r: parseInt(clean.slice(0, 2), 16),
    g: parseInt(clean.slice(2, 4), 16),
    b: parseInt(clean.slice(4, 6), 16),
  };
}

function mixRgb(base, tint, amount) {
  const r = Math.round(base.r + (tint.r - base.r) * amount);
  const g = Math.round(base.g + (tint.g - base.g) * amount);
  const b = Math.round(base.b + (tint.b - base.b) * amount);
  return `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

function mixWithWhite(rgb, amount) {
  return mixRgb(rgb, { r: 255, g: 255, b: 255 }, amount);
}

function relativeLuminance({ r, g, b }) {
  const toLinear = (c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
}

function rgbToHex({ r, g, b }) {
  const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
  return `#${[clamp(r), clamp(g), clamp(b)].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

function extractDominantColor(img) {
  try {
    const canvas = document.createElement("canvas");
    canvas.width = 16;
    canvas.height = 16;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) return null;
    ctx.drawImage(img, 0, 0, 16, 16);
    const { data } = ctx.getImageData(0, 0, 16, 16);
    let rSum = 0;
    let gSum = 0;
    let bSum = 0;
    let weightSum = 0;

    for (let i = 0; i < data.length; i += 4) {
      const a = data[i + 3];
      if (a < 180) continue;
      const r = data[i];
      const g = data[i + 1];
      const b = data[i + 2];
      const max = Math.max(r, g, b);
      const min = Math.min(r, g, b);
      const sat = max === 0 ? 0 : (max - min) / max;
      const bright = max / 255;
      if (bright < 0.16 || (bright > 0.94 && sat < 0.14)) continue;
      const weight = 0.15 + sat * sat * 2.5;
      rSum += r * weight;
      gSum += g * weight;
      bSum += b * weight;
      weightSum += weight;
    }
    if (weightSum <= 0) return null;
    let r = rSum / weightSum;
    let g = gSum / weightSum;
    let b = bSum / weightSum;

    // Keep extracted accent legible and vibrant without going neon-washed or muddy.
    const lum = relativeLuminance({ r, g, b });
    if (lum < 0.12) {
      const mixed = hexToRgb(mixRgb({ r, g, b }, { r: 255, g: 255, b: 255 }, 0.32));
      ({ r, g, b } = mixed);
    } else if (lum > 0.68) {
      const mixed = hexToRgb(mixRgb({ r, g, b }, { r: 15, g: 23, b: 42 }, 0.28));
      ({ r, g, b } = mixed);
    }
    return rgbToHex({ r, g, b });
  } catch {
    return null;
  }
}

function setRangeFill(input) {
  if (!input) return;
  const min = Number(input.min || 0);
  const max = Number(input.max || 100);
  const val = Number(input.value || 0);
  const pct = max > min ? Math.max(0, Math.min(100, ((val - min) / (max - min)) * 100)) : 0;
  input.style.setProperty("--pct", `${pct.toFixed(2)}%`);
}

function updateVolumeUi() {
  const muted = els.audioEngine.muted || els.audioEngine.volume <= 0.001;
  els.volIconOn.toggleAttribute("hidden", muted);
  els.volIconMute.toggleAttribute("hidden", !muted);
  els.btnMute.classList.toggle("is-muted", muted);
  const label = muted ? "Activar sonido" : "Silenciar";
  els.btnMute.title = label;
  els.btnMute.setAttribute("aria-label", label);
  setRangeFill(els.playerVolume);
}

function syncTabsPill() {
  const activeBtn = state.activeView === "history" ? els.tabHistory : els.tabQueue;
  if (!activeBtn || !els.viewTabsPill) return;
  const left = activeBtn.offsetLeft;
  const width = activeBtn.offsetWidth;
  if (width <= 0) return;
  els.viewTabsPill.style.width = `${width}px`;
  els.viewTabsPill.style.transform = `translateX(${left}px)`;
  els.viewTabsPill.classList.add("is-ready");
}

function updateViewportFade(vp) {
  if (!vp) return;
  const overflow = vp.scrollHeight - vp.clientHeight > 6;
  if (!overflow) {
    vp.dataset.fade = "none";
    return;
  }
  const hasTop = vp.scrollTop > 4;
  const hasBottom = vp.scrollTop + vp.clientHeight < vp.scrollHeight - 4;
  vp.dataset.fade = hasTop && hasBottom ? "both" : hasTop ? "top" : hasBottom ? "bottom" : "none";
}

function applyAccentColor(hex, { persistPreview = false } = {}) {
  if (!persistPreview) {
    const cleanSaved = /^#[0-9a-f]{6}$/i.test((hex || "").trim()) ? hex.trim().toLowerCase() : DEFAULT_ACCENT;
    state.color_acento = cleanSaved;
  }
  const chosenHex = (state.color_caratula && coverAccentOverride && !persistPreview)
    ? coverAccentOverride
    : (/^#[0-9a-f]{6}$/i.test((hex || "").trim()) ? hex.trim().toLowerCase() : state.color_acento);

  const isLight = state.tema === "light";
  document.documentElement.dataset.theme = isLight ? "light" : "dark";
  els.btnThemeDark.classList.toggle("is-active", !isLight);
  els.btnThemeDark.setAttribute("aria-pressed", !isLight ? "true" : "false");
  els.btnThemeLight.classList.toggle("is-active", isLight);
  els.btnThemeLight.setAttribute("aria-pressed", isLight ? "true" : "false");
  els.coverAccentToggle.checked = Boolean(state.color_caratula);

  const rgb = hexToRgb(chosenHex);
  const lum = relativeLuminance(rgb);
  const onAccent = lum > 0.34 ? "#04130a" : "#ffffff";

  const root = document.documentElement.style;
  if (isLight) {
    const bright = mixRgb(rgb, { r: 10, g: 18, b: 30 }, 0.24);
    const softText = mixRgb(rgb, { r: 10, g: 18, b: 30 }, 0.38);
    const bgBase = mixRgb({ r: 243, g: 246, b: 251 }, rgb, 0.045);
    const bgPanel = mixRgb({ r: 255, g: 255, b: 255 }, rgb, 0.018);
    const bgSurface = mixRgb({ r: 247, g: 250, b: 253 }, rgb, 0.055);
    const bgSurfaceHover = mixRgb({ r: 237, g: 243, b: 250 }, rgb, 0.11);
    const bgInset = mixRgb({ r: 236, g: 241, b: 248 }, rgb, 0.055);
    const borderSubtle = mixRgb({ r: 218, g: 226, b: 238 }, rgb, 0.16);
    const borderStrong = mixRgb({ r: 188, g: 200, b: 218 }, rgb, 0.28);

    root.setProperty("--bg-base", bgBase);
    root.setProperty("--bg-panel", bgPanel);
    root.setProperty("--bg-surface", bgSurface);
    root.setProperty("--bg-surface-hover", bgSurfaceHover);
    root.setProperty("--bg-inset", bgInset);
    root.setProperty("--border-subtle", borderSubtle);
    root.setProperty("--border-strong", borderStrong);

    root.setProperty("--accent", chosenHex);
    root.setProperty("--accent-bright", bright);
    root.setProperty("--accent-dim", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.13)`);
    root.setProperty("--accent-border", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.42)`);
    root.setProperty("--accent-panel-border", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.26)`);
    root.setProperty("--accent-sweep", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.11)`);
    root.setProperty("--accent-selection", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.26)`);
    root.setProperty("--accent-ambient", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.14)`);
    root.setProperty("--accent-ambient-2", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.08)`);
    root.setProperty("--accent-soft-text", softText);
    root.setProperty("--on-accent", onAccent);
  } else {
    const bright = mixWithWhite(rgb, 0.22);
    const softText = mixWithWhite(rgb, 0.78);
    const bgBase = mixRgb({ r: 8, g: 10, b: 14 }, rgb, 0.035);
    const bgPanel = mixRgb({ r: 14, g: 17, b: 24 }, rgb, 0.06);
    const bgSurface = mixRgb({ r: 20, g: 24, b: 34 }, rgb, 0.085);
    const bgSurfaceHover = mixRgb({ r: 26, g: 32, b: 44 }, rgb, 0.12);
    const bgInset = mixRgb({ r: 9, g: 12, b: 18 }, rgb, 0.045);
    const borderSubtle = mixRgb({ r: 28, g: 34, b: 48 }, rgb, 0.2);
    const borderStrong = mixRgb({ r: 42, g: 52, b: 72 }, rgb, 0.34);

    root.setProperty("--bg-base", bgBase);
    root.setProperty("--bg-panel", bgPanel);
    root.setProperty("--bg-surface", bgSurface);
    root.setProperty("--bg-surface-hover", bgSurfaceHover);
    root.setProperty("--bg-inset", bgInset);
    root.setProperty("--border-subtle", borderSubtle);
    root.setProperty("--border-strong", borderStrong);

    root.setProperty("--accent", chosenHex);
    root.setProperty("--accent-bright", bright);
    root.setProperty("--accent-dim", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.16)`);
    root.setProperty("--accent-border", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.44)`);
    root.setProperty("--accent-panel-border", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.30)`);
    root.setProperty("--accent-sweep", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.13)`);
    root.setProperty("--accent-selection", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.30)`);
    root.setProperty("--accent-ambient", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.16)`);
    root.setProperty("--accent-ambient-2", `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.09)`);
    root.setProperty("--accent-soft-text", softText);
    root.setProperty("--on-accent", onAccent);
  }

  els.customColorInput.value = state.color_acento;
  els.customColorHex.textContent = state.color_acento.toUpperCase();
  els.colorPresets.querySelectorAll(".preset-dot").forEach((btn) => {
    btn.classList.toggle("is-selected", btn.dataset.color.toLowerCase() === state.color_acento);
  });
}

function formatTime(secs) {
  if (!Number.isFinite(secs) || secs < 0) return "0:00";
  const total = Math.floor(secs);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function shortFolderPath(fullPath) {
  const clean = (fullPath || "").trim();
  if (clean.length <= 34) return clean;
  const parts = clean.split(/[\\/]+/).filter(Boolean);
  if (parts.length <= 2) return clean;
  return `…\\${parts.slice(-2).join("\\")}`;
}

function playFinishChime() {
  if (!state.sonido_fin) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    const notes = [523.25, 783.99];
    notes.forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, now + i * 0.11);
      gain.gain.setValueAtTime(0.0001, now + i * 0.11);
      gain.gain.exponentialRampToValueAtTime(0.07, now + i * 0.11 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.11 + 0.24);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + i * 0.11);
      osc.stop(now + i * 0.11 + 0.26);
    });
    window.setTimeout(() => ctx.close().catch(() => {}), 700);
  } catch {
    // Ignore audio context restrictions
  }
}

function notifyBatchComplete(okCount) {
  if (!state.sonido_fin || okCount <= 0) return;
  playFinishChime();
  if (document.hidden && "Notification" in window && Notification.permission === "granted") {
    const body = okCount === 1 ? "1 canción descargada y guardada en Historial." : `${okCount} canciones descargadas y guardadas en Historial.`;
    try {
      new Notification("Descargador de canciones", { body });
    } catch {
      // Ignore notification failure
    }
  }
}

const PLAY_ICON_SVG = `<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="6 4 20 12 6 20 6 4"/></svg>`;
const PAUSE_ICON_SVG = `<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>`;

function updatePlayerHighlights() {
  const isPlaying = Boolean(playingHistId) && !els.audioEngine.paused && !els.audioEngine.ended;
  els.playerIconPlay.toggleAttribute("hidden", isPlaying);
  els.playerIconPause.toggleAttribute("hidden", !isPlaying);
  els.btnPlayPause.title = isPlaying ? "Pausar" : "Reproducir";
  els.btnPlayPause.setAttribute("aria-label", isPlaying ? "Pausar" : "Reproducir");
  for (const [id, li] of historyNodes.entries()) {
    const active = id === playingHistId;
    const rowPlaying = active && isPlaying;
    li.classList.toggle("is-playing", active);
    li.classList.toggle("is-paused", active && !isPlaying);
    if (li._playBtn) {
      const nextIcon = rowPlaying ? PAUSE_ICON_SVG : PLAY_ICON_SVG;
      if (li._playBtn.dataset.icon !== (rowPlaying ? "pause" : "play")) {
        li._playBtn.dataset.icon = rowPlaying ? "pause" : "play";
        li._playBtn.innerHTML = nextIcon;
        const label = rowPlaying ? "Pausar" : "Escuchar en el reproductor integrado";
        li._playBtn.title = label;
        li._playBtn.setAttribute("aria-label", label);
      }
    }
  }
}

function playHistoryItem(item) {
  if (!item || !item.id || item.existe === false) {
    showToast("El archivo ya no está en disco", "error");
    return;
  }
  if (playingHistId === item.id && els.audioEngine.src) {
    if (els.audioEngine.paused) {
      els.audioEngine.play().catch(() => {});
    } else {
      els.audioEngine.pause();
    }
    updatePlayerHighlights();
    return;
  }
  playingHistId = item.id;
  els.miniPlayer.hidden = false;
  els.appShell.classList.add("has-player");
  els.playerTitle.textContent = item.titulo || item.pedido;
  els.playerTitle.title = els.playerTitle.textContent;
  els.playerSub.textContent = item.album || modeLabel(item.modo).text;
  els.playerCoverWrap.hidden = true;
  coverAccentOverride = null;
  if (state.color_caratula) applyAccentColor(state.color_acento);
  els.playerCover.onload = () => {
    els.playerCoverWrap.hidden = false;
    if (state.color_caratula) {
      const extracted = extractDominantColor(els.playerCover);
      if (extracted) {
        coverAccentOverride = extracted;
        applyAccentColor(state.color_acento);
      }
    }
  };
  els.playerCover.onerror = () => {
    els.playerCoverWrap.hidden = true;
    if (coverAccentOverride) {
      coverAccentOverride = null;
      applyAccentColor(state.color_acento);
    }
  };
  els.playerCover.src = `/api/cover?id=${encodeURIComponent(item.id)}`;
  els.playerCurrentTime.textContent = "0:00";
  els.playerDuration.textContent = "0:00";
  els.playerSeek.value = "0";
  setRangeFill(els.playerSeek);
  if (!els.audioEngine.muted) {
    const vol = Number(els.playerVolume.value);
    els.audioEngine.volume = Number.isFinite(vol) ? vol : 0.85;
  }
  updateVolumeUi();
  els.audioEngine.src = `/api/audio?id=${encodeURIComponent(item.id)}`;
  els.audioEngine.play().catch(() => {
    showToast("No se pudo reproducir el audio", "error");
  });
  updatePlayerHighlights();
}

function stepHistoryPlayer(delta) {
  const playable = state.historial.filter((h) => h.archivo && h.existe !== false);
  if (!playable.length) return;
  const idx = playable.findIndex((h) => h.id === playingHistId);
  const nextIdx = idx < 0 ? 0 : (idx + delta + playable.length) % playable.length;
  playHistoryItem(playable[nextIdx]);
}

function closeMiniPlayer() {
  els.audioEngine.pause();
  els.audioEngine.removeAttribute("src");
  els.audioEngine.load();
  els.playerCover.onload = null;
  els.playerCover.onerror = null;
  els.playerCover.removeAttribute("src");
  els.playerCoverWrap.hidden = true;
  playingHistId = "";
  els.miniPlayer.hidden = true;
  els.appShell.classList.remove("has-player");
  if (coverAccentOverride) {
    coverAccentOverride = null;
    applyAccentColor(state.color_acento);
  }
  updatePlayerHighlights();
}

function toggleColorPopover(open) {
  const show = typeof open === "boolean" ? open : els.colorPopover.hidden;
  els.colorPopover.hidden = !show;
  els.btnColorPicker.setAttribute("aria-expanded", show ? "true" : "false");
}

function persistSettings(patch) {
  Object.assign(state, patch);
  if (patch.color_acento) applyAccentColor(patch.color_acento);
  renderOptions();
  apiPost("/api/settings", patch).catch(() => {});
}

function isTrackActive(track) {
  return !track.resultado && track.fase && track.fase !== "en_espera";
}

function modeLabel(modo) {
  if (modo === "audio") return { text: "Solo audio", cls: "is-audio" };
  if (modo === "spotify") return { text: "Spotify", cls: "is-spotify" };
  if (modo === "playlist") return { text: "Playlist", cls: "is-playlist" };
  if (modo === "respaldo") return { text: "Respaldo YT", cls: "is-respaldo" };
  if (modo === "url") return { text: "Enlace", cls: "" };
  return { text: "YouTube", cls: "" };
}

function leadingMarkup(track, index) {
  if (track.resultado === "listo") {
    return `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>`;
  }
  if (track.resultado === "duplicada") {
    return `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="5 4 15 12 5 20 5 4"/><line x1="19" y1="5" x2="19" y2="19"/></svg>`;
  }
  if (track.resultado === "revisar") {
    return `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;
  }
  if (track.resultado === "error") {
    return `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`;
  }
  if (isTrackActive(track)) {
    return `<span class="row-eq" aria-hidden="true"><span></span><span></span><span></span></span>`;
  }
  return String(index + 1).padStart(2, "0");
}

function switchView(view) {
  state.activeView = view;
  const isQueue = view === "queue";
  els.tabQueue.classList.toggle("is-active", isQueue);
  els.tabQueue.setAttribute("aria-selected", isQueue ? "true" : "false");
  els.tabHistory.classList.toggle("is-active", !isQueue);
  els.tabHistory.setAttribute("aria-selected", !isQueue ? "true" : "false");
  els.queueView.hidden = !isQueue;
  els.historyView.hidden = isQueue;
  renderHeaderActions();
  window.requestAnimationFrame(() => {
    syncTabsPill();
    updateViewportFade(isQueue ? els.queueViewport : els.historyViewport);
  });
}

function syncTrackAnimTarget(track, immediate = false) {
  const target = Math.max(0, Math.min(100, Number(track.progreso) || 0));
  const active = isTrackActive(track);
  let entry = progressAnim.get(track.id);
  if (!entry) {
    const initial = immediate ? target : Math.min(target, 4);
    entry = { display: initial, painted: -1, target, phase: track.fase, active };
    progressAnim.set(track.id, entry);
  } else {
    entry.target = active ? Math.max(entry.target, target) : target;
    if (immediate || reducedMotion.matches) {
      entry.display = target;
    }
    entry.phase = track.fase;
    entry.active = active;
  }
  ensureAnimLoop();
}

function applyBarTransform(refs, entry) {
  if (Math.abs(entry.display - entry.painted) < 0.05) return;
  entry.painted = entry.display;
  const ratio = Math.max(0, Math.min(1, entry.display / 100));
  const tf = `scaleX(${ratio.toFixed(4)})`;
  refs.sweep.style.transform = tf;
  refs.barFill.style.transform = tf;
}

function applyGlobalTransform(pct, force = false) {
  const clamped = Math.max(0, Math.min(100, pct));
  if (!force && Math.abs(clamped - lastPaintedGlobalPct) < 0.05) return;
  lastPaintedGlobalPct = clamped;
  const tf = `scaleX(${(clamped / 100).toFixed(4)})`;
  els.globalRailFill.style.transform = tf;
  els.batchBarFill.style.transform = tf;

  const rounded = Math.round(clamped);
  if (force || rounded !== lastGlobalRounded) {
    lastGlobalRounded = rounded;
    els.transportPct.textContent = `${rounded}%`;
    els.batchPct.textContent = `${rounded}%`;
    els.batchProgressRole.setAttribute("aria-valuenow", String(rounded));
  }
}

function stepAnimation(now) {
  rafId = 0;
  const dt = lastFrameTime ? Math.min(0.05, (now - lastFrameTime) / 1000) : 0.016;
  lastFrameTime = now;

  const smooth = reducedMotion.matches ? 1 : 1 - Math.exp(-dt * 12.5);
  let keepGoing = false;
  let sumDisplay = 0;

  for (const track of state.canciones) {
    const entry = progressAnim.get(track.id);
    if (!entry) continue;

    if (entry.active && !reducedMotion.matches) {
      const creep = PHASE_CREEP[entry.phase];
      if (creep && entry.target < creep.cap) {
        const gap = creep.cap - entry.target;
        entry.target = Math.min(creep.cap, entry.target + Math.max(0.35, gap * 0.45) * creep.rate * dt);
      }
      keepGoing = true;
    }

    const diff = entry.target - entry.display;
    if (Math.abs(diff) > 0.06) {
      entry.display += diff * smooth;
      keepGoing = true;
    } else {
      entry.display = entry.target;
    }

    if (Math.abs(entry.display - entry.painted) >= 0.05) {
      const refs = rowNodes.get(track.id);
      if (refs) applyBarTransform(refs, entry);
    }
    sumDisplay += entry.display;
  }

  const batchTotal = Math.max(state.resumen.total || 0, state.canciones.length);
  const doneMoved = Math.max(0, batchTotal - state.canciones.length);
  const globalTarget = batchTotal > 0 ? ((doneMoved * 100) + sumDisplay) / batchTotal : 0;
  const gDiff = globalTarget - globalDisplayPct;
  if (Math.abs(gDiff) > 0.06 && !reducedMotion.matches) {
    globalDisplayPct += gDiff * smooth;
    keepGoing = true;
  } else {
    globalDisplayPct = globalTarget;
  }
  applyGlobalTransform(globalDisplayPct);

  if (keepGoing || state.trabajando) {
    rafId = window.requestAnimationFrame(stepAnimation);
  } else {
    lastFrameTime = 0;
  }
}

function ensureAnimLoop() {
  if (!rafId) {
    lastFrameTime = 0;
    rafId = window.requestAnimationFrame(stepAnimation);
  }
}

function maybeFollowRow(li) {
  if (state.activeView !== "queue") return;
  if (Date.now() - lastUserScrollAt < 3500) return;
  if (!li || !li.isConnected) return;
  const vp = els.queueViewport;
  if (!vp || vp.scrollHeight <= vp.clientHeight + 8) return;
  const rowRect = li.getBoundingClientRect();
  const vpRect = vp.getBoundingClientRect();
  if (rowRect.top < vpRect.top + 8 || rowRect.bottom > vpRect.bottom - 8) {
    li.scrollIntoView({ behavior: reducedMotion.matches ? "auto" : "smooth", block: "nearest" });
  }
}

function createTrackNode(track, index, immediate = false) {
  const li = document.createElement("li");
  li.className = "track-row";
  li.dataset.id = track.id;

  const sweep = document.createElement("div");
  sweep.className = "track-sweep";

  const bar = document.createElement("div");
  bar.className = "track-bar";
  const barFill = document.createElement("div");
  barFill.className = "track-bar-fill";
  bar.appendChild(barFill);

  const leading = document.createElement("div");
  leading.className = "track-leading";

  const main = document.createElement("div");
  main.className = "track-main";
  const titleEl = document.createElement("div");
  titleEl.className = "track-title";
  const subEl = document.createElement("div");
  subEl.className = "track-sub";
  const modeEl = document.createElement("span");
  modeEl.className = "mode-tag";
  const queryEl = document.createElement("span");
  queryEl.className = "track-query";
  subEl.append(modeEl, queryEl);
  main.append(titleEl, subEl);

  const right = document.createElement("div");
  right.className = "track-right";
  const statusWrap = document.createElement("div");
  statusWrap.className = "track-status-wrap";
  const pill = document.createElement("span");
  pill.className = "status-pill";
  const speed = document.createElement("span");
  speed.className = "track-speed";
  statusWrap.append(pill, speed);

  const actionBtn = document.createElement("button");
  actionBtn.type = "button";
  actionBtn.className = "row-action-btn";
  actionBtn.hidden = true;

  right.append(statusWrap, actionBtn);
  li.append(sweep, bar, leading, main, right);

  const refs = {
    li,
    sweep,
    barFill,
    leading,
    titleEl,
    modeEl,
    queryEl,
    pill,
    speed,
    actionBtn,
    lastLeadingKey: "",
    lastActionKey: "",
    wasActive: false,
  };
  patchTrackNode(refs, track, index, immediate);
  return refs;
}

function patchTrackNode(refs, track, index, immediate = false) {
  const active = isTrackActive(track);
  const justActivated = active && !refs.wasActive;
  refs.wasActive = active;

  refs.li.dataset.phase = track.fase || "en_espera";
  refs.li.dataset.active = active ? "true" : "false";
  if (track.resultado) {
    refs.li.dataset.result = track.resultado;
  } else {
    delete refs.li.dataset.result;
  }

  syncTrackAnimTarget(track, immediate);
  const animEntry = progressAnim.get(track.id);
  if (animEntry && immediate) applyBarTransform(refs, animEntry);

  const leadingKey = track.resultado || (active ? "active" : `idx-${index}`);
  if (refs.lastLeadingKey !== leadingKey) {
    refs.leading.innerHTML = leadingMarkup(track, index);
    refs.lastLeadingKey = leadingKey;
  }

  const displayTitle = track.titulo || track.pedido;
  refs.titleEl.textContent = displayTitle;
  refs.titleEl.title = displayTitle;

  const mode = modeLabel(track.modo);
  refs.modeEl.textContent = mode.text;
  refs.modeEl.className = `mode-tag ${mode.cls}`.trim();

  if (track.album) {
    refs.queryEl.textContent = track.album;
    refs.queryEl.title = track.album;
  } else if (track.titulo && track.titulo !== track.pedido && !track.pedido.startsWith("http")) {
    refs.queryEl.textContent = track.pedido;
    refs.queryEl.title = track.pedido;
  } else {
    let sub = "En cola";
    if (track.resultado === "error") sub = "Falló";
    else if (track.resultado === "cancelado") sub = "Cancelada";
    else if (active) sub = "En curso";
    refs.queryEl.textContent = sub;
    refs.queryEl.title = "";
  }

  refs.pill.textContent = track.estado || "En espera";
  refs.speed.textContent = track.velocidad || "";
  refs.speed.hidden = !track.velocidad;

  const canRetry = !state.trabajando && (track.resultado === "error" || track.resultado === "cancelado");
  const canRemove = !track.resultado && track.fase === "en_espera";
  const actionKey = canRetry ? `retry:${track.id}` : canRemove ? `remove:${track.id}` : "none";

  if (refs.lastActionKey !== actionKey) {
    refs.lastActionKey = actionKey;
    refs.actionBtn.classList.toggle("is-remove", canRemove);
    if (canRetry) {
      refs.actionBtn.hidden = false;
      refs.actionBtn.title = "Reintentar esta canción";
      refs.actionBtn.setAttribute("aria-label", "Reintentar esta canción");
      refs.actionBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`;
      refs.actionBtn.onclick = async () => {
        const res = await apiPost("/api/retry-one", { id: track.id });
        if (!res.ok) showToast(res.error || "No se pudo reintentar", "error");
      };
    } else if (canRemove) {
      refs.actionBtn.hidden = false;
      refs.actionBtn.title = "Quitar de la cola";
      refs.actionBtn.setAttribute("aria-label", "Quitar de la cola");
      refs.actionBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`;
      refs.actionBtn.onclick = async () => {
        const res = await apiPost("/api/remove-queued", { id: track.id });
        if (!res.ok) showToast(res.error || "No se pudo quitar", "error");
      };
    } else {
      refs.actionBtn.hidden = true;
      refs.actionBtn.onclick = null;
    }
  }

  if (justActivated && !immediate) {
    maybeFollowRow(refs.li);
  }
}

function createHistoryNode(item) {
  const exists = item.existe !== false;
  const li = document.createElement("li");
  li.className = exists ? "track-row" : "track-row is-missing";
  li.dataset.id = item.id;
  li.dataset.result = item.resultado || "listo";

  const leading = document.createElement("div");
  leading.className = "track-leading";
  leading.innerHTML = leadingMarkup(item, 0);
  if (item.archivo && exists) {
    const img = document.createElement("img");
    img.className = "track-cover";
    img.alt = "";
    img.loading = "lazy";
    img.onload = () => img.classList.add("is-loaded");
    img.onerror = () => img.remove();
    img.src = `/api/cover?id=${encodeURIComponent(item.id)}`;
    leading.appendChild(img);

    const eqOverlay = document.createElement("span");
    eqOverlay.className = "cover-eq-overlay";
    eqOverlay.setAttribute("aria-hidden", "true");
    eqOverlay.innerHTML = `<span class="row-eq"><span></span><span></span><span></span></span>`;
    leading.appendChild(eqOverlay);
  }

  const main = document.createElement("div");
  main.className = "track-main";
  const titleEl = document.createElement("div");
  titleEl.className = "track-title";
  titleEl.textContent = item.titulo || item.pedido;
  titleEl.title = titleEl.textContent;

  const subEl = document.createElement("div");
  subEl.className = "track-sub";
  const mode = modeLabel(item.modo);
  const modeEl = document.createElement("span");
  modeEl.className = `mode-tag ${mode.cls}`.trim();
  modeEl.textContent = mode.text;

  const queryEl = document.createElement("span");
  queryEl.className = "track-query";
  queryEl.textContent = item.album || (item.pedido && !item.pedido.startsWith("http") && item.pedido !== item.titulo ? item.pedido : "Audio guardado");
  queryEl.title = queryEl.textContent;
  subEl.append(modeEl, queryEl);
  if (item.hora) {
    const timeEl = document.createElement("span");
    timeEl.className = "track-time";
    timeEl.textContent = item.hora;
    subEl.append(timeEl);
  }
  main.append(titleEl, subEl);

  const right = document.createElement("div");
  right.className = "track-right";
  const pill = document.createElement("span");
  pill.className = "status-pill";
  pill.textContent = exists ? (item.estado || "Lista") : "Archivo movido";
  right.append(pill);

  if (item.archivo && exists) {
    const group = document.createElement("div");
    group.className = "row-actions-group";

    const playBtn = document.createElement("button");
    playBtn.type = "button";
    playBtn.className = "row-action-btn";
    playBtn.title = "Escuchar en el reproductor integrado";
    playBtn.setAttribute("aria-label", "Escuchar en el reproductor integrado");
    playBtn.dataset.icon = "play";
    playBtn.innerHTML = PLAY_ICON_SVG;
    playBtn.onclick = () => playHistoryItem(item);
    li._playBtn = playBtn;

    const folderBtn = document.createElement("button");
    folderBtn.type = "button";
    folderBtn.className = "row-action-btn";
    folderBtn.title = "Mostrar archivo en el Explorador";
    folderBtn.setAttribute("aria-label", "Mostrar archivo en el Explorador");
    folderBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`;
    folderBtn.onclick = async () => {
      const res = await apiPost("/api/reveal-file", { archivo: item.archivo });
      if (!res.ok) showToast(res.error || "No se pudo mostrar el archivo", "error");
    };

    group.append(playBtn, folderBtn);
    right.append(group);
  }

  li.append(leading, main, right);
  return li;
}

function renderHistory() {
  const hasHistory = state.historial.length > 0;
  els.emptyHistory.hidden = hasHistory;
  els.historyList.hidden = !hasHistory;
  els.historyToolbar.hidden = !hasHistory;

  const validIds = new Set(state.historial.map((h) => h.id));
  for (const [id, li] of historyNodes.entries()) {
    if (!validIds.has(id)) {
      li.remove();
      historyNodes.delete(id);
    }
  }

  const queryNorm = normalizeSearch(state.historyQuery.trim());
  let countListo = 0;
  let countRevisar = 0;
  let visible = 0;

  state.historial.forEach((item, idx) => {
    if (item.resultado === "revisar") countRevisar += 1;
    else countListo += 1;

    let li = historyNodes.get(item.id);
    if (!li) {
      li = createHistoryNode(item);
      historyNodes.set(item.id, li);
      if (idx === 0 && els.historyList.firstChild) {
        els.historyList.insertBefore(li, els.historyList.firstChild);
      } else {
        els.historyList.appendChild(li);
      }
    }

    const matchesFilter = state.historyFilter === "all" || item.resultado === state.historyFilter;
    const matchesSearch = !queryNorm || normalizeSearch(`${item.titulo} ${item.album} ${item.pedido}`).includes(queryNorm);
    const show = matchesFilter && matchesSearch;
    li.dataset.hidden = show ? "false" : "true";
    if (show) visible += 1;
  });

  els.hCountAll.textContent = String(state.historial.length);
  els.hCountListo.textContent = String(countListo);
  els.hCountRevisar.textContent = String(countRevisar);
  els.historyFilterEmpty.hidden = !hasHistory || visible > 0;
  els.tabHistoryCount.textContent = String(state.historial.length);

  // Hide starter samples once user has downloaded history.
  els.emptySamples.hidden = hasHistory;
  els.btnJumpHistory.hidden = !hasHistory;
  renderHeaderActions();
  window.requestAnimationFrame(() => updateViewportFade(els.historyViewport));
}

function renderAllTracks(immediate = false) {
  const hasActiveOrFailed = state.canciones.length > 0 || exitingIds.size > 0;
  const hasBatch = state.trabajando || state.resumen.total > 0 || state.canciones.length > 0;

  els.playlistBanner.hidden = !state.preparando;
  if (state.mensaje_preparando) {
    els.playlistBannerText.textContent = state.mensaje_preparando;
  }

  els.emptyQueue.hidden = hasActiveOrFailed || state.preparando;
  els.trackList.hidden = !hasActiveOrFailed;
  els.batchStrip.hidden = !hasBatch || state.preparando;

  const validIds = new Set(state.canciones.map((t) => t.id));
  for (const [id, refs] of rowNodes.entries()) {
    if (!validIds.has(id) && !exitingIds.has(id)) {
      refs.li.remove();
      rowNodes.delete(id);
      progressAnim.delete(id);
    }
  }

  state.canciones.forEach((track, idx) => {
    let refs = rowNodes.get(track.id);
    if (!refs) {
      refs = createTrackNode(track, idx, immediate);
      rowNodes.set(track.id, refs);
      els.trackList.appendChild(refs.li);
    } else {
      patchTrackNode(refs, track, idx, immediate);
    }
  });
  window.requestAnimationFrame(() => updateViewportFade(els.queueViewport));
}

function renderHeaderActions() {
  const isQueue = state.activeView === "queue";
  const hasMissing = state.historial.some((h) => h.existe === false);
  const hasFailed = state.canciones.some((c) => c.resultado === "error" || c.resultado === "cancelado");
  els.btnRetryFailed.hidden = !isQueue || state.trabajando || !hasFailed;
  els.btnClearQueue.hidden = !isQueue || state.canciones.length === 0 || state.trabajando;
  els.btnPruneHistory.hidden = isQueue || !hasMissing;
  els.btnClearHistory.hidden = isQueue || state.historial.length === 0;
}

function renderSoundButton() {
  const on = Boolean(state.sonido_fin);
  els.btnSoundToggle.classList.toggle("is-on", on);
  els.btnSoundToggle.setAttribute("aria-pressed", on ? "true" : "false");
  els.btnSoundToggle.title = on ? "Sonido y aviso al terminar (activado)" : "Sonido y aviso al terminar (silenciado)";
  els.soundIconOn.toggleAttribute("hidden", !on);
  els.soundIconOff.toggleAttribute("hidden", on);
}

function renderAppUpdateButton() {
  const info = state.actualizacion_app || {};
  const show = Boolean(info.disponible) || Boolean(state.actualizando_app);
  els.btnAppUpdate.hidden = !show;
  if (!show) return;
  els.btnAppUpdate.disabled = state.actualizando_app || state.trabajando;
  if (state.actualizando_app) {
    els.btnAppUpdateLabel.textContent = "Actualizando…";
  } else {
    els.btnAppUpdateLabel.textContent = info.version ? `Actualizar v${info.version}` : "Actualizar";
  }
  els.btnAppUpdate.title = info.nota ? `Nueva versión: ${info.nota}` : "Descargar e instalar nueva versión";
}

function renderOptions() {
  const locked = state.trabajando;
  els.soloAudioToggle.checked = Boolean(state.solo_audio);
  els.formatSelect.value = state.formato || "mp3_v0";

  els.optCover.classList.toggle("is-on", Boolean(state.incrustar_portada));
  els.optCover.setAttribute("aria-pressed", state.incrustar_portada ? "true" : "false");

  els.optAlbumFolder.classList.toggle("is-on", Boolean(state.subcarpeta_album));
  els.optAlbumFolder.setAttribute("aria-pressed", state.subcarpeta_album ? "true" : "false");

  els.optExpandPlaylists.classList.toggle("is-on", Boolean(state.expandir_playlists));
  els.optExpandPlaylists.setAttribute("aria-pressed", state.expandir_playlists ? "true" : "false");

  els.optionsBox.classList.toggle("is-disabled", locked);
  els.soloAudioToggle.disabled = locked;
  els.formatSelect.disabled = locked;
  els.optCover.disabled = locked;
  els.optAlbumFolder.disabled = locked;
  els.optExpandPlaylists.disabled = locked;
}

function renderLiveFeed() {
  const activeTracks = state.canciones.filter(isTrackActive);
  const last = state.ultima_completada;

  const showNow = state.trabajando && activeTracks.length > 0;
  const showLast = Boolean(last && last.titulo);

  els.liveFeed.hidden = !showNow && !showLast;
  els.liveNowWrap.hidden = !showNow;
  els.liveLastWrap.hidden = !showLast;

  if (showNow) {
    const lead = activeTracks[0].titulo || activeTracks[0].pedido;
    const extra = activeTracks.length > 1 ? ` (+${activeTracks.length - 1})` : "";
    const nowText = `${lead}${extra}`;
    if (nowText !== lastLiveNowKey) {
      lastLiveNowKey = nowText;
      els.liveNowText.textContent = nowText;
      els.liveNowText.title = activeTracks.map((t) => t.titulo || t.pedido).join(" · ");
    }
  } else {
    lastLiveNowKey = "";
  }

  if (showLast) {
    if (last.id && last.id !== lastCompletedId) {
      lastCompletedId = last.id;
      els.liveLastText.textContent = `Al historial: ${last.titulo}`;
      els.liveLastText.title = last.titulo;
      els.liveLastWrap.classList.remove("is-bump");
      window.requestAnimationFrame(() => els.liveLastWrap.classList.add("is-bump"));
    } else if (!els.liveLastText.textContent) {
      els.liveLastText.textContent = `Al historial: ${last.titulo}`;
      els.liveLastText.title = last.titulo;
    }
  }
}

function renderChrome(immediate = false) {
  const r = state.resumen;
  const shellState = state.deteniendo ? "stopping" : state.trabajando ? "working" : "idle";
  els.appShell.dataset.state = shellState;

  if (state.deteniendo) {
    els.transportLabel.textContent = "Deteniendo descargas…";
  } else if (state.preparando) {
    els.transportLabel.textContent = "Leyendo playlist…";
  } else if (state.trabajando) {
    const activeTxt = r.activas > 0 ? `${r.activas} en paralelo` : "Preparando cola";
    els.transportLabel.textContent = `Descargando · ${activeTxt}`;
  } else {
    els.transportLabel.textContent = "Listo para descargar";
  }

  const showPct = (state.trabajando && !state.preparando) || r.total > 0;
  els.transportPct.hidden = !showPct;
  if (immediate || r.total === 0) {
    globalDisplayPct = r.progreso || 0;
    applyGlobalTransform(globalDisplayPct, true);
  } else {
    ensureAnimLoop();
  }

  if (state.problema_entorno) {
    els.envAlert.hidden = false;
    els.envAlertText.textContent = state.problema_entorno;
  } else {
    els.envAlert.hidden = true;
  }

  if (state.carpeta) {
    els.folderPath.textContent = shortFolderPath(state.carpeta);
    els.folderPath.title = state.carpeta;
  }

  const locked = state.trabajando;
  els.songsInput.disabled = false;
  els.btnPaste.disabled = false;
  els.btnClearInput.disabled = false;
  els.btnChooseFolder.disabled = locked;
  els.btnDownload.disabled = state.deteniendo;
  els.btnDownloadLabel.textContent = locked ? "Agregar a la cola" : "Descargar";
  els.btnStop.disabled = !locked || state.deteniendo;

  renderSoundButton();
  renderAppUpdateButton();
  renderOptions();

  els.tabQueueCount.textContent = String(state.canciones.length);
  els.tabHistoryCount.textContent = String(state.historial.length);
  renderHeaderActions();
  window.requestAnimationFrame(syncTabsPill);

  if (state.preparando && state.canciones.length === 0) {
    els.queueSummary.textContent = "Extrayendo canciones…";
  } else if (r.total > 0) {
    els.queueSummary.textContent = `${r.terminadas} de ${r.total} terminadas`;
  } else if (state.historial.length > 0) {
    els.queueSummary.textContent = `${state.historial.length} en historial`;
  } else {
    els.queueSummary.textContent = "Sin descargas activas";
  }

  const statsKey = `${r.listo}:${r.revisar}:${r.duplicada || 0}:${r.error}:${r.cancelado}:${r.activas}:${r.total}`;
  if (statsKey !== lastBatchStatsKey) {
    lastBatchStatsKey = statsKey;
    const statParts = [];
    if (r.listo) statParts.push(`<span class="stat-dot is-listo">${r.listo} ${r.listo === 1 ? "lista" : "listas"}</span>`);
    if (r.revisar) statParts.push(`<span class="stat-dot is-revisar">${r.revisar} por revisar</span>`);
    if (r.duplicada) statParts.push(`<span class="stat-dot is-duplicada">${r.duplicada} ya ${r.duplicada === 1 ? "descargada" : "descargadas"}</span>`);
    if (r.error) statParts.push(`<span class="stat-dot is-error">${r.error} con error</span>`);
    if (r.cancelado) statParts.push(`<span class="stat-dot is-cancelado">${r.cancelado} ${r.cancelado === 1 ? "cancelada" : "canceladas"}</span>`);
    if (!statParts.length && r.total > 0) {
      statParts.push(`<span class="stat-dot">${r.activas || 0} descargando ahora</span>`);
    }
    els.batchStats.innerHTML = statParts.join("");
  }

  renderLiveFeed();
}

function applySnapshot(snap, immediate = false) {
  state.carpeta = snap.carpeta || state.carpeta;
  if (typeof snap.solo_audio === "boolean") state.solo_audio = snap.solo_audio;
  if (typeof snap.expandir_playlists === "boolean") state.expandir_playlists = snap.expandir_playlists;
  if (typeof snap.subcarpeta_album === "boolean") state.subcarpeta_album = snap.subcarpeta_album;
  if (typeof snap.incrustar_portada === "boolean") state.incrustar_portada = snap.incrustar_portada;
  if (snap.formato) state.formato = snap.formato;
  if (snap.tema === "light" || snap.tema === "dark") state.tema = snap.tema;
  if (typeof snap.color_caratula === "boolean") state.color_caratula = snap.color_caratula;
  if (snap.color_acento) applyAccentColor(snap.color_acento);
  else applyAccentColor(state.color_acento);
  if (typeof snap.sonido_fin === "boolean") state.sonido_fin = snap.sonido_fin;
  state.trabajando = Boolean(snap.trabajando);
  state.preparando = Boolean(snap.preparando);
  state.mensaje_preparando = snap.mensaje_preparando || "";
  state.deteniendo = Boolean(snap.deteniendo);
  state.actualizando_app = Boolean(snap.actualizando_app);
  if (snap.actualizacion_app) state.actualizacion_app = snap.actualizacion_app;
  state.ultima_completada = snap.ultima_completada || null;
  state.problema_entorno = snap.problema_entorno || "";
  state.canciones = Array.isArray(snap.canciones) ? snap.canciones : [];
  if (Array.isArray(snap.historial)) state.historial = snap.historial;
  if (snap.resumen) state.resumen = snap.resumen;
  if (!state.canciones.length && state.resumen.total === 0) {
    lastCompletedId = "";
    lastBatchStatsKey = "";
    lastLiveNowKey = "";
    lastPaintedGlobalPct = -1;
    lastGlobalRounded = -1;
  }
  renderAllTracks(immediate);
  renderHistory();
  renderChrome(immediate);
}

function applyCompletedTrack(payload) {
  const { track, historyItem, resumen, ultima_completada } = payload;
  if (resumen) state.resumen = resumen;
  if (ultima_completada) state.ultima_completada = ultima_completada;

  state.canciones = state.canciones.filter((t) => t.id !== track.id);
  if (historyItem) {
    state.historial = [historyItem, ...state.historial.filter((h) => h.id !== historyItem.id)];
  }

  const refs = rowNodes.get(track.id);
  if (refs) {
    exitingIds.add(track.id);
    refs.li.dataset.active = "false";
    refs.li.dataset.result = track.resultado || "listo";
    refs.leading.innerHTML = leadingMarkup(track, 0);
    refs.pill.textContent = track.estado || "Lista";
    refs.speed.hidden = true;
    const entry = progressAnim.get(track.id);
    if (entry) {
      entry.display = 100;
      entry.target = 100;
      entry.active = false;
      applyBarTransform(refs, entry);
    }
    refs.li.classList.add("just-finished");
    window.setTimeout(() => {
      refs.li.classList.add("is-moving-out");
      window.setTimeout(() => {
        exitingIds.delete(track.id);
        refs.li.remove();
        rowNodes.delete(track.id);
        progressAnim.delete(track.id);
        renderAllTracks(false);
      }, reducedMotion.matches ? 10 : 240);
    }, reducedMotion.matches ? 10 : 380);
  }

  renderHistory();
  els.tabHistoryCount.classList.remove("is-bump");
  window.requestAnimationFrame(() => els.tabHistoryCount.classList.add("is-bump"));
  renderChrome(false);
}

function applySkippedTrack(payload) {
  const { track, resumen } = payload;
  if (resumen) state.resumen = resumen;
  state.canciones = state.canciones.filter((t) => t.id !== track.id);

  const refs = rowNodes.get(track.id);
  if (refs) {
    exitingIds.add(track.id);
    refs.li.dataset.active = "false";
    refs.li.dataset.result = "duplicada";
    refs.leading.innerHTML = leadingMarkup(track, 0);
    refs.pill.textContent = "Ya descargada";
    refs.speed.hidden = true;
    const entry = progressAnim.get(track.id);
    if (entry) {
      entry.display = 100;
      entry.target = 100;
      entry.active = false;
      applyBarTransform(refs, entry);
    }
    window.setTimeout(() => {
      refs.li.classList.add("is-moving-out");
      window.setTimeout(() => {
        exitingIds.delete(track.id);
        refs.li.remove();
        rowNodes.delete(track.id);
        progressAnim.delete(track.id);
        renderAllTracks(false);
      }, reducedMotion.matches ? 10 : 240);
    }, reducedMotion.matches ? 10 : 520);
  }
  const nombre = track.titulo || track.pedido;
  showToast(`Omitida (ya descargada): ${nombre}`, "info");
  renderChrome(false);
}

function summarizeEnqueueNotice({ agregadas = 0, ya_en_disco = 0, ya_en_cola = 0, enqueued = false }) {
  const parts = [];
  if (agregadas > 0) {
    parts.push(
      enqueued
        ? `${agregadas} ${agregadas === 1 ? "agregada" : "agregadas"} a la cola`
        : `${agregadas} en cola`,
    );
  }
  if (ya_en_disco > 0) {
    parts.push(`${ya_en_disco} ya ${ya_en_disco === 1 ? "descargada (omitida)" : "descargadas (omitidas)"}`);
  }
  if (ya_en_cola > 0) {
    parts.push(`${ya_en_cola} ya en cola`);
  }
  if (!parts.length) return;
  showToast(parts.join(" · "), agregadas > 0 ? "success" : "info");
}

function applyTrackUpdate(payload) {
  const { track, resumen, trabajando, ultima_completada } = payload;
  const prevWorking = state.trabajando;
  if (typeof trabajando === "boolean") state.trabajando = trabajando;
  if (resumen) state.resumen = resumen;
  if (ultima_completada) state.ultima_completada = ultima_completada;

  const idx = state.canciones.findIndex((t) => t.id === track.id);
  if (idx >= 0) {
    const prev = state.canciones[idx];
    const progressOnly = (
      prevWorking === state.trabajando
      && !ultima_completada
      && prev.fase === track.fase
      && prev.resultado === track.resultado
      && prev.titulo === track.titulo
      && prev.modo === track.modo
      && prev.archivo === track.archivo
    );
    state.canciones[idx] = track;
    const refs = rowNodes.get(track.id);
    if (refs) {
      if (progressOnly) {
        refs.pill.textContent = track.estado || "En espera";
        const spd = track.velocidad || "";
        if (refs.speed.textContent !== spd) refs.speed.textContent = spd;
        refs.speed.hidden = !spd;
        syncTrackAnimTarget(track, false);
        return;
      }
      patchTrackNode(refs, track, idx, false);
    }
  } else {
    state.canciones.push(track);
    renderAllTracks(false);
  }
  renderChrome(false);
}

async function startDownload() {
  if (state.problema_entorno) {
    showToast(state.problema_entorno, "error");
    return;
  }
  const lines = parseLines(els.songsInput.value);
  if (!lines.length) {
    showToast("Escribe al menos una canción o pega un enlace.", "error");
    els.songsInput.focus();
    return;
  }
  const wasWorking = state.trabajando;
  if (state.sonido_fin && "Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().catch(() => {});
  }
  switchView("queue");
  const res = await apiPost("/api/download", {
    texto: els.songsInput.value,
    carpeta: state.carpeta,
    solo_audio: state.solo_audio,
    expandir_playlists: state.expandir_playlists,
    subcarpeta_album: state.subcarpeta_album,
    incrustar_portada: state.incrustar_portada,
    formato: state.formato,
  });
  if (!res.ok) {
    showToast(res.error || "No se pudo iniciar la descarga.", "error");
    return;
  }
  els.songsInput.value = "";
  updateLineCount();
  if (res.state) applySnapshot(res.state, false);
  if (res.expandiendo) {
    if (wasWorking) showToast("Leyendo playlist para agregarla a la cola…", "info");
  } else {
    summarizeEnqueueNotice({
      agregadas: res.agregadas || 0,
      ya_en_disco: res.ya_en_disco || 0,
      ya_en_cola: res.ya_en_cola || 0,
      enqueued: Boolean(res.enqueued),
    });
  }
}

function connectEvents() {
  if (sse) sse.close();
  sse = new EventSource("/api/events");

  sse.addEventListener("snapshot", (ev) => {
    applySnapshot(JSON.parse(ev.data), false);
  });

  sse.addEventListener("track", (ev) => {
    applyTrackUpdate(JSON.parse(ev.data));
  });

  sse.addEventListener("completed", (ev) => {
    applyCompletedTrack(JSON.parse(ev.data));
  });

  sse.addEventListener("skipped", (ev) => {
    applySkippedTrack(JSON.parse(ev.data));
  });

  sse.addEventListener("notice", (ev) => {
    const data = JSON.parse(ev.data);
    if (data.error) {
      showToast(data.error, "error");
      return;
    }
    summarizeEnqueueNotice({ ...data, enqueued: true });
  });

  sse.addEventListener("config", (ev) => {
    const cfg = JSON.parse(ev.data);
    Object.assign(state, cfg);
    if (!state.color_caratula) coverAccentOverride = null;
    applyAccentColor(state.color_acento);
    renderChrome(false);
  });

  sse.addEventListener("carpeta", (ev) => {
    const data = JSON.parse(ev.data);
    if (data.carpeta) {
      state.carpeta = data.carpeta;
      renderChrome(false);
    }
  });

  sse.addEventListener("deteniendo", () => {
    state.deteniendo = true;
    renderChrome(false);
  });

  sse.addEventListener("app_update", (ev) => {
    const data = JSON.parse(ev.data);
    if (data.actualizacion_app) state.actualizacion_app = data.actualizacion_app;
    state.actualizando_app = Boolean(data.actualizando_app);
    renderAppUpdateButton();
    if (data.error) {
      showToast(data.error, "error");
    } else if (data.reiniciando) {
      showToast(data.mensaje || "Actualizado. Reiniciando…", "success");
      window.setTimeout(() => window.close(), 700);
    }
  });

  sse.addEventListener("fin", (ev) => {
    const data = JSON.parse(ev.data);
    state.trabajando = false;
    state.preparando = false;
    state.mensaje_preparando = "";
    state.deteniendo = false;
    if (data.resumen) state.resumen = data.resumen;
    if (data.limpio) {
      state.ultima_completada = null;
      lastCompletedId = "";
      lastBatchStatsKey = "";
      lastLiveNowKey = "";
    }
    if (Array.isArray(data.faltantes) && data.faltantes.length > 0) {
      const actual = parseLines(els.songsInput.value);
      const combinado = [...actual, ...data.faltantes.filter((f) => !actual.includes(f))];
      els.songsInput.value = combinado.join("\n");
      updateLineCount();
    }

    const rLote = data.resumen_lote || state.resumen;
    const okCount = (rLote.listo || 0) + (rLote.revisar || 0);
    const dupCount = rLote.duplicada || 0;

    const finalizeUi = () => {
      renderAllTracks(true);
      renderHistory();
      renderChrome(true);
    };
    if (exitingIds.size > 0 && !reducedMotion.matches) {
      window.setTimeout(finalizeUi, 680);
    } else {
      finalizeUi();
    }

    const dupSuffix = dupCount > 0 ? ` · ${dupCount} ya ${dupCount === 1 ? "existía" : "existían"}` : "";
    notifyBatchComplete(okCount);
    if (data.faltantes && data.faltantes.length > 0) {
      showToast(
        `${okCount} en historial${dupSuffix} · ${data.faltantes.length} listas para reintentar`,
        "info",
        okCount > 0 ? { label: "Ver historial", onClick: () => switchView("history") } : null,
      );
    } else if (okCount > 0) {
      showToast(
        `${okCount === 1 ? "1 canción guardada" : `${okCount} canciones guardadas`} en Historial${dupSuffix}`,
        "success",
        { label: "Ver historial", onClick: () => switchView("history") },
      );
    } else if (dupCount > 0) {
      showToast(
        `${dupCount === 1 ? "La canción ya estaba descargada" : `${dupCount} canciones ya estaban descargadas`}`,
        "info",
      );
    }
  });
}

// Warn before closing window with active downloads
window.addEventListener("beforeunload", (ev) => {
  if (state.trabajando) {
    ev.preventDefault();
    ev.returnValue = "";
  }
});

// Track user scroll so auto-follow never fights manual browsing
els.queueViewport.addEventListener("wheel", () => {
  lastUserScrollAt = Date.now();
}, { passive: true });
els.queueViewport.addEventListener("pointerdown", () => {
  lastUserScrollAt = Date.now();
}, { passive: true });

// Tabs, history filters & search
els.tabQueue.addEventListener("click", () => switchView("queue"));
els.tabHistory.addEventListener("click", () => switchView("history"));
els.liveLastWrap.addEventListener("click", () => switchView("history"));
els.btnJumpHistory.addEventListener("click", () => switchView("history"));

els.historySearch.addEventListener("input", () => {
  state.historyQuery = els.historySearch.value;
  renderHistory();
});

els.historyFilterBar.addEventListener("click", (ev) => {
  const chip = ev.target.closest(".filter-chip");
  if (!chip) return;
  state.historyFilter = chip.dataset.hfilter;
  els.historyFilterBar.querySelectorAll(".filter-chip").forEach((btn) => {
    const active = btn.dataset.hfilter === state.historyFilter;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
  renderHistory();
});

// Options persistence
els.soloAudioToggle.addEventListener("change", () => {
  persistSettings({ solo_audio: els.soloAudioToggle.checked });
});

els.formatSelect.addEventListener("change", () => {
  persistSettings({ formato: els.formatSelect.value });
});

els.optCover.addEventListener("click", () => {
  persistSettings({ incrustar_portada: !state.incrustar_portada });
});

els.optAlbumFolder.addEventListener("click", () => {
  persistSettings({ subcarpeta_album: !state.subcarpeta_album });
});

els.optExpandPlaylists.addEventListener("click", () => {
  persistSettings({ expandir_playlists: !state.expandir_playlists });
});

// App self-update button
els.btnAppUpdate.addEventListener("click", async () => {
  const res = await apiPost("/api/app-update");
  if (!res.ok) {
    showToast(res.error || "No se pudo iniciar la actualización", "error");
  } else {
    state.actualizando_app = true;
    renderAppUpdateButton();
    showToast("Descargando nueva versión…", "info");
  }
});

// Sound toggle & Accent color picker popover
els.btnSoundToggle.addEventListener("click", () => {
  persistSettings({ sonido_fin: !state.sonido_fin });
  renderSoundButton();
  if (state.sonido_fin) playFinishChime();
});

els.btnRetryFailed.addEventListener("click", async () => {
  const res = await apiPost("/api/retry-failed");
  if (!res.ok) {
    showToast(res.error || "No se pudo reintentar", "error");
    return;
  }
  if (res.state) applySnapshot(res.state, false);
  showToast(`Reintentando ${res.reintentadas} canciones…`, "info");
});

// Integrated mini-player events
els.btnPlayPause.addEventListener("click", () => {
  if (!playingHistId) return;
  if (els.audioEngine.paused) els.audioEngine.play().catch(() => {});
  else els.audioEngine.pause();
  updatePlayerHighlights();
});

els.btnPrevTrack.addEventListener("click", () => stepHistoryPlayer(-1));
els.btnNextTrack.addEventListener("click", () => stepHistoryPlayer(1));
els.btnPlayerClose.addEventListener("click", closeMiniPlayer);

els.btnPlayerReveal.addEventListener("click", async () => {
  const current = state.historial.find((h) => h.id === playingHistId);
  if (!current || !current.archivo) return;
  const res = await apiPost("/api/reveal-file", { archivo: current.archivo });
  if (!res.ok) showToast(res.error || "No se pudo mostrar el archivo", "error");
});

els.btnMute.addEventListener("click", () => {
  const currentlyMuted = els.audioEngine.muted || els.audioEngine.volume <= 0.001;
  if (currentlyMuted) {
    const restored = lastVolume > 0.02 ? lastVolume : 0.85;
    els.audioEngine.muted = false;
    els.audioEngine.volume = restored;
    els.playerVolume.value = String(restored);
  } else {
    lastVolume = els.audioEngine.volume || 0.85;
    els.audioEngine.muted = true;
    els.playerVolume.value = "0";
  }
  updateVolumeUi();
});

els.playerVolume.addEventListener("input", () => {
  const vol = Number(els.playerVolume.value);
  els.audioEngine.volume = vol;
  els.audioEngine.muted = vol <= 0.001;
  if (vol > 0.02) lastVolume = vol;
  updateVolumeUi();
});

els.playerSeek.addEventListener("input", () => {
  seekingPlayer = true;
  setRangeFill(els.playerSeek);
  if (Number.isFinite(els.audioEngine.duration)) {
    const target = (Number(els.playerSeek.value) / 100) * els.audioEngine.duration;
    els.playerCurrentTime.textContent = formatTime(target);
  }
});

els.playerSeek.addEventListener("change", () => {
  if (Number.isFinite(els.audioEngine.duration)) {
    els.audioEngine.currentTime = (Number(els.playerSeek.value) / 100) * els.audioEngine.duration;
  }
  setRangeFill(els.playerSeek);
  seekingPlayer = false;
});

els.audioEngine.addEventListener("loadedmetadata", () => {
  els.playerDuration.textContent = formatTime(els.audioEngine.duration);
});

els.audioEngine.addEventListener("timeupdate", () => {
  if (seekingPlayer || !Number.isFinite(els.audioEngine.duration) || els.audioEngine.duration <= 0) return;
  els.playerCurrentTime.textContent = formatTime(els.audioEngine.currentTime);
  els.playerSeek.value = String((els.audioEngine.currentTime / els.audioEngine.duration) * 100);
  setRangeFill(els.playerSeek);
});

els.audioEngine.addEventListener("play", updatePlayerHighlights);
els.audioEngine.addEventListener("playing", updatePlayerHighlights);
els.audioEngine.addEventListener("pause", updatePlayerHighlights);
els.audioEngine.addEventListener("ended", () => stepHistoryPlayer(1));

// Accent color, theme & cover-color popover
els.btnColorPicker.addEventListener("click", (ev) => {
  ev.stopPropagation();
  toggleColorPopover();
});

els.colorPopover.addEventListener("click", (ev) => {
  ev.stopPropagation();
});

els.btnThemeDark.addEventListener("click", () => {
  if (state.tema === "dark") return;
  state.tema = "dark";
  applyAccentColor(state.color_acento);
  persistSettings({ tema: "dark" });
});

els.btnThemeLight.addEventListener("click", () => {
  if (state.tema === "light") return;
  state.tema = "light";
  applyAccentColor(state.color_acento);
  persistSettings({ tema: "light" });
});

els.coverAccentToggle.addEventListener("change", () => {
  state.color_caratula = els.coverAccentToggle.checked;
  if (!state.color_caratula) {
    coverAccentOverride = null;
  } else if (playingHistId && els.playerCover.complete && els.playerCover.naturalWidth > 0) {
    coverAccentOverride = extractDominantColor(els.playerCover);
  }
  applyAccentColor(state.color_acento);
  persistSettings({ color_caratula: state.color_caratula });
});

els.colorPresets.addEventListener("click", (ev) => {
  const btn = ev.target.closest(".preset-dot");
  if (!btn) return;
  coverAccentOverride = null;
  applyAccentColor(btn.dataset.color);
  persistSettings({ color_acento: btn.dataset.color });
});

els.customColorInput.addEventListener("input", () => {
  applyAccentColor(els.customColorInput.value, { persistPreview: true });
});

els.customColorInput.addEventListener("change", () => {
  coverAccentOverride = null;
  applyAccentColor(els.customColorInput.value);
  persistSettings({ color_acento: els.customColorInput.value });
});

els.btnResetColor.addEventListener("click", () => {
  coverAccentOverride = null;
  state.tema = "dark";
  state.color_caratula = false;
  applyAccentColor(DEFAULT_ACCENT);
  persistSettings({ color_acento: DEFAULT_ACCENT, tema: "dark", color_caratula: false });
});

document.addEventListener("click", () => {
  if (!els.colorPopover.hidden) toggleColorPopover(false);
});

document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape" && !els.colorPopover.hidden) {
    toggleColorPopover(false);
    els.btnColorPicker.focus();
    return;
  }
  if (!playingHistId || els.miniPlayer.hidden) return;
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  if (tag === "TEXTAREA" || tag === "INPUT" || tag === "SELECT") return;

  if (ev.code === "Space" && tag !== "BUTTON") {
    ev.preventDefault();
    if (els.audioEngine.paused) els.audioEngine.play().catch(() => {});
    else els.audioEngine.pause();
    updatePlayerHighlights();
  } else if (ev.key === "ArrowLeft") {
    ev.preventDefault();
    els.audioEngine.currentTime = Math.max(0, (els.audioEngine.currentTime || 0) - 5);
    if (Number.isFinite(els.audioEngine.duration) && els.audioEngine.duration > 0) {
      els.playerSeek.value = String((els.audioEngine.currentTime / els.audioEngine.duration) * 100);
      setRangeFill(els.playerSeek);
    }
  } else if (ev.key === "ArrowRight") {
    ev.preventDefault();
    const dur = Number.isFinite(els.audioEngine.duration) ? els.audioEngine.duration : Infinity;
    els.audioEngine.currentTime = Math.min(dur, (els.audioEngine.currentTime || 0) + 5);
    if (Number.isFinite(els.audioEngine.duration) && els.audioEngine.duration > 0) {
      els.playerSeek.value = String((els.audioEngine.currentTime / els.audioEngine.duration) * 100);
      setRangeFill(els.playerSeek);
    }
  }
});

// Editor & main action bindings
els.songsInput.addEventListener("input", updateLineCount);
els.songsInput.addEventListener("keydown", (ev) => {
  if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter" && !state.deteniendo) {
    ev.preventDefault();
    startDownload();
  }
});

els.btnDownload.addEventListener("click", startDownload);

els.btnStop.addEventListener("click", async () => {
  state.deteniendo = true;
  renderChrome(false);
  await apiPost("/api/stop");
});

els.btnChooseFolder.addEventListener("click", async () => {
  const res = await apiPost("/api/choose-folder");
  if (!res.ok) {
    showToast(res.error || "No se pudo elegir la carpeta", "error");
    return;
  }
  if (res.carpeta) {
    state.carpeta = res.carpeta;
    renderChrome(false);
    showToast("Carpeta de destino actualizada", "success");
  }
});

els.btnOpenFolder.addEventListener("click", async () => {
  const res = await apiPost("/api/open-folder", { carpeta: state.carpeta });
  if (!res.ok) showToast(res.error || "No se pudo abrir la carpeta", "error");
});

els.btnPaste.addEventListener("click", async () => {
  try {
    const clip = await navigator.clipboard.readText();
    if (!clip || !clip.trim()) {
      showToast("El portapapeles está vacío", "info");
      return;
    }
    const existing = els.songsInput.value.trim();
    els.songsInput.value = existing ? `${existing}\n${clip.trim()}` : clip.trim();
    updateLineCount();
    els.songsInput.focus();
  } catch {
    showToast("Usa Ctrl+V para pegar tus canciones", "info");
    els.songsInput.focus();
  }
});

els.btnClearInput.addEventListener("click", () => {
  els.songsInput.value = "";
  updateLineCount();
  els.songsInput.focus();
});

els.btnClearQueue.addEventListener("click", async () => {
  const res = await apiPost("/api/clear");
  if (res.ok && res.state) applySnapshot(res.state, true);
});

els.btnPruneHistory.addEventListener("click", async () => {
  const res = await apiPost("/api/prune-history");
  if (res.ok && res.state) {
    applySnapshot(res.state, true);
    showToast(
      res.eliminados === 1 ? "1 entrada movida eliminada" : `${res.eliminados} entradas movidas eliminadas`,
      "info",
    );
  }
});

els.btnClearHistory.addEventListener("click", async () => {
  const res = await apiPost("/api/clear-history");
  if (res.ok && res.state) {
    applySnapshot(res.state, true);
    showToast("Historial vaciado", "info");
  }
});

els.emptyQueue.addEventListener("click", (ev) => {
  const sample = ev.target.closest(".sample-pill[data-sample]");
  if (!sample) return;
  const text = sample.dataset.sample;
  const current = parseLines(els.songsInput.value);
  if (!current.includes(text)) {
    els.songsInput.value = current.length ? `${els.songsInput.value.trim()}\n${text}` : text;
    updateLineCount();
  }
  els.songsInput.focus();
});

// Drag and drop .txt files or text onto editor
let dragDepth = 0;
els.dropZone.addEventListener("dragenter", (ev) => {
  ev.preventDefault();
  dragDepth += 1;
  els.dropZone.classList.add("is-dragover");
});

els.dropZone.addEventListener("dragover", (ev) => {
  ev.preventDefault();
});

els.dropZone.addEventListener("dragleave", () => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) els.dropZone.classList.remove("is-dragover");
});

els.dropZone.addEventListener("drop", async (ev) => {
  ev.preventDefault();
  dragDepth = 0;
  els.dropZone.classList.remove("is-dragover");

  const chunks = [];
  if (ev.dataTransfer.files && ev.dataTransfer.files.length) {
    for (const file of ev.dataTransfer.files) {
      if (file.type.startsWith("text/") || /\.(txt|m3u|csv)$/i.test(file.name)) {
        chunks.push(await file.text());
      }
    }
  } else {
    const plain = ev.dataTransfer.getData("text/plain");
    if (plain) chunks.push(plain);
  }
  const combined = chunks.join("\n").trim();
  if (!combined) {
    showToast("Suelta un archivo .txt o enlaces de canciones", "info");
    return;
  }
  const existing = els.songsInput.value.trim();
  els.songsInput.value = existing ? `${existing}\n${combined}` : combined;
  updateLineCount();
  showToast("Lista agregada al cuadro", "success");
});

// Scroll edge fades & resize listeners
els.queueViewport.addEventListener("scroll", () => updateViewportFade(els.queueViewport), { passive: true });
els.historyViewport.addEventListener("scroll", () => updateViewportFade(els.historyViewport), { passive: true });
window.addEventListener("resize", () => {
  syncTabsPill();
  updateViewportFade(state.activeView === "queue" ? els.queueViewport : els.historyViewport);
}, { passive: true });

// Init
updateLineCount();
setRangeFill(els.playerSeek);
updateVolumeUi();
window.requestAnimationFrame(() => {
  syncTabsPill();
  updateViewportFade(els.queueViewport);
});
connectEvents();
fetch("/api/state")
  .then((r) => r.json())
  .then((snap) => applySnapshot(snap, true))
  .catch(() => {});
