const $ = (selector) => document.querySelector(selector);

const app = $("#app");
const coverA = $("#cover-a");
const coverB = $("#cover-b");
const coverFallback = $("#cover-fallback");
const title = $("#title");
const artists = $("#artists");
const album = $("#album");
const meta = $("#meta");
const connection = $("#connection");
const brandDot = $(".brand-dot");
const panel = $("#track-panel");
const lyricsPanel = $("#lyrics-panel");
const statsPanel = $("#stats-panel");
const statsGrid = $("#stats-grid");
const statsPeriods = $("#stats-periods");
const importPanel = $("#import");
const importFiles = $("#import-files");
const importPreview = $("#import-preview");
const importGrid = $("#import-grid");
const importStatus = $("#import-status");
const importCommit = $("#import-commit");
const importCancel = $("#import-cancel");
const discoverPanel = $("#discover-panel");
const discoverGrid = $("#discover-grid");
const discoverPeriods = $("#discover-periods");
const playerPanel = $("#player-panel");
const playerCover = $("#player-cover");
const playerCoverFallback = $("#player-cover-fallback");
const playerTitle = $("#player-title");
const playerArtists = $("#player-artists");
const playerAlbum = $("#player-album");
const playerDevice = $("#player-device");
const playerDeviceName = $("#player-device-name");
const playerList = $("#player-list");
const playerListMeta = $("#player-list-meta");
const playerElapsed = $("#player-elapsed");
const playerDuration = $("#player-duration");
const playerSeek = $("#player-seek");
const playerToggle = $("#player-toggle");
const playerVolume = $("#player-volume");
const playerVolumeOut = $("#player-volume-out");
const playerDeviceSelect = $("#player-device-select");
const playerDeviceRefresh = $("#player-device-refresh");
const playerTabAlbum = $("#player-tab-album");
const playerTabQueue = $("#player-tab-queue");
const playerLyrics = $("#player-lyrics");
const playerLyricsSource = $("#player-lyrics-source");
const playerLyricsMatch = $("#player-lyrics-match");
const playerLyricsLines = $("#player-lyrics-lines");
const playerShuffle = $("#player-shuffle");
const playerRepeat = $("#player-repeat");
const playerRepeatLabel = $("#player-repeat-label");
const recapPanel = $("#recap");
const recapBody = $("#recap-body");
const lyricsView = $("#lyrics");
const lyricMode = $("#lyric-mode");
const lyricSource = $("#lyric-source");
const lyricsMatchButton = $("#lyrics-match");
const lyricsTranslate = $("#lyrics-translate");
const playerLyricsTranslate = $("#player-lyrics-translate");
const lyricsRomaji = $("#lyrics-romaji");
const playerLyricsRomaji = $("#player-lyrics-romaji");
const playerEngine = $("#player-engine");
const bilingualPanel = $("#bilingual-panel");
const bilingualLines = $("#bilingual-lines");
const bilingualSource = $("#bilingual-source");
const bilingualTargetLabel = $("#bilingual-target-label");
const bilingualTargetSelect = $("#bilingual-target");
const bilingualStatus = $("#bilingual-status");
const bilingualRetry = $("#bilingual-retry");
const bilingualMatch = $("#bilingual-match");
const graphPanel = $("#graph-panel");
const graphBody = $("#graph-body");
const graphCanvas = $("#graph-canvas");
const graphDetail = $("#graph-detail");
const graphPeriods = $("#graph-periods");
const graphSubtitle = $("#graph-subtitle");
const graphTip = $("#graph-tip");
const flowPanel = $("#flow-panel");
const flowVideo = $("#flow-video");
const flowLines = $("#flow-lines");
const flowTitle = $("#flow-title");
const flowArtists = $("#flow-artists");
const flowTarget = $("#flow-target");
const flowVideoToggle = $("#flow-video-toggle");
const flowStatus = $("#flow-status");
const flowHint = $("#flow-hint");
const flowVideoPref = $("#flow-video-pref");
const spectrum = $("#spectrum");
const minimalFlow = $("#minimal-flow");
const progress = $("#progress");
const progressGlow = $("#progress-glow");
const elapsed = $("#elapsed");
const duration = $("#duration");
const modeSelect = $("#mode-select");
const settings = $("#settings");
const modeGrid = $("#mode-grid");
const lyricLines = $("#lyric-lines");
const lyricLinesOut = $("#lyric-lines-out");
const lyricOffset = $("#lyric-offset");
const lyricOffsetOut = $("#lyric-offset-out");
const intensityInput = $("#intensity");
const intensityOut = $("#intensity-out");
const effectsInput = $("#effects");
const tempoInput = $("#tempo");
const showLyrics = $("#show-lyrics");
const externalLyrics = $("#external-lyrics");
const lyricsSource = $("#lyrics-source");
const translateTarget = $("#translate-target");
const fontFamily = $("#font-family");
const fontScale = $("#font-scale");
const fontScaleOut = $("#font-scale-out");

const FONT_STACKS = {
  inter:
    'Inter, "Hanken Grotesk", system-ui, -apple-system, "Segoe UI", sans-serif',
  system:
    'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif',
  humanist:
    '"Atkinson Hyperlegible", "Segoe UI", "Trebuchet MS", system-ui, sans-serif',
  rounded: '"Nunito", "Quicksand", "Segoe UI", system-ui, sans-serif',
  serif: 'Georgia, "Iowan Old Style", "Times New Roman", serif',
  mono:
    '"JetBrains Mono", "SFMono-Regular", Consolas, "Liberation Mono", monospace',
};

const LYRICS_SOURCE_LABELS = {
  spotatui: "SPOTATUI",
  lrclib: "LRCLIB",
  netease: "NETEASE",
  genius: "GENIUS",
  "lyrics.ovh": "LYRICS.OVH",
};
const LYRICS_SOURCES = ["auto", "lrclib", "netease", "genius", "lyrics.ovh"];
const TRANSLATE_LABELS = {
  es: "ES",
  en: "EN",
  fr: "FR",
  de: "DE",
  it: "IT",
  pt: "PT",
  ja: "JA",
  ko: "KO",
  ru: "RU",
  zh: "ZH",
};
const TRANSLATE_NAMES = {
  es: "ESPAÑOL",
  en: "ENGLISH",
  fr: "FRANÇAIS",
  de: "DEUTSCH",
  it: "ITALIANO",
  pt: "PORTUGUÊS",
  ja: "日本語",
  ko: "한국어",
  ru: "РУССКИЙ",
  zh: "中文",
};

const STORAGE_KEY = "spotatui-visualizer:config";
const BUILD = "0.18.0 · Flow, dispositivos y mapa recomendado";
const TOKEN = document.querySelector('meta[name="viz-token"]')?.content || "";

/** Every API call carries the local token; without it the server answers 401. */
const api = (path, options = {}) =>
  fetch(path, {
    ...options,
    headers: { ...(options.headers || {}), "X-Visualizer-Token": TOKEN },
  });

/** `<img>` cannot send headers, so the artwork endpoint accepts `?t=`. */
const artUrl = (kind, name, artist = "") => {
  const query = new URLSearchParams({ type: kind, name: name || "" });
  if (artist) query.set("artist", artist);
  query.set("t", TOKEN);
  return `/api/art?${query}`;
};

/** The first entry is the original layout and stays the default. */
const MODES = [
  {
    id: "cover",
    label: "Portada + letra",
    hint: "Carátula grande, letra sincronizada y halo de color",
  },
  { id: "karaoke", label: "Karaoke", hint: "Línea actual enorme que late con cada verso" },
  { id: "visualizer", label: "Visualizador", hint: "Pulso, barras y color de la portada" },
  { id: "cinematic", label: "Cinemático", hint: "Portada dominante con fondo en movimiento" },
  { id: "minimal", label: "Minimalista", hint: "Título, artistas y progreso" },
  { id: "stats", label: "Estadísticas", hint: "Tu historial de Spotatui en tarjetas" },
  { id: "discover", label: "Descubrir", hint: "Redescubre, joyas ocultas y afinidades" },
  { id: "player", label: "Reproductor", hint: "Cola, disco y controles sin cambiar de dispositivo" },
  {
    id: "bilingual",
    label: "Traducción",
    hint: "Letra original y traducida, línea a línea",
  },
  {
    id: "graph",
    label: "Mapa",
    hint: "Artistas, discos, pistas y listas conectados",
  },
  {
    id: "flow",
    label: "Flow",
    hint: "Letra enorme, traducción pequeña y vídeo de fondo",
  },
];

const DEFAULT_CONFIG = {
  mode: "cover",
  lyricLines: 8,
  showLyrics: true,
  effects: true,
  intensity: 70,
  offsetMs: 0,
  tempo: true,
  externalLyrics: true,
  lyricsSource: "auto",
  translateTarget: "es",
  fontFamily: "inter",
  fontScale: 1,
  flowVideo: true,
};

function loadConfig() {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    const mode = MODES.some((entry) => entry.id === stored.mode)
      ? stored.mode
      : "cover";
    const lines = Number(stored.lyricLines);
    const strength = Number(stored.intensity);
    const offset = Number(stored.offsetMs);
    const offsets = {};
    if (stored.offsets && typeof stored.offsets === "object") {
      for (const [name, value] of Object.entries(stored.offsets)) {
        const milliseconds = Number(value);
        if (name && Number.isFinite(milliseconds)) {
          offsets[name] = Math.min(2000, Math.max(-2000, Math.round(milliseconds)));
        }
      }
    }
    return {
      mode,
      lyricLines: Number.isFinite(lines) ? Math.min(14, Math.max(3, lines)) : 8,
      showLyrics: stored.showLyrics !== false,
      effects: stored.effects !== false,
      intensity: Number.isFinite(strength)
        ? Math.min(100, Math.max(0, strength))
        : 70,
      offsetMs: Number.isFinite(offset)
        ? Math.min(2000, Math.max(-2000, offset))
        : 0,
      tempo: stored.tempo !== false,
      externalLyrics: stored.externalLyrics !== false,
      lyricsSource: LYRICS_SOURCES.includes(stored.lyricsSource)
        ? stored.lyricsSource
        : "auto",
      translateTarget: TRANSLATE_LABELS[stored.translateTarget]
        ? stored.translateTarget
        : "es",
      fontFamily: FONT_STACKS[stored.fontFamily] ? stored.fontFamily : "inter",
      fontScale: Number.isFinite(Number(stored.fontScale))
        ? Math.min(1.4, Math.max(0.8, Number(stored.fontScale)))
        : 1,
      flowVideo: stored.flowVideo !== false,
      offsets,
    };
  } catch {
    return { ...DEFAULT_CONFIG };
  }
}

let saveTimer = 0;

function saveConfig() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
  } catch {
    // A private window may refuse storage; the server copy still persists.
  }
  window.clearTimeout(saveTimer);
  saveTimer = window.setTimeout(() => {
    api("/api/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(config),
    }).catch(() => {});
  }, 400);
}

async function loadServerConfig() {
  try {
    const response = await api("/api/config");
    if (!response.ok) return;
    const data = await response.json();
    if (data.stored && data.config) {
      const merged = {
        ...config,
        ...data.config,
        offsets: { ...config.offsets, ...(data.config.offsets || {}) },
      };
      Object.assign(config, merged);
      if (forcedMode) config.mode = forcedMode;
      applyConfig();
      clearLyricsFallback();
      if (snapshot) requestFallbackLyrics(snapshot);
    } else {
      saveConfig();
    }
  } catch {
    // The local copy keeps working when the server is unreachable.
  }
}

const config = loadConfig();

// `?mode=karaoke` previews a mode for this window without changing the saved one.
const params = new URLSearchParams(location.search);
const paramMode = params.get("mode");
const forcedMode = MODES.some((entry) => entry.id === paramMode) ? paramMode : null;
if (forcedMode) config.mode = forcedMode;

const BAR_COUNT = 48;
const bars = [];
for (let index = 0; index < BAR_COUNT; index += 1) {
  const bar = document.createElement("span");
  bar.className = "bar";
  spectrum.append(bar);
  bars.push(bar);
}

let snapshot = null;
let engineInfo = null;
let trackKey = null;
let lyricSignature = "";
let lyricData = [];
let syncedLyrics = false;
let activeIndex = -1;
let lastPosition = 0;
let driftMs = 0;
let lastUpdateSeen = 0;
let pollBusy = false;

let phase = 0;
let levels = new Array(BAR_COUNT).fill(0);
let pulseAt = -1e9;
let seed = hashString("spotatui");
let lastFrame = performance.now();

let coverFront = coverA;
let coverUrl = null;
let shownCoverUrl = null;
let coverFailedUrl = null;
let coverRequest = 0;
let paletteToken = 0;
let analysis = null;
let analysisKey = null;
let analysisToken = 0;
let nextBeatAt = 0;
const analysisCache = new Map();

const formatTime = (ms) => {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
};

function hashString(value) {
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

/* ---------- Cover art: crossfade and palette ---------- */

function rgbToHsl(red, green, blue) {
  const max = Math.max(red, green, blue);
  const min = Math.min(red, green, blue);
  const light = (max + min) / 2;
  if (max === min) return [0, 0, light];
  const delta = max - min;
  const sat = light > 0.5 ? delta / (2 - max - min) : delta / (max + min);
  let hue;
  if (max === red) hue = (green - blue) / delta + (green < blue ? 6 : 0);
  else if (max === green) hue = (blue - red) / delta + 2;
  else hue = (red - green) / delta + 4;
  return [hue / 6, sat, light];
}

const hsl = (hue, sat, light) =>
  `hsl(${Math.round(((hue % 1) + 1) % 1 * 360)} ${Math.round(sat * 100)}% ${Math.round(light * 100)}%)`;

function fallbackPalette(key) {
  const base = (hashString(key || "spotatui") % 360) / 360;
  const accent = hsl(base, 0.62, 0.62);
  return {
    accent,
    accent2: hsl((base + 0.08) % 1, 0.55, 0.7),
    ambient: [
      hsl((base + 0.02) % 1, 0.5, 0.22),
      hsl((base + 0.42) % 1, 0.45, 0.18),
      hsl((base + 0.72) % 1, 0.4, 0.16),
    ],
  };
}

async function paletteFromCover(url, token) {
  try {
    const response = await api(`/api/cover?url=${encodeURIComponent(url)}`, {
      cache: "force-cache",
    });
    if (!response.ok) return null;
    const blob = await response.blob();
    const bitmap = await createImageBitmap(blob);
    if (token !== paletteToken) return null;

    const size = 56;
    const canvas = document.createElement("canvas");
    canvas.width = size;
    canvas.height = size;
    const context = canvas.getContext("2d", { willReadFrequently: true });
    context.drawImage(bitmap, 0, 0, size, size);
    const { data } = context.getImageData(0, 0, size, size);
    bitmap.close?.();

    const buckets = new Map();
    for (let index = 0; index < data.length; index += 4) {
      const alpha = data[index + 3] / 255;
      if (alpha < 0.55) continue;
      const [hue, sat, light] = rgbToHsl(
        data[index] / 255,
        data[index + 1] / 255,
        data[index + 2] / 255,
      );
      if (sat < 0.14 || light < 0.08 || light > 0.95) continue;
      const bucket = Math.floor(hue * 18) % 18;
      const weight = sat * (1 - Math.abs(light - 0.55)) * alpha;
      const entry = buckets.get(bucket) || { weight: 0, hue: 0, sat: 0, light: 0 };
      entry.weight += weight;
      entry.hue += hue * weight;
      entry.sat += sat * weight;
      entry.light += light * weight;
      buckets.set(bucket, entry);
    }

    const colours = [...buckets.values()]
      .filter((entry) => entry.weight > 0)
      .map((entry) => ({
        weight: entry.weight,
        hue: entry.hue / entry.weight,
        sat: entry.sat / entry.weight,
        light: entry.light / entry.weight,
      }))
      .sort((a, b) => b.weight - a.weight);

    if (colours.length === 0) return null;

    // The accent is the most present colour that can read on a dark panel.
    const vivid =
      colours.find(
        (colour) => colour.light >= 0.42 && colour.light <= 0.8 && colour.sat >= 0.25,
      ) || colours[0];
    const accentLight = Math.max(0.58, Math.min(0.78, vivid.light + 0.12));
    const accents = colours
      .filter((colour) => colour !== vivid)
      .slice(0, 2);
    const secondary = accents[0] || vivid;

    return {
      accent: hsl(vivid.hue, Math.max(0.5, vivid.sat), accentLight),
      accent2: hsl(secondary.hue, Math.max(0.42, secondary.sat), 0.7),
      ambient: colours.slice(0, 3).map((colour) => {
        const hue = (colour.hue + 1) % 1;
        return hsl(hue, Math.min(0.55, Math.max(0.3, colour.sat)), 0.2);
      }),
    };
  } catch {
    return null;
  }
}

function applyPalette(palette) {
  const root = document.documentElement.style;
  root.setProperty("--accent", palette.accent);
  root.setProperty("--accent-2", palette.accent2);
  palette.ambient.forEach((colour, index) => {
    root.setProperty(`--ambient-${index + 1}`, colour);
  });
  refreshFlowPalette();
  refreshGraphColors();
  redrawTasteMaps();
}

async function updatePalette(track) {
  const key = track?.uri || track?.title || "";
  coverUrl = track?.cover_url || null;
  if (coverUrl) {
    document.documentElement.style.setProperty(
      "--cover-url",
      `url("${String(coverUrl).replace(/"/g, "%22")}")`,
    );
  } else {
    document.documentElement.style.removeProperty("--cover-url");
  }

  const token = (paletteToken += 1);
  if (!coverUrl) {
    applyPalette(fallbackPalette(key));
    return;
  }
  const palette = await paletteFromCover(coverUrl, token);
  if (token !== paletteToken) return;
  applyPalette(palette || fallbackPalette(key));
}

function showCover(url) {
  // Compare against what is actually on screen: the new URL was just stored
  // for the palette, and comparing against it skipped every track change.
  if (url === shownCoverUrl) return;
  const request = (coverRequest += 1);

  if (!url) {
    coverA.classList.remove("visible");
    coverB.classList.remove("visible");
    coverFallback.hidden = false;
    shownCoverUrl = null;
    return;
  }
  if (url === coverFailedUrl) {
    coverFallback.hidden = false;
    return;
  }

  const incoming = coverFront === coverA ? coverB : coverA;
  const outgoing = coverFront;
  incoming.classList.remove("visible");
  incoming.onload = () => {
    if (request !== coverRequest) return;
    coverFallback.hidden = true;
    incoming.classList.add("visible");
    outgoing.classList.remove("visible");
    coverFront = incoming;
    shownCoverUrl = url;
    coverFailedUrl = null;
  };
  incoming.onerror = () => {
    if (request !== coverRequest) return;
    coverFailedUrl = url;
    coverFallback.hidden = false;
  };
  incoming.src = url;
}

/* ---------- Track and lyrics ---------- */

function changedTrack(nextKey) {
  panel.classList.remove("entering");
  void panel.offsetWidth;
  panel.classList.add("entering");
  window.setTimeout(() => panel.classList.remove("entering"), 500);
  trackKey = nextKey;
  seed = hashString(nextKey || "spotatui");
  pulseAt = -1e9;
  analysis = null;
  analysisKey = null;
  nextBeatAt = 0;
  driftMs = 0;
  lastUpdateSeen = 0;
  lastPosition = 0;
  syncOffsetUi();
  updateMeta();
}

function updateMeta() {
  const parts = [];
  if (snapshot?.track?.is_live) parts.push("EN DIRECTO");
  if (analysis?.bpm) parts.push(`${Math.round(analysis.bpm)} BPM`);
  if (analysis?.key) parts.push(analysis.key.toUpperCase());
  meta.textContent = parts.join(" · ");
  meta.hidden = parts.length === 0;
}

async function requestAnalysis(track, key) {
  if (!track?.title || !Array.isArray(track.artists) || track.artists.length === 0) {
    return;
  }
  if (analysisKey === key) return;
  analysisKey = key;
  const cacheKey = `${track.artists.join(",")}|${track.title}`;
  const cached = analysisCache.get(cacheKey);
  if (cached) {
    analysis = cached;
    updateMeta();
    return;
  }
  const token = (analysisToken += 1);
  try {
    const query = new URLSearchParams({
      artist: track.artists[0],
      title: track.title,
      duration_ms: String(Number(track.duration_ms) || 0),
    });
    const response = await api(`/api/analysis?${query}`);
    if (!response.ok) return;
    const data = await response.json();
    if (token !== analysisToken || analysisKey !== key) return;
    analysis = data && Number(data.bpm) > 0 ? data : null;
    if (analysis) analysisCache.set(cacheKey, analysis);
    updateMeta();
  } catch {
    // Tempo is optional; the pulse and palette still work without it.
  }
}

function showTrack(track) {
  const key = track?.uri || track?.title || null;
  if (key !== trackKey) {
    changedTrack(key);
    clearLyricsFallback();
  }
  title.textContent = track?.title || "Esperando a Spotatui";
  artists.textContent =
    track?.artists?.join(" · ") || "Abre Spotatui para reproducir música";
  album.textContent = track?.album || "";
  updateMeta();

  updatePalette(track);
  showCover(track?.cover_url || null);
  if (track) requestAnalysis(track, key);
}

let fallbackLyrics = null;
let lyricsMatchIndex = 0;
let lyricsBusy = false;
let showTranslation = false;
let translatedLyrics = null;
let translationBusy = false;
const translationCache = new Map();
const translationPending = new Map();
let showRomanization = false;
let romanizedLyrics = null;
let romanizationBusy = false;
const romanizationCache = new Map();
const romanizationPending = new Map();
let bilingualSignature = "";
let bilingualActive = -1;
let bilingualBusy = false;
let bilingualRequestKey = "";
let flowSignature = "";
let flowActive = -1;
let flowTranslationBusy = false;
let flowTranslationKey = "";
let flowVideoKey = "";
let flowVideoBusy = false;
let flowRows = [];
let flowVideoState = "";
let flowCandidates = [];
let flowCandidateIndex = 0;
let flowFrameId = "";
let flowFrameCounter = 0;
let lyricsRequestKey = "";
let lyricsRequestSeq = 0;
let fallbackPending = false;

const lyricsTrackKey = (track) => {
  if (!track) return "";
  if (track.uri) return track.uri;
  return `${track.title || ""}|${(track.artists || []).join(",")}`;
};

function clearLyricsFallback() {
  fallbackLyrics = null;
  lyricsMatchIndex = 0;
  lyricsRequestKey = "";
  lyricsBusy = false;
  fallbackPending = false;
  lyricsRequestSeq += 1;
  showTranslation = false;
  translatedLyrics = null;
  translationBusy = false;
  showRomanization = false;
  romanizedLyrics = null;
  romanizationBusy = false;
  bilingualRequestKey = "";
  bilingualSignature = "";
  bilingualActive = -1;
  lyricsMatchButton.hidden = true;
  playerLyricsMatch.hidden = true;
  bilingualMatch.hidden = true;
  lyricsTranslate.hidden = true;
  playerLyricsTranslate.hidden = true;
  lyricsRomaji.hidden = true;
  playerLyricsRomaji.hidden = true;
}

/** Plugin lyrics win; the server fallback only fills gaps. */
function pickLyrics(state) {
  const plugin = state.lyrics || {};
  if (Array.isArray(plugin.lines) && plugin.lines.length > 0) return plugin;
  const key = lyricsTrackKey(state.track);
  if (fallbackLyrics && fallbackLyrics.key === key && fallbackLyrics.data) {
    return fallbackLyrics.data;
  }
  return plugin;
}

async function requestFallbackLyrics(state, force = false) {
  if (!config.externalLyrics) return;
  const track = state.track;
  if (!track || !track.title || !Array.isArray(track.artists) || track.artists.length === 0) {
    return;
  }
  const plugin = state.lyrics || {};
  if ((plugin.lines || []).length > 0) return;
  if (plugin.status !== "not_found") return;
  const key = lyricsTrackKey(track);
  if (!key || (!force && (lyricsBusy || lyricsRequestKey === key))) return;
  const previous = fallbackLyrics;
  const preferredSource =
    force && previous?.data?.source ? previous.data.source : config.lyricsSource;
  lyricsBusy = true;
  lyricsRequestKey = key;
  const request = (lyricsRequestSeq += 1);
  if (!force) {
    fallbackPending = true;
    renderLyrics(state.lyrics || {});
  }
  try {
    const query = new URLSearchParams({
      artist: track.artists[0],
      title: track.title,
      album: track.album || "",
      duration_ms: String(Number(track.duration_ms) || 0),
      source: preferredSource,
      match: String(lyricsMatchIndex),
    });
    const response = await api(`/api/lyrics?${query}`);
    if (!response.ok) return;
    const data = await response.json();
    if (
      request !== lyricsRequestSeq ||
      lyricsRequestKey !== key ||
      lyricsTrackKey(snapshot?.track) !== key
    ) {
      return;
    }
    if (data.available) {
      fallbackLyrics = { key, data };
      lyricsMatchIndex = Number(data.match) || 0;
      renderLyrics(data);
      renderPlayer({ state: { ...state, lyrics: data }, player: playerData });
    } else if (force && previous?.key === key) {
      fallbackLyrics = previous;
      lyricsMatchIndex = Number(previous.data?.match) || 0;
      renderLyrics(previous.data);
    } else {
      fallbackLyrics = { key, data: null };
    }
  } catch {
    if (force && previous?.key === key) {
      fallbackLyrics = previous;
      lyricsMatchIndex = Number(previous.data?.match) || 0;
      renderLyrics(previous.data);
    }
  } finally {
    if (request === lyricsRequestSeq) {
      lyricsBusy = false;
      fallbackPending = false;
      if (!fallbackLyrics?.data && snapshot) {
        renderLyrics(pickLyrics(snapshot));
      }
    }
  }
}

const lyricsBaseKey = (lyrics, track) =>
  [
    lyricsTrackKey(track),
    lyrics?.source || "",
    lyrics?.match ?? "",
    (lyrics?.lines || []).length,
    (lyrics?.lines?.[0]?.text || "").slice(0, 40),
  ].join("|");

function syncTranslateButtons(lyrics) {
  const hasLines = (lyrics?.lines || []).length > 0;
  const active = Boolean(showTranslation && translatedLyrics);
  const label = active
    ? "Original"
    : TRANSLATE_LABELS[config.translateTarget] || "ES";
  for (const button of [lyricsTranslate, playerLyricsTranslate]) {
    button.hidden = !hasLines;
    button.disabled = translationBusy;
    button.textContent = translationBusy ? "…" : label;
    button.setAttribute("aria-pressed", String(active));
    button.title = active
      ? "Mostrar la letra original"
      : "Traducir la letra al idioma elegido en Ajustes";
    button.setAttribute(
      "aria-label",
      active ? "Mostrar la letra original" : "Traducir la letra",
    );
  }
}

function renderCurrentLyrics() {
  if (!snapshot) return;
  const base = pickLyrics(snapshot);
  const key = lyricsBaseKey(base, snapshot.track);
  if (showTranslation && translatedLyrics?.baseKey !== key) {
    showTranslation = false;
    translatedLyrics = null;
  }
  if (showRomanization && romanizedLyrics?.baseKey !== key) {
    showRomanization = false;
    romanizedLyrics = null;
  }
  const displayed = showTranslation && translatedLyrics
    ? translatedLyrics.data
    : showRomanization && romanizedLyrics
      ? romanizedLyrics.data
      : base;
  renderLyrics(displayed);
  renderPlayer({ state: { ...snapshot, lyrics: displayed }, player: playerData });
}

async function fetchTranslation(base, target) {
  if (!snapshot || !Array.isArray(base?.lines) || base.lines.length === 0) {
    return null;
  }
  const key = lyricsBaseKey(base, snapshot.track);
  const cacheKey = `${key}|${target}`;
  if (translationCache.has(cacheKey)) return translationCache.get(cacheKey);
  if (translationPending.has(cacheKey)) return translationPending.get(cacheKey);

  const pending = (async () => {
    try {
      const response = await api("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          target,
          lines: base.lines.map((line) => line.text || ""),
        }),
      });
      if (!response.ok) return null;
      const data = await response.json();
      if (!data.available || !Array.isArray(data.lines)) return null;
      const translated = base.lines.map((line, index) => {
        const { words, ...rest } = line;
        return { ...rest, text: data.lines[index] ?? line.text ?? "" };
      });
      const payload = { ...base, lines: translated, translated: true, target };
      translationCache.set(cacheKey, payload);
      return payload;
    } catch {
      return null;
    }
  })();
  translationPending.set(cacheKey, pending);
  try {
    return await pending;
  } finally {
    translationPending.delete(cacheKey);
  }
}

async function toggleTranslation() {
  if (!snapshot || translationBusy) return;
  if (showTranslation) {
    showTranslation = false;
    renderCurrentLyrics();
    return;
  }
  const base = pickLyrics(snapshot);
  const lines = Array.isArray(base.lines) ? base.lines : [];
  if (lines.length === 0) return;
  const target = config.translateTarget;
  const key = lyricsBaseKey(base, snapshot.track);
  showRomanization = false;
  romanizedLyrics = null;

  translationBusy = true;
  syncTranslateButtons(base);
  const payload = await fetchTranslation(base, target);
  if (payload) {
    translatedLyrics = { baseKey: key, data: payload };
    showTranslation = true;
  }
  translationBusy = false;
  renderCurrentLyrics();
}

function syncRomajiButtons(lyrics) {
  const hasLines = (lyrics?.lines || []).length > 0;
  const active = Boolean(showRomanization && romanizedLyrics);
  for (const button of [lyricsRomaji, playerLyricsRomaji]) {
    button.hidden = !hasLines;
    button.disabled = romanizationBusy;
    button.textContent = romanizationBusy ? "…" : active ? "Original" : "Romaji";
    button.setAttribute("aria-pressed", String(active));
    button.title = active
      ? "Mostrar la letra original"
      : "Transliterar la letra a caracteres latinos";
  }
}

async function fetchRomanization(base) {
  if (!snapshot || !Array.isArray(base?.lines) || base.lines.length === 0) {
    return null;
  }
  const key = lyricsBaseKey(base, snapshot.track);
  const cacheKey = `${key}|romaji`;
  if (romanizationCache.has(cacheKey)) return romanizationCache.get(cacheKey);
  if (romanizationPending.has(cacheKey)) return romanizationPending.get(cacheKey);
  const pending = (async () => {
    try {
      const response = await api("/api/transliterate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lines: base.lines.map((line) => line.text || "") }),
      });
      if (!response.ok) return null;
      const data = await response.json();
      if (!data.available || !Array.isArray(data.lines)) return null;
      const romanized = base.lines.map((line, index) => {
        const { words, ...rest } = line;
        return { ...rest, text: data.lines[index] ?? line.text ?? "" };
      });
      const payload = { ...base, lines: romanized, romanized: true };
      romanizationCache.set(cacheKey, payload);
      return payload;
    } catch {
      return null;
    }
  })();
  romanizationPending.set(cacheKey, pending);
  try {
    return await pending;
  } finally {
    romanizationPending.delete(cacheKey);
  }
}

async function toggleRomanization() {
  if (!snapshot || romanizationBusy) return;
  if (showRomanization) {
    showRomanization = false;
    renderCurrentLyrics();
    return;
  }
  const base = pickLyrics(snapshot);
  if (!Array.isArray(base.lines) || base.lines.length === 0) return;
  const key = lyricsBaseKey(base, snapshot.track);
  showTranslation = false;
  translatedLyrics = null;
  romanizationBusy = true;
  syncRomajiButtons(base);
  const payload = await fetchRomanization(base);
  if (payload) {
    romanizedLyrics = { baseKey: key, data: payload };
    showRomanization = true;
  }
  romanizationBusy = false;
  renderCurrentLyrics();
}

function bilingualKey() {
  const base = snapshot ? pickLyrics(snapshot) : { lines: [] };
  return `${lyricsBaseKey(base, snapshot?.track)}|${config.translateTarget}`;
}

function lyricsLookSynced(lyrics) {
  const lines = Array.isArray(lyrics?.lines) ? lyrics.lines : [];
  let timed = 0;
  let previous = -1;
  let ordered = true;
  for (const line of lines) {
    const at = Number(line.time_ms) || 0;
    if (at > 0) {
      timed += 1;
      if (at < previous) ordered = false;
      previous = at;
    }
  }
  return lyrics?.synced === true || (timed >= 2 && ordered);
}

function updateBilingualActive(base) {
  const rows = bilingualLines.querySelectorAll(".bilingual-row");
  let active = -1;
  if (lyricsLookSynced(base)) {
    const position = snapshot ? serverPosition(snapshot) + currentOffset() : 0;
    rows.forEach((row, index) => {
      if (Number(row.dataset.time) <= position) active = index;
    });
  }
  if (active === bilingualActive) return;
  bilingualActive = active;
  rows.forEach((row, index) => {
    row.classList.toggle("current", index === active);
  });
  if (active >= 0 && rows[active]) {
    const row = rows[active];
    bilingualLines.scrollTop =
      row.offsetTop - bilingualLines.clientHeight / 2 + row.clientHeight / 2;
  }
}

async function requestBilingualTranslation(base, cacheKey) {
  if (bilingualBusy || bilingualRequestKey === cacheKey) return;
  bilingualRequestKey = cacheKey;
  bilingualBusy = true;
  renderBilingual();
  const payload = await fetchTranslation(base, config.translateTarget);
  bilingualBusy = false;
  if (payload) {
    bilingualSignature = "";
  }
  renderBilingual();
}

function renderBilingual() {
  if (config.mode !== "bilingual" || !snapshot) return;
  const base = pickLyrics(snapshot);
  const lines = Array.isArray(base.lines) ? base.lines : [];
  const target = config.translateTarget;
  const key = lyricsBaseKey(base, snapshot.track);
  const cacheKey = `${key}|${target}`;
  const translated = translationCache.get(cacheKey) || null;

  bilingualSource.textContent =
    LYRICS_SOURCE_LABELS[base.source] || (lines.length ? "LETRA" : "—");
  bilingualTargetLabel.textContent = TRANSLATE_NAMES[target] || target.toUpperCase();
  bilingualTargetSelect.value = target;

  if (lines.length === 0) {
    bilingualStatus.textContent = snapshot.track
      ? "No hay letra disponible para esta canción."
      : "Abre Spotatui para empezar.";
    bilingualLines.textContent = "";
    bilingualSignature = "";
    bilingualActive = -1;
    return;
  }

  if (!translated && !bilingualBusy && bilingualRequestKey !== cacheKey) {
    requestBilingualTranslation(base, cacheKey);
  }

  const signature = [
    cacheKey,
    lines.length,
    translated ? translated.lines.length : 0,
    bilingualBusy ? "1" : "0",
  ].join("|");
  if (signature !== bilingualSignature) {
    bilingualSignature = signature;
    bilingualLines.textContent = "";
    const fragment = document.createDocumentFragment();
    lines.forEach((line, index) => {
      const row = document.createElement("div");
      row.className = "bilingual-row";
      row.dataset.time = String(Number(line.time_ms) || 0);

      const order = document.createElement("span");
      order.className = "bilingual-index";
      order.textContent = String(index + 1).padStart(2, "0");

      const original = document.createElement("p");
      original.className = "bilingual-original";
      original.textContent = line.text || "♪";

      const translatedLine = document.createElement("p");
      translatedLine.className = "bilingual-translated";
      translatedLine.textContent =
        translated?.lines?.[index]?.text ||
        (bilingualBusy ? "…" : "");

      row.append(order, original, translatedLine);
      fragment.append(row);
    });
    bilingualLines.append(fragment);
    bilingualActive = -1;
    if (!lyricsLookSynced(base)) bilingualLines.scrollTop = 0;
  }

  bilingualStatus.textContent = translated
    ? ""
    : bilingualBusy
      ? `Traduciendo al ${TRANSLATE_NAMES[target] || target.toUpperCase()}…`
      : bilingualRequestKey === cacheKey
        ? "No se pudo traducir. Pulsa Traducir para reintentar."
        : "";
  bilingualRetry.textContent = translated ? "Actualizar" : "Traducir";
  updateBilingualActive(base);
}

function syncFlowVideoButton() {
  flowVideoToggle.textContent = config.flowVideo ? "Vídeo" : "Sin vídeo";
  flowVideoToggle.setAttribute("aria-pressed", String(Boolean(config.flowVideo)));
  flowVideoToggle.title = config.flowVideo
    ? "Ocultar el vídeo de YouTube de fondo"
    : "Buscar un vídeo de YouTube de fondo (silenciado)";
  if (flowVideoPref) flowVideoPref.checked = Boolean(config.flowVideo);
}

function clearFlowVideo() {
  flowVideo.textContent = "";
  flowVideoState = "";
  flowVideoKey = "";
  flowCandidates = [];
  flowCandidateIndex = 0;
  flowFrameId = "";
}

function loadFlowFrame(candidate) {
  if (!candidate?.embed_url) return;
  const existing = flowVideo.querySelector("iframe");
  if (existing) existing.remove();
  flowFrameCounter += 1;
  const frameId = `flow-frame-${flowFrameCounter}`;
  flowFrameId = frameId;
  const frame = document.createElement("iframe");
  const origin = encodeURIComponent(location.origin);
  frame.src = `${candidate.embed_url}&enablejsapi=1&origin=${origin}`;
  frame.title = `Vídeo de YouTube para ${snapshot?.track?.title || "la canción"}`;
  frame.allow = "autoplay; encrypted-media; picture-in-picture";
  frame.referrerPolicy = "strict-origin-when-cross-origin";
  frame.tabIndex = -1;
  frame.setAttribute("aria-hidden", "true");
  frame.addEventListener("load", () => {
    if (flowFrameId !== frameId) return;
    const target = frame.contentWindow;
    target?.postMessage(
      JSON.stringify({ event: "listening", id: frameId, channel: "widget" }),
      "*",
    );
    target?.postMessage(
      JSON.stringify({
        event: "command",
        func: "addEventListener",
        args: ["onReady", "onError", "onStateChange"],
        id: frameId,
        channel: "widget",
      }),
      "*",
    );
  });
  flowVideo.append(frame);
  flowVideoState = "loading";
  window.setTimeout(() => {
    if (flowFrameId === frameId && flowVideoState === "loading") {
      flowVideoState = "ready";
      renderFlow();
    }
  }, 4500);
}

function showFlowPoster(candidate) {
  if (!candidate?.thumbnail_url) return;
  let poster = flowVideo.querySelector(".flow-poster");
  if (!poster) {
    poster = document.createElement("img");
    poster.className = "flow-poster";
    poster.alt = "";
    poster.referrerPolicy = "no-referrer";
    flowVideo.prepend(poster);
  }
  if (poster.getAttribute("src") !== candidate.thumbnail_url) {
    poster.src = candidate.thumbnail_url;
  }
}

async function ensureFlowVideo() {
  if (!snapshot?.track) {
    clearFlowVideo();
    return;
  }
  if (!config.flowVideo) {
    if (flowVideo.childElementCount) clearFlowVideo();
    flowVideoState = "off";
    return;
  }
  const track = snapshot.track;
  const key = lyricsTrackKey(track) || `${track.title || ""}|${track.album || ""}`;
  if (flowVideoKey === key) return;
  if (flowVideoBusy) return;
  flowVideoKey = key;
  flowVideoBusy = true;
  flowVideoState = "loading";
  flowVideo.textContent = "";
  const params = new URLSearchParams({
    title: track.title || "",
    artist: (track.artists || [])[0] || "",
  });
  try {
    const response = await api(`/api/video?${params.toString()}`);
    if (!response.ok) throw new Error("video lookup failed");
    const data = await response.json();
    if (flowVideoKey !== key) return;
    if (data.available && data.video?.embed_url) {
      flowCandidates = Array.isArray(data.video.candidates)
        ? data.video.candidates.filter((item) => item?.embed_url)
        : [data.video];
      if (flowCandidates.length === 0) flowCandidates = [data.video];
      flowCandidateIndex = 0;
      showFlowPoster(flowCandidates[0]);
      loadFlowFrame(flowCandidates[0]);
    } else {
      flowVideoState = "none";
    }
  } catch {
    if (flowVideoKey === key) flowVideoState = "none";
  } finally {
    if (flowVideoKey === key) flowVideoBusy = false;
  }
}

async function requestFlowTranslation(base, cacheKey) {
  if (flowTranslationBusy || flowTranslationKey === cacheKey) return;
  flowTranslationKey = cacheKey;
  flowTranslationBusy = true;
  renderFlow();
  const payload = await fetchTranslation(base, config.translateTarget);
  flowTranslationBusy = false;
  if (payload) flowSignature = "";
  renderFlow();
}

function updateFlowActive(base) {
  if (config.mode !== "flow") return;
  let active = -1;
  if (lyricsLookSynced(base)) {
    const position = snapshot ? serverPosition(snapshot) + currentOffset() : 0;
    for (let index = 0; index < flowRows.length; index += 1) {
      if (Number(flowRows[index].dataset.time) <= position) active = index;
      else break;
    }
  }
  if (active === flowActive) return;
  flowActive = active;
  flowRows.forEach((row, index) => {
    row.classList.toggle("current", index === active);
  });
  if (active >= 0 && flowRows[active]) {
    const row = flowRows[active];
    flowLines.scrollTo({
      top: Math.max(0, row.offsetTop - flowLines.clientHeight * 0.42),
      behavior: "smooth",
    });
  } else if (!lyricsLookSynced(base)) {
    flowLines.scrollTop = 0;
  }
}

function renderFlow() {
  if (config.mode !== "flow") return;
  const track = snapshot?.track;
  flowTitle.textContent = track?.title || "Sin reproducción";
  flowArtists.textContent =
    (track?.artists || []).join(" · ") || "Abre Spotatui para empezar";
  flowTarget.value = config.translateTarget;
  syncFlowVideoButton();

  const base = snapshot ? pickLyrics(snapshot) : { lines: [] };
  const lines = Array.isArray(base.lines) ? base.lines : [];
  if (lines.length === 0) {
    flowSignature = `empty|${lyricsTrackKey(track)}`;
    flowRows = [];
    flowActive = -1;
    flowLines.textContent = "";
    const empty = document.createElement("p");
    empty.className = "flow-empty";
    empty.textContent = snapshot?.track
      ? "No hay letra disponible para esta canción."
      : "Abre Spotatui para empezar.";
    flowLines.append(empty);
    flowStatus.textContent = config.flowVideo
      ? "Sin letra · sin vídeo"
      : "Sin letra";
    clearFlowVideo();
    return;
  }

  const target = config.translateTarget;
  const key = lyricsBaseKey(base, track);
  const cacheKey = `${key}|${target}`;
  const translated = translationCache.get(cacheKey) || null;

  if (!translated && !flowTranslationBusy && flowTranslationKey !== cacheKey) {
    requestFlowTranslation(base, cacheKey);
  }

  const signature = [
    cacheKey,
    lines.length,
    translated ? translated.lines.length : 0,
    flowTranslationBusy ? "1" : "0",
  ].join("|");
  if (signature !== flowSignature) {
    flowSignature = signature;
    flowLines.textContent = "";
    const fragment = document.createDocumentFragment();
    lines.forEach((line, index) => {
      const row = document.createElement("div");
      row.className = "flow-row";
      row.dataset.time = String(Number(line.time_ms) || 0);

      const original = document.createElement("p");
      original.className = "flow-original";
      original.textContent = line.text || "♪";

      const translation = document.createElement("p");
      translation.className = "flow-translated";
      translation.textContent =
        translated?.lines?.[index]?.text || (flowTranslationBusy ? "…" : "");

      row.append(original, translation);
      fragment.append(row);
    });
    flowLines.append(fragment);
    flowRows = [...flowLines.querySelectorAll(".flow-row")];
    flowActive = -1;
    if (!lyricsLookSynced(base)) flowLines.scrollTop = 0;
  }

  flowStatus.textContent = translated
    ? `Traducción al ${TRANSLATE_NAMES[target] || target.toUpperCase()}`
    : flowTranslationBusy
      ? `Traduciendo al ${TRANSLATE_NAMES[target] || target.toUpperCase()}…`
      : flowTranslationKey === cacheKey
        ? "No se pudo traducir · cambia de idioma para reintentar"
        : "";
  if (!config.flowVideo) {
    flowStatus.textContent += flowStatus.textContent ? " · vídeo desactivado" : "Vídeo desactivado";
    flowHint.textContent = "Vídeo desactivado · fondo de la portada";
  } else if (flowVideoState === "none") {
    flowStatus.textContent += flowStatus.textContent ? " · sin vídeo" : "Sin vídeo para esta canción";
    flowHint.textContent = "Vídeo no disponible · fondo de la carátula";
  } else if (flowVideoState === "ready") {
    flowStatus.textContent += flowStatus.textContent ? " · vídeo silenciado" : "Vídeo silenciado";
    flowHint.textContent = "Vídeo silenciado · la letra manda";
  } else {
    flowHint.textContent = "Buscando vídeo · la letra manda";
  }
  updateFlowActive(base);
  ensureFlowVideo();
}

function syncLyricsMatchButton(lyrics) {
  const matches = Array.isArray(lyrics?.matches) ? lyrics.matches : [];
  const buttons = [lyricsMatchButton, playerLyricsMatch, bilingualMatch];
  if (matches.length <= 1) {
    for (const button of buttons) button.hidden = true;
    return;
  }
  const index = Math.min(lyricsMatchIndex, matches.length - 1);
  const match = matches[index] || {};
  const label = `Coincidencia ${index + 1}/${matches.length}`;
  const title = [match.title, match.artists].filter(Boolean).join(" · ");
  for (const button of buttons) {
    button.hidden = false;
    button.textContent = label;
    button.title = title;
    button.setAttribute(
      "aria-label",
      `Cambiar a otra coincidencia. Actual: ${title || index + 1}`,
    );
  }
}

function renderLyrics(lyrics) {
  syncLyricsMatchButton(lyrics);
  syncTranslateButtons(lyrics);
  syncRomajiButtons(lyrics);
  const lines = Array.isArray(lyrics?.lines) ? lyrics.lines : [];
  const signature = `${trackKey}:${lyrics?.status}:${fallbackPending}:${JSON.stringify(lines)}`;
  if (signature === lyricSignature) return;
  lyricSignature = signature;
  lyricData = lines;
  let timedLines = 0;
  let orderedLines = true;
  let lastTime = -1;
  for (const line of lines) {
    const at = Number(line.time_ms) || 0;
    if (at > 0) {
      timedLines += 1;
      if (at < lastTime) orderedLines = false;
      lastTime = at;
    }
  }
  syncedLyrics =
    lyrics?.synced === true || (timedLines >= 2 && orderedLines);
  lyricsView.classList.toggle("plain", !syncedLyrics && lines.length > 0);
  activeIndex = -1;

  const source = lyrics?.source;
  const sourceLabel = LYRICS_SOURCE_LABELS[source] || "";
  const translatedSuffix = lyrics?.translated
    ? ` · ${String(lyrics.target || "").toUpperCase()}`
    : lyrics?.romanized
      ? " · ROMAJI"
      : "";
  lyricSource.textContent = sourceLabel
    ? `· ${sourceLabel}${translatedSuffix}`
    : "";
  lyricSource.title = lyrics?.url || "";

  if (lines.length === 0) {
    const message =
      lyrics?.status === "loading" || lyrics?.status === "not_started"
        ? "Buscando la letra en Spotatui…"
        : fallbackPending && trackKey
          ? "Buscando la letra en otras fuentes…"
          : trackKey
            ? "No hay letra disponible para esta canción"
            : "La letra aparecerá aquí";
    lyricMode.textContent = fallbackPending ? "BUSCANDO" : "";
    lyricsView.innerHTML = "";
    const note = document.createElement("p");
    note.className = "lyrics-message";
    note.textContent = message;
    lyricsView.append(note);
    return;
  }

  lyricMode.textContent = syncedLyrics
    ? "SINCRONIZADA"
    : timedLines > 0
      ? "TIEMPOS APROXIMADOS"
      : "SIN TIEMPOS";
  lyricsView.innerHTML = "";
  const list = document.createElement("ol");
  list.className = "lyric-lines";
  for (const line of lines) {
    const row = document.createElement("li");
    row.className = "lyric-line";
    row.dataset.time = String(Number(line.time_ms) || 0);
    const text = line.text || "♪";

    if (syncedLyrics && Array.isArray(line.words) && line.words.length > 1) {
      const words = document.createElement("span");
      words.className = "lyric-text";
      for (const word of line.words) {
        const span = document.createElement("span");
        span.className = "lyric-word";
        span.textContent = word.text || "";
        span.dataset.t = String(Number(word.time_ms) || 0);
        span.style.setProperty("--wfill", "0");
        words.append(span);
      }
      row.append(words);
    } else if (syncedLyrics) {
      const wrap = document.createElement("span");
      wrap.className = "lyric-text";
      const base = document.createElement("span");
      base.className = "lyric-base";
      base.textContent = text;
      const fill = document.createElement("span");
      fill.className = "lyric-fill";
      fill.textContent = text;
      fill.style.setProperty("--fill", "0");
      wrap.append(base, fill);
      row.append(wrap);
    } else {
      row.textContent = text;
    }
    list.append(row);
  }
  lyricsView.append(list);
  if (!syncedLyrics) {
    lyricsView.scrollTop = 0;
    window.requestAnimationFrame(() => {
      lyricsView.scrollTop = 0;
    });
  }
  updateLyricPosition(lastPosition, true);
}

function applyLyricWindow(rows, visible) {
  const before = Math.floor((visible - 1) / 2);
  const first = Math.max(0, activeIndex - before);
  const last = Math.min(rows.length, first + visible);
  const start = Math.max(0, Math.min(first, last - visible));
  rows.forEach((row, index) => {
    row.hidden = index < start || index >= last;
    row.classList.toggle("past", index < activeIndex);
    row.classList.toggle("future", index > activeIndex);
    row.classList.toggle("active", index === activeIndex);
  });
}

function updateLyricPosition(progressMs, force = false) {
  const rows = lyricsView.querySelectorAll(".lyric-line");
  if (rows.length === 0 || !syncedLyrics) return;
  const position = progressMs + currentOffset();
  let nextActive = -1;
  rows.forEach((row, index) => {
    if (Number(row.dataset.time) <= position) nextActive = index;
  });
  if (nextActive === activeIndex && !force) return;
  const advanced = activeIndex >= 0 && nextActive > activeIndex;
  activeIndex = nextActive;

  const list = lyricsView.querySelector(".lyric-lines");
  const fits = () => !list || list.offsetHeight <= lyricsView.clientHeight + 1;

  // Start from the configured count and drop lines until the block fits the
  // panel, so a smaller screen never clips the active line.
  let visible = config.lyricLines;
  applyLyricWindow(rows, visible);
  while (visible > 3 && !fits()) {
    visible -= 1;
    applyLyricWindow(rows, visible);
  }

  if (advanced) pulseAt = performance.now();
  const active = rows[activeIndex];
  if (active) {
    active.classList.remove("hit");
    void active.offsetWidth;
    active.classList.add("hit");
  }
  updateKaraoke(position);
}

/** Fills the active line up to the current position: per word when the source
 * tags syllables, otherwise across the whole line. */
function updateKaraoke(position) {
  if (!syncedLyrics || activeIndex < 0) return;
  const rows = lyricsView.querySelectorAll(".lyric-line");
  const row = rows[activeIndex];
  const data = lyricData[activeIndex];
  if (!row || !data) return;

  const start = Number(data.time_ms) || 0;
  const next = lyricData[activeIndex + 1];
  const lineEnd = next ? Number(next.time_ms) || start + 3500 : start + 3500;

  const words = row.querySelectorAll(".lyric-word");
  if (words.length > 0) {
    let current = -1;
    words.forEach((word, index) => {
      if (Number(word.dataset.t) <= position) current = index;
    });
    words.forEach((word, index) => {
      let fill = 0;
      if (index < current) {
        fill = 1;
      } else if (index === current) {
        const at = Number(word.dataset.t) || start;
        const nextAt = Number(words[index + 1]?.dataset.t) || lineEnd;
        fill = Math.min(
          1,
          Math.max(0, (position - at) / Math.max(120, nextAt - at)),
        );
      }
      word.style.setProperty("--wfill", fill.toFixed(3));
      word.classList.toggle("sung", fill >= 0.999);
    });
    return;
  }

  const fill = row.querySelector(".lyric-fill");
  if (fill) {
    const span = Math.max(300, lineEnd - start);
    const ratio = Math.min(1, Math.max(0, (position - start) / span));
    fill.style.setProperty("--fill", ratio.toFixed(3));
  }
}

/* ---------- Statistics mode ---------- */

const STATS_PERIODS = [
  ["7d", "7 días"],
  ["30d", "30 días"],
  ["month", "Mes"],
  ["year", "Año"],
  ["all", "Todo"],
];
let statsPeriod = "30d";
let graphPeriod = "30d";
let graphLoadedAt = 0;
let graphRelatedAt = 0;
let graphRelatedBusy = false;
let graphBusy = false;
let graphNodes = [];
let graphEdges = [];
let graphSelected = null;
let graphHover = null;
let graphTransform = { x: 0, y: 0, scale: 1 };
let graphWidth = 0;
let graphHeight = 0;
let graphDragging = null;
let graphPanning = null;
let graphPointerStart = null;
let graphMoved = false;
let uiFontFamily = "Inter, system-ui, sans-serif";
let uiFontSize = 16;
let graphColors = {
  artist: "#56e39a",
  album: "#9df4bd",
  track: "#c7d0d8",
  context: "#b493ff",
};
let statsLoadedAt = 0;
let statsBusy = false;

const formatDuration = (ms) => {
  const minutes = Math.round((Number(ms) || 0) / 60000);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  return `${hours} h ${minutes % 60} min`;
};

function syncStatsPeriods() {
  for (const button of statsPeriods.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === statsPeriod));
  }
}

function buildStatsPeriods() {
  for (const [id, label] of STATS_PERIODS) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.period = id;
    button.textContent = label;
    button.addEventListener("click", () => {
      statsPeriod = id;
      statsLoadedAt = 0;
      syncStatsPeriods();
      loadStats(true);
    });
    statsPeriods.append(button);
  }
  syncStatsPeriods();
}

function statsCard(label, value, hint) {
  const card = document.createElement("article");
  card.className = "stats-card";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = label;
  const big = document.createElement("strong");
  big.className = "stats-value";
  big.textContent = value;
  card.append(title, big);
  if (hint) {
    const sub = document.createElement("span");
    sub.className = "stats-hint";
    sub.textContent = hint;
    card.append(sub);
  }
  return card;
}

function attachThumb(row, url) {
  if (!url) {
    const placeholder = document.createElement("span");
    placeholder.className = "stats-thumb stats-thumb-empty";
    placeholder.textContent = "♪";
    row.append(placeholder);
    return;
  }
  const image = document.createElement("img");
  image.className = "stats-thumb";
  image.src = url;
  image.alt = "";
  image.loading = "lazy";
  image.referrerPolicy = "no-referrer";
  const swap = () => {
    const placeholder = document.createElement("span");
    placeholder.className = "stats-thumb stats-thumb-empty";
    placeholder.textContent = "♪";
    image.replaceWith(placeholder);
  };
  image.addEventListener("load", () => {
    if (image.naturalWidth <= 2) swap();
  });
  image.addEventListener("error", swap);
  row.append(image);
}

function statsListCard(label, items, format, artwork) {
  const card = document.createElement("article");
  card.className = "stats-card stats-list";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = label;
  card.append(title);
  if (!Array.isArray(items) || items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent = "Sin datos todavía";
    card.append(empty);
    return card;
  }
  const list = document.createElement("ol");
  for (const item of items) {
    const row = document.createElement("li");
    attachThumb(row, artwork ? artwork(item) : null);
    const text = document.createElement("span");
    text.className = "stats-item-text";
    const name = document.createElement("span");
    name.className = "stats-item-name";
    const artists = Array.isArray(item.artists) ? item.artists.join(" · ") : "";
    name.textContent = item.name + (artists ? ` · ${artists}` : "");
    name.title = item.reason || "";
    text.append(name);
    if (item.reason) {
      const reason = document.createElement("span");
      reason.className = "stats-item-reason";
      reason.textContent = item.reason;
      text.append(reason);
    }
    const value = document.createElement("span");
    value.className = "stats-item-value";
    value.textContent = format(item);
    row.append(text, value);
    list.append(row);
  }
  card.append(list);
  return card;
}

function statsHeatmapCard(heatmap) {
  const card = document.createElement("article");
  card.className = "stats-card stats-heatmap";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = "Calendario · último año";
  card.append(title);
  const days = Array.isArray(heatmap?.days) ? heatmap.days : [];
  if (days.length === 0) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent = "Sin días con escucha todavía";
    card.append(empty);
    return card;
  }
  const grid = document.createElement("div");
  grid.className = "stats-heatmap-grid";
  const first = new Date(`${days[0].date}T00:00:00`);
  for (let index = 0; index < first.getDay(); index += 1) {
    const blank = document.createElement("span");
    blank.className = "stats-heatmap-blank";
    grid.append(blank);
  }
  const max = Math.max(1, Number(heatmap.max_ms) || 1);
  for (const day of days) {
    const level = day.ms > 0 ? Math.max(1, Math.min(4, Math.ceil((day.ms / max) * 4))) : 0;
    const cell = document.createElement("span");
    cell.className = "stats-heatmap-cell";
    cell.style.background =
      level === 0
        ? "rgb(255 255 255 / 5%)"
        : `color-mix(in srgb, var(--accent) ${12 + level * 18}%, transparent)`;
    cell.title = `${day.date} · ${formatDuration(day.ms)} · ${day.plays} escuchas`;
    cell.setAttribute("aria-label", cell.title);
    grid.append(cell);
  }
  card.append(grid);
  const legend = document.createElement("span");
  legend.className = "stats-heatmap-legend";
  legend.textContent = "Cada columna es una semana; más color = más tiempo";
  card.append(legend);
  return card;
}

function statsHoursCard(hours) {
  const card = document.createElement("article");
  card.className = "stats-card stats-hours";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = "Por hora";
  const chart = document.createElement("div");
  chart.className = "stats-bars";
  const values = Array.isArray(hours) && hours.length === 24 ? hours : new Array(24).fill(0);
  const max = Math.max(1, ...values);
  values.forEach((count, hour) => {
    const bar = document.createElement("span");
    bar.className = "stats-bar";
    bar.style.setProperty("--v", (count / max).toFixed(3));
    bar.title = `${hour}:00 · ${count}`;
    chart.append(bar);
  });
  card.append(title, chart);
  return card;
}

function renderStats(data) {
  statsGrid.textContent = "";
  const summary = data?.summary;
  if (!summary || !Number(summary.total_ms)) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent =
      "Aún no hay historial. Escucha algo en Spotatui y vuelve a esta pantalla.";
    statsGrid.append(empty);
    return;
  }
  statsGrid.append(
    statsCard("Tiempo escuchado", formatDuration(summary.total_ms)),
    statsCard(
      "Escuchas",
      String(summary.qualified_count ?? 0),
      `${summary.unique_tracks ?? 0} pistas únicas`,
    ),
    statsCard("Artistas", String(summary.unique_artists ?? 0)),
    statsCard(
      "Racha",
      `${summary.day_streak ?? 0} días`,
      `máximo ${summary.max_streak ?? 0}`,
    ),
    statsHeatmapCard(data?.heatmap),
    statsListCard(
      "Top artistas",
      (summary.top_artists || []).slice(0, 5),
      (item) => String(item.plays ?? 0),
      (item) => artUrl("artist", item.name),
    ),
    statsListCard(
      "Top pistas",
      (summary.top_tracks || []).slice(0, 5),
      (item) => String(item.plays ?? 0),
      (item) => artUrl("track", item.name, item.artists?.[0] || ""),
    ),
    statsListCard(
      "Top álbumes",
      (summary.top_albums || []).slice(0, 5),
      (item) => String(item.plays ?? 0),
      (item) => artUrl("album", item.name, item.artists?.[0] || ""),
    ),
    statsHoursCard(summary.hours),
    statsCard(
      "Tasa de salto",
      `${Math.round((Number(summary.skip_rate) || 0) * 100)}%`,
      "escuchas cortas",
    ),
  );
}

async function loadStats(force = false) {
  if (statsBusy) return;
  if (!force && Date.now() - statsLoadedAt < 15000) return;
  statsBusy = true;
  try {
    const response = await api(`/api/stats?period=${encodeURIComponent(statsPeriod)}`);
    if (!response.ok) {
      renderStats(null);
      return;
    }
    statsLoadedAt = Date.now();
    renderStats(await response.json());
  } catch {
    renderStats(null);
  } finally {
    statsBusy = false;
  }
}

/* ---------- Recap overlay ---------- */

const RECAP_PERIODS = new Set(["7d", "30d", "year", "all"]);

const recapPeriod = () => (RECAP_PERIODS.has(statsPeriod) ? statsPeriod : "year");

function recapStat(label, value, hint) {
  const box = document.createElement("div");
  box.className = "recap-stat";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = label;
  const big = document.createElement("strong");
  big.className = "recap-value";
  big.textContent = value;
  box.append(title, big);
  if (hint) {
    const sub = document.createElement("span");
    sub.className = "stats-hint";
    sub.textContent = hint;
    box.append(sub);
  }
  return box;
}

function recapTop(label, items) {
  const box = document.createElement("div");
  box.className = "recap-list";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = label;
  const list = document.createElement("ol");
  (items || []).slice(0, 5).forEach((item, index) => {
    const row = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = `${index + 1}. ${item.name}`;
    const value = document.createElement("span");
    value.className = "stats-item-value";
    value.textContent = String(item.plays ?? "");
    row.append(name, value);
    list.append(row);
  });
  box.append(title, list);
  return box;
}

function renderRecap(data, achievements) {
  recapBody.textContent = "";
  if (!data) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent = "Aún no hay suficientes datos para un recap.";
    recapBody.append(empty);
    return;
  }

  const year = data.generated_at ? new Date(data.generated_at).getFullYear() : null;
  const kicker = document.createElement("p");
  kicker.className = "recap-kicker";
  kicker.textContent = data.period === "year" && year ? `Tu ${year} en Spotatui` : "Tu música en Spotatui";
  recapBody.append(kicker);

  const hero = document.createElement("div");
  hero.className = "recap-hero";
  const total = document.createElement("strong");
  total.className = "recap-total";
  total.textContent = formatDuration(data.total_ms);
  const sub = document.createElement("span");
  sub.textContent = `${data.total_plays ?? 0} escuchas · ${data.unique_artists ?? 0} artistas · ${data.unique_albums ?? 0} álbumes`;
  hero.append(total, sub);
  recapBody.append(hero);

  const grid = document.createElement("div");
  grid.className = "recap-grid";
  grid.append(
    recapStat("Artistas nuevos", String(data.new_artists ?? 0)),
    recapStat(
      "Racha más larga",
      `${data.longest_streak?.days ?? 0} días`,
      data.longest_streak?.start ? `${data.longest_streak.start} → ${data.longest_streak.end}` : "",
    ),
    recapStat(
      "Día más activo",
      data.busiest_day ? data.busiest_day.date : "—",
      data.busiest_day ? `${data.busiest_day.plays} escuchas` : "",
    ),
    recapStat(
      "Hora favorita",
      data.busiest_hour ? `${data.busiest_hour.hour}:00` : "—",
      data.busiest_hour ? `${data.busiest_hour.plays} escuchas` : "",
    ),
  );
  recapBody.append(grid);

  const tops = document.createElement("div");
  tops.className = "recap-grid";
  tops.append(
    recapTop("Top artistas", data.top_artists),
    recapTop("Top pistas", data.top_tracks),
  );
  recapBody.append(tops);

  if (Array.isArray(data.on_this_day) && data.on_this_day.length > 0) {
    const box = document.createElement("div");
    box.className = "recap-list";
    const title = document.createElement("span");
    title.className = "stats-label";
    title.textContent = "En este día";
    const list = document.createElement("ul");
    for (const entry of data.on_this_day) {
      const row = document.createElement("li");
      row.textContent = `${entry.year}: ${(entry.tracks || []).slice(0, 3).join(" · ")}`;
      list.append(row);
    }
    box.append(title, list);
    recapBody.append(box);
  }

  if (Array.isArray(achievements) && achievements.length > 0) {
    const box = document.createElement("div");
    box.className = "recap-achievements";
    const title = document.createElement("span");
    title.className = "stats-label";
    title.textContent = "Logros";
    const chips = document.createElement("div");
    chips.className = "recap-badges";
    for (const achievement of achievements.slice(0, 14)) {
      const chip = document.createElement("span");
      chip.className = "recap-badge";
      chip.title = achievement.description || "";
      chip.textContent = achievement.title || achievement.id;
      chips.append(chip);
    }
    box.append(title, chips);
    recapBody.append(box);
  }
}

async function openRecap() {
  recapPanel.hidden = false;
  recapBody.textContent = "Calculando tu recap…";
  const period = recapPeriod();
  try {
    const [recapResponse, achievementsResponse] = await Promise.all([
      api(`/api/recap?period=${encodeURIComponent(period)}`),
      api("/api/achievements"),
    ]);
    const data = recapResponse.ok ? await recapResponse.json() : null;
    const achievements = achievementsResponse.ok
      ? (await achievementsResponse.json()).achievements
      : [];
    renderRecap(data, achievements);
  } catch {
    recapBody.textContent = "No se pudo cargar el recap.";
  }
}

function closeRecap() {
  recapPanel.hidden = true;
  $("#recap-open").focus();
}

async function downloadDiscover(format) {
  try {
    const response = await api(
      `/api/insights/export?period=${encodeURIComponent(discoverPeriod)}&format=${format}`,
    );
    if (!response.ok) return;
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `spotatui-descubrir-${discoverPeriod}.${format}`;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 2000);
  } catch {
    // The screen stays usable; exporting is optional.
  }
}

async function downloadRecap(format) {
  const period = recapPeriod();
  try {
    const response = await api(
      `/api/recap/export?period=${encodeURIComponent(period)}&format=${format}`,
    );
    if (!response.ok) return;
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `spotatui-recap-${period}.${format}`;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 2000);
  } catch {
    // The recap stays usable; the download is optional.
  }
}

/* ---------- Discover mode: local recommendations ---------- */

let discoverPeriod = "30d";
let discoverLoadedAt = 0;
let discoverBusy = false;
let relatedRequest = 0;

function syncDiscoverPeriods() {
  for (const button of discoverPeriods.querySelectorAll("button")) {
    button.setAttribute(
      "aria-pressed",
      String(button.dataset.period === discoverPeriod),
    );
  }
}

function buildDiscoverPeriods() {
  for (const [id, label] of STATS_PERIODS) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.period = id;
    button.textContent = label;
    button.addEventListener("click", () => {
      discoverPeriod = id;
      discoverLoadedAt = 0;
      syncDiscoverPeriods();
      loadDiscover(true);
    });
    discoverPeriods.append(button);
  }
  syncDiscoverPeriods();
}

function chipsCard(label, items, format) {
  const card = document.createElement("article");
  card.className = "stats-card stats-list";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = label;
  card.append(title);
  if (!Array.isArray(items) || items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent = "Sin datos todavía";
    card.append(empty);
    return card;
  }
  const chips = document.createElement("div");
  chips.className = "recap-badges";
  for (const item of items.slice(0, 8)) {
    const chip = document.createElement("span");
    chip.className = "recap-badge";
    chip.textContent = format(item);
    if (item.reason) chip.title = item.reason;
    chips.append(chip);
  }
  card.append(chips);
  return card;
}

function contextsCard(contexts) {
  const card = document.createElement("article");
  card.className = "stats-card stats-list";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = "Listas y álbumes · tiempo y última escucha";
  card.append(title);
  if (!Array.isArray(contexts) || contexts.length === 0) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent = "Sin datos todavía";
    card.append(empty);
    return card;
  }
  const list = document.createElement("ol");
  for (const context of contexts.slice(0, 8)) {
    const row = document.createElement("li");
    attachThumb(row, context.image_url || artUrl("album", context.label));
    const name = document.createElement("span");
    name.className = "stats-item-name";
    name.textContent = context.label;
    const value = document.createElement("span");
    value.className = "stats-item-value";
    const last = context.last_played ? context.last_played.slice(0, 10) : "—";
    value.textContent = `${context.plays}× · ${formatDuration(context.ms)} · ${last}`;
    row.append(name, value);
    list.append(row);
  }
  card.append(list);
  return card;
}

const tasteMaps = [];

function drawTasteMap(entry) {
  const { canvas, artists, together } = entry;
  const context = canvas.getContext("2d");
  if (!context) return;
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(240, Math.round(rect.width));
  const height = Math.max(140, Math.round(rect.height));
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);

  const accent = getComputedStyle(document.documentElement)
    .getPropertyValue("--accent")
    .trim() || "#56e39a";
  const nodes = [];
  const radius = Math.min(width, height) / 2 - 26;
  const list = artists.slice(0, 8);
  list.forEach((artist, index) => {
    const angle = (index / Math.max(1, list.length)) * Math.PI * 2 - Math.PI / 2;
    nodes.push({
      name: artist.name,
      plays: artist.plays,
      x: width / 2 + Math.cos(angle) * radius,
      y: height / 2 + Math.sin(angle) * radius,
    });
  });
  const byName = new Map();
  for (const node of nodes) byName.set(node.name, node);

  context.lineWidth = 1;
  for (const pair of together) {
    const left = byName.get(pair.left);
    const right = byName.get(pair.right);
    if (!left || !right) continue;
    context.strokeStyle = accent;
    context.lineWidth = 1 + Math.min(2, pair.score * 0.15);
    context.globalAlpha = Math.min(0.7, 0.14 + pair.score * 0.08);
    context.beginPath();
    context.moveTo(left.x, left.y);
    context.lineTo(right.x, right.y);
    context.stroke();
  }

  context.globalAlpha = 1;
  for (const node of nodes) {
    const size = 4 + Math.min(9, (Number(node.plays) || 1) * 0.5);
    context.beginPath();
    context.arc(node.x, node.y, size, 0, Math.PI * 2);
    context.fillStyle = accent;
    context.globalAlpha = 0.35;
    context.fill();
    context.globalAlpha = 0.9;
    context.strokeStyle = accent;
    context.stroke();
    context.globalAlpha = 1;
    context.fillStyle = "#c7d0d8";
    context.font = `600 ${Math.max(9, uiFontSize * 0.62)}px ${uiFontFamily}`;
    context.textAlign = "center";
    const label = node.name.length > 18 ? `${node.name.slice(0, 17)}…` : node.name;
    context.fillText(label, node.x, node.y - size - 5);
  }
}

function tasteMapCard(artists, together) {
  const card = document.createElement("article");
  card.className = "stats-card stats-map";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = "Mapa de gustos";
  const canvas = document.createElement("canvas");
  canvas.className = "taste-map";
  card.append(title, canvas);
  if (artists.length > 0) {
    const entry = { canvas, artists, together };
    tasteMaps.push(entry);
    requestAnimationFrame(() => drawTasteMap(entry));
    if (typeof ResizeObserver === "function") {
      const observer = new ResizeObserver(() => drawTasteMap(entry));
      observer.observe(canvas);
    }
  }
  return card;
}

function redrawTasteMaps() {
  for (const entry of tasteMaps) drawTasteMap(entry);
}

function renderDiscover(data) {
  relatedRequest += 1;
  tasteMaps.length = 0;
  discoverGrid.textContent = "";
  if (!data || !data.overview) {
    const empty = document.createElement("p");
    empty.className = "stats-empty";
    empty.textContent =
      "Aún no hay historial suficiente. Escucha algo en Spotatui y vuelve.";
    discoverGrid.append(empty);
    return;
  }
  const overview = data.overview;
  const recs = data.recommendations || {};
  const completion = overview.completion || {};

  discoverGrid.append(
    statsCard("Artistas nuevos", String((recs.new_artists || []).length)),
    statsCard("Contextos", String(overview.context_total ?? 0)),
    statsCard(
      "Escucha completa",
      `${Math.round((completion.average || 0) * 100)}%`,
      `${Math.round((completion.finished_ratio || 0) * 100)}% terminadas`,
    ),
    statsCard("Fuentes", String((overview.sources || []).length)),
    tasteMapCard(overview.artists || [], recs.together || []),
    contextsCard(overview.contexts || []),
    statsListCard(
      recs.rediscover_window_days
        ? `Redescubre · sin sonar ${recs.rediscover_window_days} d`
        : "Redescubre",
      recs.rediscover || [],
      (item) => `${item.plays}×`,
      (item) => artUrl("track", item.name, item.artists?.[0] || ""),
    ),
    statsListCard(
      "Joyas ocultas",
      recs.deep_cuts || [],
      () => "1×",
      (item) => artUrl("track", item.name, item.artists?.[0] || ""),
    ),
    statsListCard(
      "Artistas nuevos",
      recs.new_artists || [],
      (item) => `${item.plays}×`,
      (item) => artUrl("artist", item.name),
    ),
    chipsCard(
      "Suelen sonar juntos",
      recs.together || [],
      (item) => `${item.left} + ${item.right}`,
    ),
    statsListCard(
      "Artistas y su álbum",
      (overview.artists || []).map((artist) => ({
        name: artist.top_album
          ? `${artist.name} · ${artist.top_album}`
          : artist.name,
        artist: artist.name,
        plays: artist.plays,
      })),
      (item) => `${item.plays}×`,
      (item) => artUrl("artist", item.artist || item.name),
    ),
    chipsCard(
      "Fuentes de reproducción",
      overview.sources || [],
      (item) => `${item.label} · ${item.plays}`,
    ),
  );
}

function relatedCard(items) {
  const card = document.createElement("article");
  card.className = "stats-card related-card";
  const title = document.createElement("span");
  title.className = "stats-label";
  title.textContent = "Artistas parecidos";
  card.append(title);

  const chips = document.createElement("div");
  chips.className = "related-chips";
  const seeds = [];
  for (const item of items.slice(0, 8)) {
    const chip = document.createElement("span");
    chip.className = "related-chip";
    chip.title = item.seed ? `Como ${item.seed}` : "";
    attachThumb(chip, item.image_url || artUrl("artist", item.name));
    const name = document.createElement("span");
    name.className = "related-chip-name";
    name.textContent = item.name;
    chip.append(name);
    chips.append(chip);
    if (item.seed && !seeds.includes(item.seed)) seeds.push(item.seed);
  }
  card.append(chips);

  if (seeds.length > 0) {
    const note = document.createElement("p");
    note.className = "related-note";
    note.textContent = `Basado en ${seeds.join(", ")}`;
    card.append(note);
  }
  return card;
}

async function loadRelated(period) {
  const request = ++relatedRequest;
  try {
    const response = await api(
      `/api/insights/related?period=${encodeURIComponent(period)}`,
    );
    if (!response.ok) return;
    const data = await response.json();
    if (request !== relatedRequest || period !== discoverPeriod) return;
    const items = Array.isArray(data.related) ? data.related : [];
    if (items.length === 0) return;
    for (const old of discoverGrid.querySelectorAll(".related-card")) old.remove();
    discoverGrid.prepend(relatedCard(items));
  } catch {
    // Related artists are optional; the rest of the screen stays usable.
  }
}

async function loadDiscover(force = false) {
  if (discoverBusy) return;
  if (!force && Date.now() - discoverLoadedAt < 15000) return;
  discoverBusy = true;
  try {
    const response = await api(
      `/api/insights?period=${encodeURIComponent(discoverPeriod)}`,
    );
    if (!response.ok) {
      renderDiscover(null);
      return;
    }
    discoverLoadedAt = Date.now();
    renderDiscover(await response.json());
    loadRelated(discoverPeriod);
  } catch {
    renderDiscover(null);
  } finally {
    discoverBusy = false;
  }
}

/* ---------- Spotify history import ---------- */

let importSession = null;
let importBusy = false;

function resetImport() {
  importSession = null;
  importBusy = false;
  importFiles.value = "";
  importPreview.hidden = true;
  importGrid.textContent = "";
  importStatus.textContent = "";
  importCommit.disabled = false;
  importCommit.textContent = "Importar";
}

function openImport() {
  resetImport();
  importPanel.hidden = false;
  importFiles.focus();
}

async function cancelImportSession() {
  if (!importSession) return;
  const session = importSession;
  importSession = null;
  try {
    await api("/api/import/cancel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session }),
    });
  } catch {
    // A stale temporary folder is cleaned up by the server later.
  }
}

function closeImport(cancel = false) {
  if (cancel) cancelImportSession();
  importPanel.hidden = true;
  resetImport();
  $("#import-open")?.focus();
}

function importCard(label, value) {
  const card = document.createElement("div");
  card.className = "import-card-item";
  const name = document.createElement("span");
  name.textContent = label;
  const amount = document.createElement("strong");
  amount.textContent = value;
  card.append(name, amount);
  return card;
}

function renderImportPreview(data) {
  importGrid.textContent = "";
  importGrid.append(
    importCard("Escuchas", String(data.total ?? 0)),
    importCard("Nuevas", String(data.importable ?? 0)),
    importCard("Duplicadas", String(data.duplicates ?? 0)),
    importCard("Música", String(data.music ?? 0)),
    importCard("Episodios", String(data.episodes ?? 0)),
    importCard("Tiempo", formatDuration(data.total_ms)),
  );
  const first = data.first ? data.first.slice(0, 10) : "—";
  const last = data.last ? data.last.slice(0, 10) : "—";
  importGrid.append(
    importCard("Desde", first),
    importCard("Hasta", last),
    importCard("Artistas", String(data.unique_artists ?? 0)),
  );
  importPreview.hidden = false;
  const importable = Number(data.importable) || 0;
  importCommit.disabled = importable === 0;
  importCommit.textContent = importable > 0 ? `Importar ${importable}` : "Nada nuevo";
  importStatus.textContent =
    importable > 0
      ? `${importable} escuchas nuevas listas para añadir al historial.`
      : "Todas las escuchas de estos archivos ya están en el historial.";
}

async function uploadImportFiles(files) {
  if (!files.length || importBusy) return;
  importBusy = true;
  importPreview.hidden = true;
  importStatus.textContent = "Subiendo archivos…";
  let session = null;
  try {
    for (let index = 0; index < files.length; index += 1) {
      const file = files[index];
      importStatus.textContent = `Subiendo ${index + 1}/${files.length}: ${file.name}`;
      const response = await fetch(
        `/api/import/upload${session ? `?session=${session}` : ""}`,
        {
          method: "POST",
          headers: {
            "X-Visualizer-Token": TOKEN,
            "X-File-Name": encodeURIComponent(file.name),
          },
          body: file,
        },
      );
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "No se pudo subir el archivo");
      }
      session = (await response.json()).session;
      importSession = session;
      if (importPanel.hidden) return;
    }
    importSession = session;
    importStatus.textContent = "Analizando el historial…";
    const response = await api(
      `/api/import/preview?session=${encodeURIComponent(session)}`,
    );
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || "No se pudo leer el historial");
    }
    if (importPanel.hidden) return;
    renderImportPreview(await response.json());
  } catch (error) {
    importStatus.textContent = error?.message || "Error al importar";
    if (session) {
      importSession = session;
      await cancelImportSession();
    }
  } finally {
    importBusy = false;
  }
}

async function commitImport() {
  if (!importSession || importBusy) return;
  importBusy = true;
  importCommit.disabled = true;
  importStatus.textContent = "Importando…";
  try {
    const response = await api("/api/import/commit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session: importSession }),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || "No se pudo importar");
    }
    const result = await response.json();
    importSession = null;
    importStatus.textContent = `Importadas ${result.imported} escuchas (${result.duplicates} duplicadas).`;
    loadStats(true);
    loadDiscover(true);
    window.setTimeout(() => closeImport(), 1600);
  } catch (error) {
    importStatus.textContent = error?.message || "Error al importar";
    importCommit.disabled = false;
  } finally {
    importBusy = false;
  }
}

$("#import-open").addEventListener("click", openImport);
$("#import-close").addEventListener("click", () => closeImport(true));
importCancel.addEventListener("click", () => closeImport(true));
importCommit.addEventListener("click", commitImport);
importPanel.addEventListener("click", (event) => {
  if (event.target === importPanel) closeImport(true);
});
importFiles.addEventListener("change", () => {
  const files = [...importFiles.files];
  if (files.length) uploadImportFiles(files);
});
const importDrop = $(".import-drop");
importDrop?.addEventListener("dragover", (event) => {
  event.preventDefault();
  importDrop.classList.add("dragging");
});
importDrop?.addEventListener("dragleave", () => importDrop.classList.remove("dragging"));
importDrop?.addEventListener("drop", (event) => {
  event.preventDefault();
  importDrop.classList.remove("dragging");
  const files = [...(event.dataTransfer?.files || [])];
  if (files.length) uploadImportFiles(files);
});

/* ---------- Interactive music map ---------- */

const graphCtx = graphCanvas.getContext("2d");
let graphDpr = 1;

const graphTypeLabels = {
  artist: "Artista",
  album: "Álbum",
  track: "Pista",
  context: "Lista / contexto",
};

function graphHash(value) {
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function refreshGraphColors() {
  const styles = getComputedStyle(document.documentElement);
  const accent = styles.getPropertyValue("--accent").trim() || "#56e39a";
  const accent2 = styles.getPropertyValue("--accent-2").trim() || "#9df4bd";
  graphColors = {
    artist: accent,
    album: accent2,
    track: "#c7d0d8",
    context: hueShift(accent, 205, 82, 70),
  };
  for (const node of graphNodes) node.color = graphColors[node.type] || graphColors.track;
}

function syncGraphPeriods() {
  for (const button of graphPeriods.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === graphPeriod));
  }
}

function buildGraphPeriods() {
  for (const [id, label] of STATS_PERIODS) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.period = id;
    button.textContent = label;
    button.addEventListener("click", () => {
      graphPeriod = id;
      graphLoadedAt = 0;
      graphRelatedAt = 0;
      graphTransform = { x: 0, y: 0, scale: 1 };
      syncGraphPeriods();
      loadGraph(true);
    });
    graphPeriods.append(button);
  }
  syncGraphPeriods();
}

function resizeGraph() {
  if (!graphCanvas || !graphBody) return;
  const rect = graphBody.getBoundingClientRect();
  if (rect.width < 2 || rect.height < 2) return;
  graphDpr = Math.min(2, window.devicePixelRatio || 1);
  graphWidth = Math.round(rect.width);
  graphHeight = Math.round(rect.height);
  graphCanvas.width = Math.round(graphWidth * graphDpr);
  graphCanvas.height = Math.round(graphHeight * graphDpr);
  graphCtx.setTransform(graphDpr, 0, 0, graphDpr, 0, 0);
}

function graphNodeRadius(node) {
  const base = node.type === "artist" ? 7 : node.type === "context" ? 6 : 5;
  return Math.max(5, Math.min(18, base + Math.sqrt(Math.max(1, node.plays)) * 0.8));
}

function updateGraphSubtitle() {
  const labels = Object.fromEntries(STATS_PERIODS);
  const recommended = graphNodes.filter((node) => node.recommended).length;
  graphSubtitle.textContent =
    `${graphNodes.length} nodos · ${graphEdges.length} relaciones · ${labels[graphPeriod] || graphPeriod}` +
    (recommended ? ` · ${recommended} sugerencias` : "");
}

function graphNodeColors(node) {
  return graphColors[node.type] || graphColors.track;
}

function mergeGraphExtras(data) {
  if (!Array.isArray(data?.nodes) || data.nodes.length === 0) return;
  const existing = new Map(graphNodes.map((node) => [node.id, node]));
  const added = [];
  for (const node of data.nodes) {
    if (existing.has(node.id)) continue;
    const edge = (data.edges || []).find((item) => item.target === node.id);
    const anchor = edge ? existing.get(edge.source) : null;
    const angle = ((graphHash(node.id) % 360) * Math.PI) / 180;
    const distance = anchor ? 100 + (graphHash(node.id + "r") % 50) : 140;
    const item = {
      ...node,
      x: anchor ? anchor.x + Math.cos(angle) * distance : Math.cos(angle) * distance,
      y: anchor ? anchor.y + Math.sin(angle) * distance : Math.sin(angle) * distance,
      vx: 0,
      vy: 0,
      radius: graphNodeRadius(node),
      color: graphNodeColors(node),
    };
    existing.set(item.id, item);
    graphNodes.push(item);
    added.push(item);
  }
  for (const edge of data.edges || []) {
    const sourceNode = existing.get(edge.source);
    const targetNode = existing.get(edge.target);
    if (!sourceNode || !targetNode) continue;
    if (graphEdges.some((item) => item.source === edge.source && item.target === edge.target)) {
      continue;
    }
    graphEdges.push({ ...edge, sourceNode, targetNode });
  }
  if (added.length) {
    graphSelected = graphNodes.some((node) => node.id === graphSelected)
      ? graphSelected
      : null;
    updateGraphSubtitle();
    renderGraphDetail();
  }
}

async function loadGraphExtras() {
  if (graphRelatedBusy) return;
  if (graphRelatedAt && Date.now() - graphRelatedAt < 60000) return;
  graphRelatedBusy = true;
  try {
    const response = await api(
      `/api/graph/related?period=${encodeURIComponent(graphPeriod)}`,
    );
    if (!response.ok) return;
    const data = await response.json();
    if (data.available) mergeGraphExtras(data);
    graphRelatedAt = Date.now();
  } catch {
    // Offline: the local map stays exactly as it is.
  } finally {
    graphRelatedBusy = false;
  }
}

function setupGraph(data) {
  resizeGraph();
  const previous = new Map(graphNodes.map((node) => [node.id, node]));
  graphNodes = (data.nodes || []).map((node, index) => {
    const old = previous.get(node.id);
    const angle = ((graphHash(node.id) % 360) * Math.PI) / 180;
    const ring = Math.min(graphWidth, graphHeight) * (0.16 + (index % 5) * 0.025);
    return {
      ...node,
      x: old ? old.x : Math.cos(angle) * ring,
      y: old ? old.y : Math.sin(angle) * ring,
      vx: 0,
      vy: 0,
      radius: graphNodeRadius(node),
      color: graphColors[node.type] || graphColors.track,
    };
  });
  const byId = new Map(graphNodes.map((node) => [node.id, node]));
  graphEdges = (data.edges || [])
    .map((edge) => ({ ...edge, sourceNode: byId.get(edge.source), targetNode: byId.get(edge.target) }))
    .filter((edge) => edge.sourceNode && edge.targetNode);
  graphSelected = graphNodes.some((node) => node.id === graphSelected) ? graphSelected : null;
  graphHover = null;
  updateGraphSubtitle();
  renderGraphDetail();
}

async function loadGraph(force = false) {
  if (graphBusy) return;
  if (!force && Date.now() - graphLoadedAt < 15000) return;
  graphBusy = true;
  try {
    const response = await api(`/api/graph?period=${encodeURIComponent(graphPeriod)}`);
    if (!response.ok) {
      graphSubtitle.textContent = "No se pudo cargar el mapa";
      return;
    }
    graphLoadedAt = Date.now();
    setupGraph(await response.json());
    loadGraphExtras();
  } catch {
    graphSubtitle.textContent = "No se pudo cargar el mapa";
  } finally {
    graphBusy = false;
  }
}

function graphToWorld(clientX, clientY) {
  const rect = graphCanvas.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  return {
    x: (x - graphWidth / 2 - graphTransform.x) / graphTransform.scale,
    y: (y - graphHeight / 2 - graphTransform.y) / graphTransform.scale,
    screenX: x,
    screenY: y,
  };
}

function graphNodeAt(position) {
  for (let index = graphNodes.length - 1; index >= 0; index -= 1) {
    const node = graphNodes[index];
    const dx = node.x - position.x;
    const dy = node.y - position.y;
    if (dx * dx + dy * dy <= (node.radius + 5) ** 2) return node;
  }
  return null;
}

function graphNeighbors(node) {
  if (!node) return [];
  const neighbors = [];
  for (const edge of graphEdges) {
    if (edge.source === node.id || edge.target === node.id) {
      const other = edge.source === node.id ? edge.targetNode : edge.sourceNode;
      if (!neighbors.some((item) => item.id === other.id)) neighbors.push(other);
    }
  }
  return neighbors.sort((a, b) => (b.plays || 0) - (a.plays || 0));
}

function graphImage(node) {
  if (!node) return "";
  if (node.image_url) return node.image_url;
  if (node.type === "artist") return artUrl("artist", node.label);
  if (node.type === "album") return artUrl("album", node.label, (node.artists || [])[0] || "");
  if (node.type === "track") return artUrl("track", node.label, (node.artists || [])[0] || "");
  return artUrl("album", node.label);
}

function renderGraphDetail() {
  graphDetail.textContent = "";
  const node = graphNodes.find((item) => item.id === graphSelected) || null;
  if (!node) {
    const note = document.createElement("p");
    note.className = "graph-detail-empty";
    note.textContent =
      "Selecciona un nodo para ver sus datos y relaciones. Arrastra para mover, rueda para acercar y arrastra el fondo para desplazarte.";
    graphDetail.append(note);
    const legend = document.createElement("div");
    legend.className = "graph-legend";
    for (const [type, label] of [
      ["artist", "Artistas"],
      ["album", "Álbumes"],
      ["track", "Pistas"],
      ["context", "Listas"],
    ]) {
      const item = document.createElement("span");
      const dot = document.createElement("i");
      dot.className = `graph-dot ${type}`;
      item.append(dot, document.createTextNode(label));
      legend.append(item);
    }
    graphDetail.append(legend);
    const recommended = graphNodes.filter((node) => node.recommended).slice(0, 8);
    if (recommended.length) {
      const recHeading = document.createElement("h4");
      recHeading.textContent = "Recomendaciones";
      graphDetail.append(recHeading);
      const recList = document.createElement("div");
      recList.className = "graph-neighbors";
      for (const item of recommended) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "graph-neighbor graph-neighbor-rec";
        button.textContent = `✦ ${item.label}`;
        button.title = item.reason || "Sugerencia del mapa";
        button.addEventListener("click", () => selectGraphNode(item));
        recList.append(button);
      }
      graphDetail.append(recList);
    }
    return;
  }

  const image = document.createElement("img");
  image.src = graphImage(node);
  image.alt = "";
  image.referrerPolicy = "no-referrer";
  image.addEventListener("error", () => image.remove());
  graphDetail.append(image);

  const title = document.createElement("h3");
  title.textContent = node.label;
  const sub = document.createElement("p");
  sub.className = "graph-detail-sub";
  sub.textContent = graphTypeLabels[node.type] || node.type;
  graphDetail.append(title, sub);
  if (node.recommended) {
    const badge = document.createElement("p");
    badge.className = "graph-recommended";
    badge.textContent = `✦ ${node.reason || "Sugerencia del mapa"}`;
    graphDetail.append(badge);
  }

  const facts = document.createElement("div");
  facts.className = "graph-detail-facts";
  const fact = (text) => {
    const span = document.createElement("span");
    span.className = "graph-detail-fact";
    span.textContent = text;
    facts.append(span);
  };
  fact(`${node.plays || 0} reproducciones`);
  if (node.ms) fact(formatDuration(node.ms));
  if (node.artists && node.artists.length) fact(node.artists.join(" · "));
  graphDetail.append(facts);

  const neighbors = graphNeighbors(node);
  const heading = document.createElement("h4");
  heading.textContent = `Relaciones (${neighbors.length})`;
  graphDetail.append(heading);
  if (neighbors.length === 0) {
    const note = document.createElement("p");
    note.className = "graph-detail-empty";
    note.textContent = "Sin relaciones visibles en este periodo.";
    graphDetail.append(note);
  } else {
    const list = document.createElement("div");
    list.className = "graph-neighbors";
    for (const neighbor of neighbors.slice(0, 12)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "graph-neighbor";
      button.textContent = `${neighbor.label} · ${graphTypeLabels[neighbor.type] || neighbor.type}`;
      button.title = `${neighbor.label} (${neighbor.plays || 0} reproducciones)`;
      button.addEventListener("click", () => selectGraphNode(neighbor));
      list.append(button);
    }
    graphDetail.append(list);
  }
}

function selectGraphNode(node) {
  graphSelected = node ? node.id : null;
  renderGraphDetail();
}

function graphStep(dt) {
  const step = Math.min(0.05, Math.max(0.001, dt)) * 60;
  for (let index = 0; index < graphNodes.length; index += 1) {
    const left = graphNodes[index];
    for (let otherIndex = index + 1; otherIndex < graphNodes.length; otherIndex += 1) {
      const right = graphNodes[otherIndex];
      const dx = right.x - left.x;
      const dy = right.y - left.y;
      const distance2 = dx * dx + dy * dy;
      if (distance2 < 1) continue;
      const distance = Math.sqrt(distance2);
      const force = Math.min(0.8, 1100 / distance2);
      const nx = (dx / distance) * force;
      const ny = (dy / distance) * force;
      left.vx -= nx;
      left.vy -= ny;
      right.vx += nx;
      right.vy += ny;
    }
  }
  for (const edge of graphEdges) {
    const left = edge.sourceNode;
    const right = edge.targetNode;
    const dx = right.x - left.x;
    const dy = right.y - left.y;
    const distance = Math.hypot(dx, dy) || 1;
    const target = 92;
    const force = ((distance - target) * 0.0045 * Math.min(2.5, 1 + edge.weight * 0.08)) / distance;
    const fx = dx * force;
    const fy = dy * force;
    left.vx += fx;
    left.vy += fy;
    right.vx -= fx;
    right.vy -= fy;
  }
  for (const node of graphNodes) {
    node.vx -= node.x * 0.0009 * step;
    node.vy -= node.y * 0.0009 * step;
    node.vx *= 0.9;
    node.vy *= 0.9;
    node.x += node.vx * step;
    node.y += node.vy * step;
    const limitX = Math.max(120, (graphWidth / graphTransform.scale) * 0.44);
    const limitY = Math.max(100, (graphHeight / graphTransform.scale) * 0.42);
    node.x = Math.max(-limitX, Math.min(limitX, node.x));
    node.y = Math.max(-limitY, Math.min(limitY, node.y));
  }
}

function graphDraw() {
  if (graphWidth < 2 || graphHeight < 2) return;
  const context = graphCtx;
  context.setTransform(graphDpr, 0, 0, graphDpr, 0, 0);
  context.clearRect(0, 0, graphWidth, graphHeight);
  context.save();
  context.translate(graphWidth / 2 + graphTransform.x, graphHeight / 2 + graphTransform.y);
  context.scale(graphTransform.scale, graphTransform.scale);
  const scale = graphTransform.scale;
  const hoverNeighbors = graphHover
    ? new Set(graphNeighbors(graphHover).map((node) => node.id))
    : new Set();

  context.lineCap = "round";
  for (const edge of graphEdges) {
    const active = graphHover && (edge.source === graphHover.id || edge.target === graphHover.id);
    const base =
      edge.kind === "context" || edge.kind === "together"
        ? graphColors.artist
        : edge.kind === "album"
          ? graphColors.album
          : "#aab5bf";
    context.globalAlpha = active ? 0.6 : 0.16;
    context.strokeStyle = base;
    context.lineWidth = Math.max(0.6, Math.min(2.4, 0.7 + edge.weight * 0.08)) / scale;
    context.beginPath();
    context.moveTo(edge.sourceNode.x, edge.sourceNode.y);
    context.lineTo(edge.targetNode.x, edge.targetNode.y);
    context.stroke();
  }

  for (const node of graphNodes) {
    const selected = node.id === graphSelected;
    const hovered = node.id === graphHover?.id;
    const dim = graphHover && !hovered && !hoverNeighbors.has(node.id);
    context.globalAlpha = dim ? 0.4 : 1;
    context.fillStyle = node.color;
    context.beginPath();
    context.arc(node.x, node.y, node.radius, 0, Math.PI * 2);
    context.fill();
    context.globalAlpha = selected || hovered ? 1 : 0.75;
    context.strokeStyle = selected ? "#ffffff" : node.color;
    context.lineWidth = (selected ? 2.2 : 1.1) / scale;
    context.setLineDash(node.recommended ? [3 / scale, 3 / scale] : []);
    context.stroke();
    context.setLineDash([]);

    const showLabel =
      selected ||
      hovered ||
      node.type === "artist" ||
      (scale > 1.15 && (node.plays || 0) >= 8);
    if (scale > 0.58 && showLabel) {
      context.globalAlpha = dim ? 0.24 : 0.92;
      context.fillStyle = "#e7edf3";
      context.font = `600 ${(uiFontSize * 0.68) / scale}px ${uiFontFamily}`;
      context.textAlign = "center";
      const label = node.label.length > 20 ? `${node.label.slice(0, 19)}…` : node.label;
      context.fillText(label, node.x, node.y - node.radius - 5 / scale);
    }
  }
  context.globalAlpha = 1;
  context.restore();
}

function graphLoop(dt) {
  if (config.mode !== "graph" || graphPanel.hidden) return;
  if (graphNodes.length === 0) {
    graphDraw();
    return;
  }
  graphStep(dt);
  graphDraw();
}

graphCanvas.addEventListener("pointerdown", (event) => {
  const position = graphToWorld(event.clientX, event.clientY);
  const node = graphNodeAt(position);
  graphPointerStart = position;
  graphMoved = false;
  if (node) {
    graphDragging = node;
    selectGraphNode(node);
  } else {
    graphPanning = { ...graphTransform };
  }
  graphCanvas.setPointerCapture?.(event.pointerId);
});

graphCanvas.addEventListener("pointermove", (event) => {
  const position = graphToWorld(event.clientX, event.clientY);
  if (graphDragging) {
    graphDragging.x = position.x;
    graphDragging.y = position.y;
    graphDragging.vx = 0;
    graphDragging.vy = 0;
    graphMoved = true;
    return;
  }
  if (graphPanning) {
    graphTransform.x = graphPanning.x + (position.screenX - (graphPointerStart?.screenX || position.screenX));
    graphTransform.y = graphPanning.y + (position.screenY - (graphPointerStart?.screenY || position.screenY));
    graphMoved = true;
    return;
  }
  const node = graphNodeAt(position);
  graphHover = node;
  if (node) {
    graphTip.hidden = false;
    graphTip.textContent = `${node.recommended ? "✦ " : ""}${node.label} · ${node.reason || `${node.plays || 0} reproducciones`}`;
    graphTip.style.left = `${position.screenX + 12}px`;
    graphTip.style.top = `${position.screenY + 12}px`;
  } else {
    graphTip.hidden = true;
  }
});

function endGraphPointer(event) {
  if (!graphMoved && !graphDragging) {
    const node = graphNodeAt(graphToWorld(event.clientX, event.clientY));
    selectGraphNode(node);
  }
  graphDragging = null;
  graphPanning = null;
  graphPointerStart = null;
  graphCanvas.releasePointerCapture?.(event.pointerId);
}

graphCanvas.addEventListener("pointerup", endGraphPointer);
graphCanvas.addEventListener("pointerleave", () => {
  graphHover = null;
  graphTip.hidden = true;
});
graphCanvas.addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const position = graphToWorld(event.clientX, event.clientY);
    const previous = graphTransform.scale;
    const next = Math.min(3, Math.max(0.4, previous * (event.deltaY < 0 ? 1.12 : 0.89)));
    if (next === previous) return;
    const rect = graphCanvas.getBoundingClientRect();
    const screenX = event.clientX - rect.left;
    const screenY = event.clientY - rect.top;
    graphTransform.scale = next;
    graphTransform.x = screenX - graphWidth / 2 - position.x * next;
    graphTransform.y = screenY - graphHeight / 2 - position.y * next;
  },
  { passive: false },
);

/* ---------- Player: control the active device from the visualizer ---------- */

let playerSeen = "";
let playerDevicesSeen = "";
let playerDevicePending = "";
let playerDevicePendingAt = 0;
let playerLyricsSeen = "";
let playerTab = "album";
let playerModeActive = false;
let playerTabLocked = false;
let playerData = null;
let playerCoverUrl = null;
let playerRequestedAt = 0;
let playerSeeking = false;
let volumeDragging = false;

const formatClock = (ms) => {
  const total = Math.max(0, Math.round((Number(ms) || 0) / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
};

const songKey = (song) => {
  if (!song) return "";
  if (song.uri) return song.uri;
  return `${song.title || song.name || ""}|${(song.artists || []).join(",")}`;
};

const songTitle = (song) => song?.title || song?.name || "Sin título";
const songArtists = (song) => (song?.artists || []).join(" · ");

async function sendCommand(payload) {
  try {
    const response = await api("/api/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return response.ok;
  } catch {
    return false;
  }
}

function requestPlayer(force = false) {
  const now = Date.now();
  if (!force && now - playerRequestedAt < 8000) return;
  playerRequestedAt = now;
  playerListMeta.textContent = "Cargando…";
  sendCommand({ action: "refresh_player" });
}

function syncPlayerTabs() {
  playerTabAlbum.setAttribute("aria-selected", String(playerTab === "album"));
  playerTabQueue.setAttribute("aria-selected", String(playerTab === "queue"));
}

function playerEmpty(message) {
  const note = document.createElement("p");
  note.className = "player-empty";
  note.textContent = message;
  playerList.append(note);
}

function showPlayerCover(url) {
  if (url === playerCoverUrl) return;
  playerCoverUrl = url;
  const previous = playerCover.querySelector("img");
  if (previous) previous.remove();
  if (!url) {
    playerCoverFallback.hidden = false;
    return;
  }
  const image = document.createElement("img");
  image.alt = "";
  image.referrerPolicy = "no-referrer";
  image.addEventListener("load", () => {
    if (image.src === playerCover.querySelector("img")?.src) {
      playerCoverFallback.hidden = true;
    }
  });
  image.addEventListener("error", () => {
    image.remove();
    playerCoverFallback.hidden = false;
  });
  playerCoverFallback.hidden = true;
  playerCover.prepend(image);
  image.src = url;
}

function renderPlayerList() {
  playerList.textContent = "";
  const album = playerData?.album || null;
  const queue = playerData?.queue || null;
  const current = queue?.current || snapshot?.track || null;
  const currentKey = songKey(current);

  let rows = [];
  if (playerTab === "album") {
    rows = album?.tracks || [];
    if (rows.length === 0) {
      playerEmpty(
        album?.name
          ? "No tenemos la lista de este disco. Puede que no esté guardado en tu biblioteca de Spotatui."
          : "Abre Spotatui y pulsa «Actualizar cola» para cargar el disco actual.",
      );
      return;
    }
    playerListMeta.textContent = album.total_tracks
      ? `${album.name} · ${album.total_tracks} pistas`
      : album.name;
  } else {
    rows = queue?.items || [];
    if (rows.length === 0) {
      playerEmpty("La cola está vacía o Spotatui todavía no la ha cargado.");
      return;
    }
    playerListMeta.textContent = `${rows.length} en cola`;
  }

  rows.forEach((song, index) => {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "player-row";
    const key = songKey(song);
    const isCurrent = key !== "" && key === currentKey;
    row.setAttribute("aria-current", String(isCurrent));
    if (!song.uri || song.is_local) {
      row.classList.add("is-local");
      row.title = "Esta pista no se puede reproducir desde aquí";
    } else {
      row.title = `Reproducir ${songTitle(song)}`;
      row.addEventListener("click", () => {
        sendCommand({ action: "play_uri", uri: song.uri });
      });
    }

    const order = document.createElement("span");
    order.className = "player-index";
    order.textContent = String(
      playerTab === "album" && song.track_number ? song.track_number : index + 1,
    );
    row.append(order);
    attachThumb(row, song.image_url || artUrl("track", songTitle(song), song.artists?.[0] || ""));

    const text = document.createElement("span");
    text.className = "player-row-text";
    const name = document.createElement("span");
    name.className = "player-row-title";
    name.textContent = songTitle(song);
    const artists = document.createElement("span");
    artists.className = "player-row-artists";
    artists.textContent = songArtists(song) || (isCurrent ? "Sonando ahora" : "");
    text.append(name, artists);
    row.append(text);

    const length = document.createElement("span");
    length.className = "player-row-time";
    length.textContent = formatClock(song.duration_ms);
    row.append(length);
    playerList.append(row);
  });
}

function renderPlayerProgress(state) {
  const durationMs = Number(state.duration_ms) || Number(state.track?.duration_ms) || 0;
  const position = Math.min(durationMs || 0, serverPosition(state));
  if (!playerSeeking) {
    playerSeek.max = String(Math.max(1, durationMs));
    playerSeek.value = String(position);
    playerElapsed.textContent = formatClock(position);
  }
  playerDuration.textContent = formatClock(durationMs);
  playerSeek.disabled = durationMs <= 0;
  playerToggle.textContent = state.is_playing ? "⏸" : "▶";
  playerToggle.setAttribute(
    "aria-label",
    state.is_playing ? "Pausar" : "Reproducir",
  );
  if (!volumeDragging) {
    const volume = Number(state.volume_percent);
    if (Number.isFinite(volume)) {
      playerVolume.value = String(volume);
      playerVolumeOut.textContent = `${Math.round(volume)}%`;
    } else {
      playerVolumeOut.textContent = "—";
    }
  }
}

function renderPlayerLyrics(state) {
  if (!config.showLyrics) {
    playerLyrics.hidden = true;
    return;
  }
  playerLyrics.hidden = false;

  const lyrics = state.lyrics || {};
  const lines = Array.isArray(lyrics.lines) ? lyrics.lines : [];
  const synced = lyrics.synced === true;
  const source = lyrics.source;
  let timed = 0;
  let ordered = true;
  let previous = -1;
  for (const line of lines) {
    const at = Number(line.time_ms) || 0;
    if (at > 0) {
      timed += 1;
      if (at < previous) ordered = false;
      previous = at;
    }
  }
  const canHighlight = synced || (timed >= 2 && ordered);
  const sourceLabel = LYRICS_SOURCE_LABELS[source] || "";
  const translatedSuffix = lyrics.translated
    ? ` · ${String(lyrics.target || "").toUpperCase()}`
    : lyrics.romanized
      ? " · ROMAJI"
      : "";
  playerLyricsSource.textContent = sourceLabel
    ? `${sourceLabel}${translatedSuffix} · ${
        synced ? "SINCRONIZADA" : canHighlight ? "CON TIEMPOS" : "SIN TIEMPOS"
      }`
    : "";
  playerLyricsSource.title = lyrics.url || "";

  if (lines.length === 0) {
    const message = state.track
      ? lyrics.status === "loading" || lyrics.status === "not_started"
        ? "Buscando la letra en Spotatui…"
        : "No hay letra disponible para esta canción"
      : "La letra aparecerá aquí";
    const signature = `empty|${trackKey}|${message}`;
    if (signature === playerLyricsSeen) return;
    playerLyricsSeen = signature;
    playerLyricsLines.textContent = "";
    const note = document.createElement("p");
    note.className = "player-lyric-line empty";
    note.textContent = message;
    playerLyricsLines.append(note);
    return;
  }

  const position = serverPosition(state) + currentOffset();
  let active = -1;
  if (canHighlight) {
    active = 0;
    for (let index = 0; index < lines.length; index += 1) {
      if ((Number(lines[index].time_ms) || 0) <= position) active = index;
    }
  }
  const visible = window.innerHeight <= 560 ? 3 : 5;
  const start = Math.max(
    0,
    Math.min(lines.length - visible, active - Math.floor(visible / 2)),
  );
  const shown = lines.slice(start, start + visible);
  const signature = [
    trackKey,
    canHighlight ? "1" : "0",
    start,
    active,
    visible,
    shown.map((line) => line.text).join("|"),
  ].join("\0");
  if (signature === playerLyricsSeen) return;
  playerLyricsSeen = signature;

  playerLyricsLines.textContent = "";
  shown.forEach((line, index) => {
    const row = document.createElement("p");
    row.className = "player-lyric-line";
    if (start + index === active) row.classList.add("current");
    row.textContent = line.text || "♪";
    playerLyricsLines.append(row);
  });
}

function updatePlayerModes(state) {
  const shuffle = state.shuffle === true;
  playerShuffle.setAttribute("aria-pressed", String(shuffle));
  playerShuffle.setAttribute(
    "aria-label",
    shuffle ? "Desactivar aleatorio" : "Activar aleatorio",
  );
  const mode = ["off", "context", "track"].includes(state.repeat_mode)
    ? state.repeat_mode
    : "off";
  playerRepeat.dataset.mode = mode;
  playerRepeat.setAttribute("aria-pressed", String(mode !== "off"));
  playerRepeatLabel.textContent =
    mode === "context"
      ? "Repetir cola"
      : mode === "track"
        ? "Repetir pista"
        : "Repetir";
  playerRepeat.setAttribute(
    "aria-label",
    mode === "off"
      ? "Activar repetición de la cola"
      : mode === "context"
        ? "Repetir la pista actual"
        : "Desactivar repetición",
  );
}

function updatePlayerEngine() {
  const engine = engineInfo || {};
  const name = String(engine.engine || "").toLowerCase();
  if (name === "soloist") {
    const qualities = {
      normal: "NORMAL",
      high: "ALTA",
      very_high: "MUY ALTA",
      lossless: "LOSSLESS",
    };
    const quality = qualities[String(engine.quality || "").toLowerCase()] || "";
    playerEngine.textContent = quality ? `SOLOIST · ${quality}` : "SOLOIST";
    playerEngine.title =
      "Motor y calidad configurados en Spotatui; la calidad efectiva depende de la cuenta";
    playerEngine.hidden = false;
  } else if (name === "librespot") {
    playerEngine.textContent = "LIBRESPOT";
    playerEngine.title = "Motor nativo de Spotatui";
    playerEngine.hidden = false;
  } else {
    playerEngine.hidden = true;
  }
}

function renderPlayerDevices(activeDevice) {
  const devices = Array.isArray(playerData?.devices) ? playerData.devices : [];
  const activeId = String(activeDevice?.id || "");
  if (playerDevicePending) {
    const pending = devices.find(
      (device) => String(device.id || "") === playerDevicePending,
    );
    if (!pending || pending.is_active || Date.now() - playerDevicePendingAt > 8000) {
      playerDevicePending = "";
    }
  }
  if (document.activeElement === playerDeviceSelect) return;
  const signature = [
    activeId,
    playerDevicePending,
    ...devices.map((device) => `${device.id || ""}:${device.name}:${device.is_active ? 1 : 0}`),
  ].join("|");
  if (signature === playerDevicesSeen) return;
  playerDevicesSeen = signature;
  playerDeviceSelect.textContent = "";

  if (devices.length === 0) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "Sin dispositivos · actualiza";
    playerDeviceSelect.append(option);
    playerDeviceSelect.disabled = true;
    return;
  }

  const current = devices.find((device) => String(device.id || "") === activeId);
  if (!current && activeId && activeDevice?.name) {
    const option = document.createElement("option");
    option.value = activeId;
    option.textContent = `${activeDevice.name} · activo`;
    playerDeviceSelect.append(option);
  }
  for (const device of devices) {
    const id = String(device.id || "");
    const option = document.createElement("option");
    option.value = id;
    const kind = device.kind ? ` · ${device.kind}` : "";
    option.textContent = `${device.name}${device.is_active ? " · activo" : ""}${kind}`;
    option.disabled = !id;
    if ((activeId && id === activeId) || (!activeId && device.is_active)) {
      option.selected = true;
    }
    playerDeviceSelect.append(option);
  }
  if (playerDevicePending) {
    playerDeviceSelect.value = playerDevicePending;
    playerDeviceSelect.disabled = true;
  } else {
    playerDeviceSelect.disabled = false;
  }
}

function renderPlayer(data) {
  if (config.mode !== "player") return;
  const state = data?.state || {};
  const player = data?.player || playerData;
  playerData = player || null;
  const current = player?.queue?.current || state.track || null;
  const album = player?.album || null;
  const device = state.device;

  playerTitle.textContent = current ? songTitle(current) : "Sin reproducción";
  playerArtists.textContent = current
    ? songArtists(current)
    : "Abre Spotatui para controlar la música";
  const albumName = album?.name || current?.album || "";
  const albumYear = String(album?.release_date || "").slice(0, 4);
  playerAlbum.textContent = albumName
    ? `Disco: ${albumName}${albumYear ? ` · ${albumYear}` : ""}`
    : "";
  const pendingDeviceName = playerDevicePending
    ? playerData?.devices?.find(
        (item) => String(item.id || "") === playerDevicePending,
      )?.name
    : "";
  playerDeviceName.textContent = pendingDeviceName
    ? `CAMBIANDO A ${pendingDeviceName.toUpperCase()}`
    : device?.name
      ? `SONANDO EN ${device.name}`
      : "SONANDO";
  const pendingName = playerDevicePending
    ? playerData?.devices?.find(
        (item) => String(item.id || "") === playerDevicePending,
      )?.name
    : "";
  playerDevice.textContent = pendingName
    ? `Cambiando la reproducción a ${pendingName}…`
    : device?.name
      ? `Sonando en ${device.name}. Elige otro dispositivo para mover la reproducción.`
      : "Elige dónde suena la música; la cola y la letra se quedan aquí.";
  renderPlayerDevices(device);
  updatePlayerEngine();

  const cover =
    state.track?.cover_url ||
    current?.cover_url ||
    current?.image_url ||
    album?.image_url ||
    (current?.title ? artUrl("track", current.title, current.artists?.[0] || "") : null);
  showPlayerCover(cover || null);
  renderPlayerProgress(state);
  updatePlayerModes(state);
  renderPlayerLyrics(state);

  const signature = [
    player?.updated_at_ms || 0,
    songKey(current),
    album?.id || album?.name || "",
    (player?.queue?.items || []).length,
  ].join("|");
  if (signature !== playerSeen) {
    playerSeen = signature;
    if (!playerTabLocked) {
      playerTab = (album?.tracks || []).length > 0 ? "album" : "queue";
    }
    syncPlayerTabs();
    renderPlayerList();
  }

  const playerCurrent = player?.queue?.current;
  const trackMoved =
    current && playerCurrent && songKey(current) !== songKey(playerCurrent);
  const albumMoved =
    current?.album_id && album?.id && current.album_id !== album.id;
  if (
    (!player || trackMoved || albumMoved) &&
    Date.now() - playerRequestedAt > 8000
  ) {
    requestPlayer();
  }
}

function renderPlayerFromCache() {
  renderPlayer({ state: snapshot || {}, player: playerData });
}

playerTabAlbum.addEventListener("click", () => {
  playerTab = "album";
  playerTabLocked = true;
  syncPlayerTabs();
  renderPlayerList();
});
playerTabQueue.addEventListener("click", () => {
  playerTab = "queue";
  playerTabLocked = true;
  syncPlayerTabs();
  renderPlayerList();
});
$("#player-refresh").addEventListener("click", () => requestPlayer(true));
playerDeviceRefresh.addEventListener("click", () => {
  playerDevicesSeen = "";
  requestPlayer(true);
});
playerDeviceSelect.addEventListener("change", () => {
  const devices = Array.isArray(playerData?.devices) ? playerData.devices : [];
  const device = devices.find(
    (item) => String(item.id || "") === playerDeviceSelect.value,
  );
  if (!device?.id) return;
  playerDevicePending = device.id;
  playerDevicePendingAt = Date.now();
  playerDevicesSeen = "";
  playerDeviceSelect.disabled = true;
  playerDevice.textContent = `Cambiando la reproducción a ${device.name}…`;
  sendCommand({
    action: "transfer",
    device_id: device.id,
    device_name: device.name,
  });
  window.setTimeout(() => {
    playerDevicesSeen = "";
    requestPlayer(true);
  }, 1800);
});
playerToggle.addEventListener("click", () => {
  sendCommand({ action: snapshot?.is_playing ? "pause" : "play" });
});
$("#player-prev").addEventListener("click", () => sendCommand({ action: "previous" }));
$("#player-next").addEventListener("click", () => sendCommand({ action: "next" }));
playerShuffle.addEventListener("click", () => {
  sendCommand({ action: "shuffle", on: snapshot?.shuffle !== true });
});
playerRepeat.addEventListener("click", () => {
  const order = ["off", "context", "track"];
  const current = order.includes(snapshot?.repeat_mode)
    ? snapshot.repeat_mode
    : "off";
  const next = order[(order.indexOf(current) + 1) % order.length];
  sendCommand({ action: "repeat", mode: next });
});
playerSeek.addEventListener("pointerdown", () => {
  playerSeeking = true;
});
playerSeek.addEventListener("input", () => {
  playerSeeking = true;
  playerElapsed.textContent = formatClock(Number(playerSeek.value));
});
playerSeek.addEventListener("change", () => {
  playerSeeking = false;
  sendCommand({ action: "seek", position_ms: Number(playerSeek.value) });
});
playerVolume.addEventListener("pointerdown", () => {
  volumeDragging = true;
});
playerVolume.addEventListener("input", () => {
  playerVolumeOut.textContent = `${playerVolume.value}%`;
});
playerVolume.addEventListener("change", () => {
  volumeDragging = false;
  sendCommand({ action: "volume", percent: Number(playerVolume.value) });
});

/* ---------- Polling ---------- */

function serverPosition(state, nowMs = Date.now()) {
  if (!state) return 0;
  const base = Number(state.progress_ms) || 0;
  if (!state.is_playing) return base;
  const updated = Number(state.updated_at_ms) || nowMs;
  return base + Math.max(0, nowMs - updated);
}

function render(data) {
  const state = data.state || {};
  snapshot = state;
  if (state.updated_at_ms && state.updated_at_ms !== lastUpdateSeen) {
    lastUpdateSeen = state.updated_at_ms;
    if (lastPosition > 0) {
      const target = serverPosition(state);
      const shown = lastPosition + driftMs;
      driftMs = Math.max(-900, Math.min(900, shown - target));
    }
  }
  const online = Boolean(state.bridge_connected);
  app.classList.toggle("is-playing", Boolean(state.is_playing));
  connection.textContent = online ? "SPOTATUI EN DIRECTO" : "ABRE SPOTATUI";
  brandDot.classList.toggle("connected", online);
  showTrack(state.track);
  engineInfo = data.engine || engineInfo;
  const baseLyrics = pickLyrics(state);
  const baseKey = lyricsBaseKey(baseLyrics, state.track);
  if (showTranslation && translatedLyrics?.baseKey !== baseKey) {
    showTranslation = false;
    translatedLyrics = null;
  }
  if (showRomanization && romanizedLyrics?.baseKey !== baseKey) {
    showRomanization = false;
    romanizedLyrics = null;
  }
  const lyrics =
    showTranslation && translatedLyrics
      ? translatedLyrics.data
      : showRomanization && romanizedLyrics
        ? romanizedLyrics.data
        : baseLyrics;
  renderLyrics(lyrics);
  playerData = data.player || playerData;
  renderPlayer({ ...data, state: { ...state, lyrics } });
  if (!["stats", "discover", "graph"].includes(config.mode)) {
    requestFallbackLyrics(state);
  }
  if (config.mode === "bilingual") renderBilingual();
  if (config.mode === "flow") renderFlow();
}

async function poll() {
  if (pollBusy) return;
  pollBusy = true;
  try {
    const response = await api("/api/state", { cache: "no-store" });
    if (response.ok) render(await response.json());
  } catch {
    connection.textContent = "PUENTE LOCAL NO DISPONIBLE";
    brandDot.classList.remove("connected");
  } finally {
    pollBusy = false;
  }
}

/* ---------- Minimal: vinyl flow field ---------- */

const flowContext = minimalFlow?.getContext("2d") || null;
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const flowPaletteDefault = ["#56e39a", "#9df4bd", "#6bc7ff", "#ff7ad9", "#ffd166"];
let flowPalette = [...flowPaletteDefault];
let flowParticles = [];
let flowWidth = 0;
let flowHeight = 0;

function colourParts(value) {
  const match = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(value).trim());
  if (!match) return null;
  let hex = match[1];
  if (hex.length === 3) {
    hex = hex.split("").map((part) => part + part).join("");
  }
  const number = Number.parseInt(hex, 16);
  return {
    r: (number >> 16) & 255,
    g: (number >> 8) & 255,
    b: number & 255,
  };
}

function hueShift(value, degrees, saturation = 88, lightness = 62) {
  const rgb = colourParts(value);
  if (!rgb) return value;
  const r = rgb.r / 255;
  const g = rgb.g / 255;
  const b = rgb.b / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const delta = max - min;
  let hue = 0;
  if (delta !== 0) {
    if (max === r) hue = ((g - b) / delta) % 6;
    else if (max === g) hue = (b - r) / delta + 2;
    else hue = (r - g) / delta + 4;
    hue = (hue * 60 + 360) % 360;
  }
  return `hsl(${Math.round((hue + degrees + 360) % 360)} ${saturation}% ${lightness}%)`;
}

function refreshFlowPalette() {
  const styles = getComputedStyle(document.documentElement);
  const accent = styles.getPropertyValue("--accent").trim() || "#56e39a";
  const accent2 = styles.getPropertyValue("--accent-2").trim() || "#9df4bd";
  flowPalette = [
    hueShift(accent, 0),
    hueShift(accent, 72, 92, 60),
    hueShift(accent, 148, 90, 58),
    hueShift(accent, 216, 92, 60),
    hueShift(accent2, 302, 92, 66),
  ];
  flowParticles.forEach((particle, index) => {
    particle.colour = flowPalette[index % flowPalette.length];
  });
}

function resetFlowParticles() {
  const count = Math.round(
    Math.min(190, Math.max(80, (flowWidth * flowHeight) / 6500)),
  );
  flowParticles = Array.from({ length: count }, (_, index) => {
    const x = Math.random() * flowWidth;
    const y = Math.random() * flowHeight;
    return {
      x,
      y,
      px: x,
      py: y,
      speed: 0.3 + Math.random() * 1,
      width: 0.8 + Math.random() * 1.8,
      alpha: 0.22 + Math.random() * 0.34,
      colour: flowPalette[index % flowPalette.length],
    };
  });
}

function resizeMinimalFlow() {
  if (!minimalFlow || !flowContext) return;
  const rect = minimalFlow.getBoundingClientRect();
  if (rect.width < 2 || rect.height < 2) return;
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  flowWidth = Math.round(rect.width);
  flowHeight = Math.round(rect.height);
  minimalFlow.width = Math.round(flowWidth * ratio);
  minimalFlow.height = Math.round(flowHeight * ratio);
  flowContext.setTransform(ratio, 0, 0, ratio, 0, 0);
  flowContext.clearRect(0, 0, flowWidth, flowHeight);
  resetFlowParticles();
}

function drawMinimalFlow(now, dt) {
  if (!flowContext || reducedMotion) return;
  if (flowWidth < 2 || flowHeight < 2) {
    resizeMinimalFlow();
    if (flowWidth < 2) return;
  }
  const playing = Boolean(snapshot?.is_playing);
  const strength = config.effects ? config.intensity / 100 : 0.4;
  const speed = (playing ? 1 : 0.2) * (0.45 + strength * 0.9);
  const time = now / 1000;

  // Fade the trails without painting black over the CSS backdrop.
  flowContext.globalCompositeOperation = "destination-out";
  flowContext.fillStyle = "rgba(0,0,0,0.055)";
  flowContext.fillRect(0, 0, flowWidth, flowHeight);
  flowContext.globalCompositeOperation = "lighter";

  for (const particle of flowParticles) {
    const angle =
      Math.sin(particle.x * 0.006 + time * 0.33) +
      Math.cos(particle.y * 0.005 - time * 0.27) +
      Math.sin((particle.x + particle.y) * 0.0032 + time * 0.19);
    const heading = angle * Math.PI * 0.75;
    particle.px = particle.x;
    particle.py = particle.y;
    particle.x += Math.cos(heading) * particle.speed * speed * dt * 60;
    particle.y += Math.sin(heading) * particle.speed * speed * dt * 60;

    if (particle.x < -20) {
      particle.x = flowWidth + 20;
      particle.px = particle.x;
    } else if (particle.x > flowWidth + 20) {
      particle.x = -20;
      particle.px = particle.x;
    }
    if (particle.y < -20) {
      particle.y = flowHeight + 20;
      particle.py = particle.y;
    } else if (particle.y > flowHeight + 20) {
      particle.y = -20;
      particle.py = particle.y;
    }

    flowContext.globalAlpha = particle.alpha * (0.55 + strength * 0.45);
    flowContext.strokeStyle = particle.colour;
    flowContext.lineWidth = particle.width;
    flowContext.beginPath();
    flowContext.moveTo(particle.px, particle.py);
    flowContext.lineTo(particle.x, particle.y);
    flowContext.stroke();
  }
  flowContext.globalAlpha = 1;
  flowContext.globalCompositeOperation = "source-over";
}

let lastSpinDuration = 0;

/* ---------- Animation: colour, pulse and bars ---------- */

function animate(now) {
  const dt = Math.min(0.05, Math.max(0, (now - lastFrame) / 1000));
  lastFrame = now;

  const playing = Boolean(snapshot?.is_playing);
  const online = Boolean(snapshot?.bridge_connected);
  const strength = config.effects ? config.intensity / 100 : 0;
  const beat = config.tempo && analysis?.bpm > 0 ? analysis.bpm : 0;
  const beatInterval = beat ? 60_000 / beat : 0;

  // A detected tempo drives the pulse and the speed of the whole scene.
  if (beatInterval && playing && online) {
    if (!nextBeatAt || now > nextBeatAt + beatInterval * 2) nextBeatAt = now;
    if (now >= nextBeatAt) {
      pulseAt = now;
      nextBeatAt += beatInterval;
    }
  } else {
    nextBeatAt = 0;
  }

  if (config.mode === "graph") {
    graphLoop(dt);
  }

  if (config.mode === "flow" && snapshot) {
    updateFlowActive(pickLyrics(snapshot));
  }

  if (config.mode === "minimal") {
    drawMinimalFlow(now, dt);
    const spin = beat
      ? Math.round(Math.max(7, Math.min(20, 22 - beat * 0.07)) * 10) / 10
      : 16;
    if (spin !== lastSpinDuration) {
      lastSpinDuration = spin;
      app.style.setProperty("--spin-duration", `${spin}s`);
    }
  }

  const pulse = Math.exp(-(now - pulseAt) / 380);
  const tempoScale = beat
    ? Math.min(2.2, Math.max(0.6, beat / 110))
    : 1;
  const energyScale = analysis
    ? 0.8 + 0.45 * Math.min(1, Math.max(0, Number(analysis.energy) || 0.5))
    : 1;

  phase += dt * (0.5 + 1.1 * strength) * (playing ? 1 : 0.22) * tempoScale;

  const hueBase = seed % 360;
  for (let index = 0; index < BAR_COUNT; index += 1) {
    const x = index / (BAR_COUNT - 1);
    const arch = 0.45 + 0.55 * Math.sin(Math.PI * x) ** 0.8;
    const slow = 0.5 + 0.5 * Math.sin(phase * 2.1 + index * 0.33 + (hueBase % 17));
    const fast = 0.5 + 0.5 * Math.sin(phase * 5.3 + index * 1.37 + (hueBase % 29));
    let level = 0.18 + 0.72 * slow * (0.6 + 0.4 * fast);
    level *= arch;
    level = level * (0.55 + 0.45 * strength) * energyScale + pulse * 0.28 * arch;
    if (!playing || !online) level *= 0.14;
    levels[index] += (level - levels[index]) * Math.min(1, dt * 9);
    bars[index].style.setProperty("--level", levels[index].toFixed(3));
  }

  if (snapshot) {
    const wallNow = Date.now();
    const base = serverPosition(snapshot, wallNow);
    driftMs *= Math.exp(-dt / 0.35);
    const total = Number(snapshot.duration_ms) || 0;
    const position = Math.min(
      Math.max(0, base + driftMs),
      total || Infinity,
    );
    lastPosition = position;
    elapsed.textContent = formatTime(position);
    duration.textContent = formatTime(total);
    const ratio = total > 0 ? (position / total) * 100 : 0;
    progress.style.width = `${ratio}%`;
    progressGlow.style.width = `${ratio}%`;
    updateLyricPosition(position);
    updateKaraoke(position + currentOffset());
  }

  requestAnimationFrame(animate);
}

/* ---------- Modes and settings ---------- */

const formatOffset = (ms) => {
  const seconds = (Math.abs(ms) / 1000).toFixed(2);
  return ms === 0 ? "±0.00 s" : `${ms > 0 ? "+" : "−"}${seconds} s`;
};

/** Per-track corrections win over the global offset. */
function currentOffset() {
  if (trackKey && config.offsets && Number.isFinite(config.offsets[trackKey])) {
    return config.offsets[trackKey];
  }
  return config.offsetMs;
}

function setOffset(value) {
  const bounded = Math.min(2000, Math.max(-2000, Math.round(value)));
  if (trackKey) {
    config.offsets = config.offsets || {};
    config.offsets[trackKey] = bounded;
  } else {
    config.offsetMs = bounded;
  }
  saveConfig();
  applyConfig();
}

function syncOffsetUi() {
  const value = currentOffset();
  lyricOffset.value = String(value);
  lyricOffsetOut.textContent = formatOffset(value);
}

function applyConfig() {
  app.dataset.mode = config.mode;
  document.documentElement.classList.toggle("no-effects", !config.effects);
  modeSelect.value = config.mode;
  lyricLines.value = String(config.lyricLines);
  lyricLinesOut.textContent = `${config.lyricLines} líneas`;
  syncOffsetUi();
  intensityInput.value = String(config.intensity);
  intensityOut.textContent = `${config.intensity}%`;
  effectsInput.checked = config.effects;
  tempoInput.checked = config.tempo;
  showLyrics.checked = config.showLyrics;
  externalLyrics.checked = config.externalLyrics;
  lyricsSource.value = config.lyricsSource;
  lyricsSource.disabled = !config.externalLyrics;
  translateTarget.value = config.translateTarget;
  bilingualTargetSelect.value = config.translateTarget;
  fontFamily.value = config.fontFamily;
  fontScale.value = String(Math.round(config.fontScale * 100));
  fontScaleOut.textContent = `${Math.round(config.fontScale * 100)}%`;
  document.documentElement.style.setProperty(
    "--font-family",
    FONT_STACKS[config.fontFamily] || FONT_STACKS.inter,
  );
  document.documentElement.style.setProperty("--font-scale", String(config.fontScale));
  window.requestAnimationFrame(() => {
    const computed = getComputedStyle(document.documentElement);
    uiFontFamily = computed.fontFamily || uiFontFamily;
    uiFontSize = Number.parseFloat(computed.fontSize) || 16;
  });
  const inBilingual = config.mode === "bilingual";
  bilingualPanel.hidden = !inBilingual;
  if (inBilingual) renderBilingual();
  const inGraph = config.mode === "graph";
  graphPanel.hidden = !inGraph;
  if (inGraph) {
    window.requestAnimationFrame(() => {
      resizeGraph();
      loadGraph();
    });
  }
  const inFlow = config.mode === "flow";
  flowPanel.hidden = !inFlow;
  if (inFlow) {
    renderFlow();
  } else {
    clearFlowVideo();
  }
  lyricsPanel.hidden = !config.showLyrics;
  statsPanel.hidden = config.mode !== "stats";
  if (config.mode === "stats") loadStats();
  discoverPanel.hidden = config.mode !== "discover";
  if (config.mode === "discover") loadDiscover();
  if (config.mode === "minimal") {
    window.requestAnimationFrame(resizeMinimalFlow);
  }
  const inPlayer = config.mode === "player";
  playerPanel.hidden = !inPlayer;
  if (inPlayer && !playerModeActive) {
    playerTabLocked = false;
    syncPlayerTabs();
    renderPlayerFromCache();
    requestPlayer(true);
  }
  playerModeActive = inPlayer;
  for (const button of modeGrid.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.mode === config.mode));
  }
  updateLyricPosition(lastPosition, true);
}

function setMode(mode) {
  if (!MODES.some((entry) => entry.id === mode)) return;
  config.mode = mode;
  saveConfig();
  applyConfig();
}

function toggleLyrics() {
  config.showLyrics = !config.showLyrics;
  saveConfig();
  applyConfig();
}

for (const mode of MODES) {
  const option = document.createElement("option");
  option.value = mode.id;
  option.textContent = mode.label;
  modeSelect.append(option);

  const button = document.createElement("button");
  button.type = "button";
  button.dataset.mode = mode.id;
  button.className = "mode-button";
  button.innerHTML = `<strong>${mode.label}</strong><span>${mode.hint}</span>`;
  button.addEventListener("click", () => setMode(mode.id));
  modeGrid.append(button);
}

modeSelect.addEventListener("change", () => setMode(modeSelect.value));

lyricLines.addEventListener("input", () => {
  config.lyricLines = Number(lyricLines.value);
  saveConfig();
  applyConfig();
});

intensityInput.addEventListener("input", () => {
  config.intensity = Number(intensityInput.value);
  saveConfig();
  applyConfig();
});

lyricOffset.addEventListener("input", () => {
  setOffset(Number(lyricOffset.value));
});

effectsInput.addEventListener("change", () => {
  config.effects = effectsInput.checked;
  saveConfig();
  applyConfig();
});

tempoInput.addEventListener("change", () => {
  config.tempo = tempoInput.checked;
  saveConfig();
  applyConfig();
});

showLyrics.addEventListener("change", () => {
  config.showLyrics = showLyrics.checked;
  saveConfig();
  applyConfig();
});

function refreshLyricsSettings() {
  config.externalLyrics = externalLyrics.checked;
  config.lyricsSource = lyricsSource.value;
  saveConfig();
  applyConfig();
  clearLyricsFallback();
  if (!snapshot) return;
  if (config.externalLyrics) {
    requestFallbackLyrics(snapshot);
  } else {
    const lyrics = pickLyrics(snapshot);
    renderLyrics(lyrics);
    renderPlayer({ state: { ...snapshot, lyrics }, player: playerData });
  }
}

externalLyrics.addEventListener("change", refreshLyricsSettings);
lyricsSource.addEventListener("change", refreshLyricsSettings);
fontFamily.addEventListener("change", () => {
  config.fontFamily = fontFamily.value;
  saveConfig();
  applyConfig();
});
fontScale.addEventListener("input", () => {
  config.fontScale = Math.max(0.8, Math.min(1.4, Number(fontScale.value) / 100));
  fontScaleOut.textContent = `${fontScale.value}%`;
  document.documentElement.style.setProperty("--font-scale", String(config.fontScale));
  saveConfig();
});
translateTarget.addEventListener("change", () => {
  config.translateTarget = translateTarget.value;
  showTranslation = false;
  translatedLyrics = null;
  bilingualRequestKey = "";
  bilingualSignature = "";
  bilingualActive = -1;
  saveConfig();
  applyConfig();
  renderCurrentLyrics();
  if (config.mode === "bilingual") renderBilingual();
});

function cycleLyricsMatch() {
  const matches = fallbackLyrics?.data?.matches;
  if (!Array.isArray(matches) || matches.length < 2) return;
  lyricsMatchIndex = (lyricsMatchIndex + 1) % matches.length;
  showTranslation = false;
  translatedLyrics = null;
  showRomanization = false;
  romanizedLyrics = null;
  if (snapshot) requestFallbackLyrics(snapshot, true);
}

lyricsMatchButton.addEventListener("click", cycleLyricsMatch);
playerLyricsMatch.addEventListener("click", cycleLyricsMatch);
bilingualMatch.addEventListener("click", cycleLyricsMatch);
lyricsTranslate.addEventListener("click", toggleTranslation);
playerLyricsTranslate.addEventListener("click", toggleTranslation);
lyricsRomaji.addEventListener("click", toggleRomanization);
playerLyricsRomaji.addEventListener("click", toggleRomanization);
flowVideoToggle.addEventListener("click", () => {
  config.flowVideo = !config.flowVideo;
  saveConfig();
  clearFlowVideo();
  syncFlowVideoButton();
  renderFlow();
});
flowTarget.addEventListener("change", () => {
  config.translateTarget = flowTarget.value;
  translateTarget.value = flowTarget.value;
  bilingualTargetSelect.value = flowTarget.value;
  flowSignature = "";
  flowTranslationKey = "";
  saveConfig();
  renderFlow();
});
flowVideoPref?.addEventListener("change", () => {
  config.flowVideo = flowVideoPref.checked;
  saveConfig();
  clearFlowVideo();
  syncFlowVideoButton();
  if (config.mode === "flow") renderFlow();
});
window.addEventListener("message", (event) => {
  if (config.mode !== "flow") return;
  if (
    !event.origin.includes("youtube.com") &&
    !event.origin.includes("youtube-nocookie.com")
  ) {
    return;
  }
  let data = null;
  try {
    data = JSON.parse(event.data);
  } catch {
    return;
  }
  if (!data || data.id !== flowFrameId) return;
  if (data.event === "onReady") {
    flowVideoState = "ready";
    renderFlow();
    return;
  }
  if (data.event !== "onError") return;
  flowCandidateIndex += 1;
  if (flowCandidateIndex < flowCandidates.length) {
    flowVideoState = "loading";
    loadFlowFrame(flowCandidates[flowCandidateIndex]);
  } else {
    flowVideoState = "none";
    const frame = flowVideo.querySelector("iframe");
    if (frame) frame.remove();
    flowFrameId = "";
    renderFlow();
  }
});

bilingualTargetSelect.addEventListener("change", () => {
  config.translateTarget = bilingualTargetSelect.value;
  showTranslation = false;
  translatedLyrics = null;
  bilingualRequestKey = "";
  bilingualSignature = "";
  bilingualActive = -1;
  saveConfig();
  applyConfig();
  renderBilingual();
});

bilingualRetry.addEventListener("click", () => {
  if (!snapshot) return;
  translationCache.delete(bilingualKey());
  bilingualRequestKey = "";
  bilingualSignature = "";
  bilingualActive = -1;
  renderBilingual();
});

const openSettings = () => {
  settings.hidden = false;
  $("#settings-close").focus();
};
const closeSettings = () => {
  settings.hidden = true;
  $("#settings-open").focus();
};

$("#settings-open").addEventListener("click", openSettings);
$("#settings-close").addEventListener("click", closeSettings);
$("#recap-open").addEventListener("click", openRecap);
$("#recap-close").addEventListener("click", closeRecap);
$("#discover-html").addEventListener("click", () => downloadDiscover("html"));
$("#discover-json").addEventListener("click", () => downloadDiscover("json"));
$("#recap-html").addEventListener("click", () => downloadRecap("html"));
$("#recap-json").addEventListener("click", () => downloadRecap("json"));
recapPanel.addEventListener("click", (event) => {
  if (event.target === recapPanel) closeRecap();
});
$("#build").textContent = BUILD;
settings.addEventListener("click", (event) => {
  if (event.target === settings) closeSettings();
});

$("#fullscreen").addEventListener("click", async () => {
  try {
    if (!document.fullscreenElement) {
      await document.documentElement.requestFullscreen();
    } else {
      await document.exitFullscreen();
    }
  } catch {
    // F11 remains available if the browser disallows programmatic fullscreen.
  }
});

window.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "Escape" && !importPanel.hidden) {
    closeImport(true);
    return;
  }
  if (event.key === "Escape" && !settings.hidden) {
    closeSettings();
    return;
  }
  if (event.key === "Escape" && !recapPanel.hidden) {
    closeRecap();
    return;
  }
  if (event.key === "s" || event.key === "S") {
    if (settings.hidden) openSettings();
    return;
  }
  if (event.key === "l" || event.key === "L") {
    toggleLyrics();
    return;
  }
  if (event.key === "f" || event.key === "F") {
    $("#fullscreen").click();
    return;
  }
  if (event.key === "[" || event.key === "]") {
    const step = event.key === "[" ? -100 : 100;
    setOffset(currentOffset() + step);
    return;
  }
  if (event.key === "p" || event.key === "P") {
    setMode(config.mode === "player" ? "cover" : "player");
    return;
  }
  if (
    config.mode === "player" &&
    event.code === "Space" &&
    !["INPUT", "BUTTON", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)
  ) {
    event.preventDefault();
    sendCommand({ action: snapshot?.is_playing ? "pause" : "play" });
    return;
  }
  if (event.key === "0" && MODES[9]) {
    setMode(MODES[9].id);
    return;
  }
  if (event.key === "y" || event.key === "Y") {
    const flow = MODES.find((entry) => entry.id === "flow");
    if (flow) setMode(flow.id);
    return;
  }
  const index = Number(event.key) - 1;
  if (Number.isInteger(index) && MODES[index]) setMode(MODES[index].id);
});

applyConfig();
buildStatsPeriods();
buildDiscoverPeriods();
buildGraphPeriods();
loadServerConfig();
applyPalette(fallbackPalette("spotatui"));
refreshFlowPalette();
if (params.has("settings")) openSettings();
window.addEventListener("resize", () => {
  playerLyricsSeen = "";
  if (config.mode === "minimal") resizeMinimalFlow();
  if (config.mode === "graph") resizeGraph();
  updateLyricPosition(lastPosition, true);
});
window.setInterval(poll, 180);
window.setInterval(() => {
  if (config.mode === "stats") loadStats(true);
  if (config.mode === "discover") loadDiscover(true);
  if (config.mode === "graph") loadGraph(true);
}, 60000);
poll();
requestAnimationFrame(animate);
