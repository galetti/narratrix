(function () {
  "use strict";

  const ALLOWED_TAGS = new Set([
    "alert",
    "alarm",
    "success",
    "accent",
    "info",
    "cmd",
    "user",
    "char",
    "story",
    "yellow",
    "red",
    "blue",
    "header",
  ]);
  const READING_MODES = ["theme", "high-contrast", "sepia"];
  const READING_LABELS = {
    theme: "Ansicht: Theme",
    "high-contrast": "Ansicht: Kontrast",
    sepia: "Ansicht: Sepia",
  };
  const SVG_NS = "http://www.w3.org/2000/svg";
  const DIR_TO_DE = {
    north: "norden",
    south: "süden",
    east: "osten",
    west: "westen",
    northeast: "nordosten",
    northwest: "nordwesten",
    southeast: "südosten",
    southwest: "südwesten",
    up: "oben",
    down: "unten",
    out: "raus",
  };
  const STUB_DELTAS = {
    north: [0, -1],
    south: [0, 1],
    east: [1, 0],
    west: [-1, 0],
    northeast: [1, -1],
    northwest: [-1, -1],
    southeast: [1, 1],
    southwest: [-1, 1],
  };
  const STAGE_WIDTH = 256;
  const STAGE_HEIGHT = 192;
  const PORTRAIT_SIZE = 128;
  const SCENE_CACHE_LIMIT = 100;
  const AFFORDANCE_COLLAPSE_LIMIT = 12;
  const AUTOCOMPLETE_PREPS = new Set(["mit", "an", "auf", "in", "durch", "von", "zu"]);
  const COMPOSER_TEMPLATES = {
    explore: [
      { id: "use_with", label: "benutze … mit …", verb: "benutze", prep: "mit", slotCount: 2 },
      { id: "show_to", label: "zeige … an …", verb: "zeige", prep: "an", slotCount: 2 },
      { id: "give_to", label: "gib … an …", verb: "gib", prep: "an", slotCount: 2 },
      { id: "put_on", label: "lege … auf …", verb: "lege", prep: "auf", slotCount: 2 },
      { id: "listen_with", label: "lausche an … mit …", verb: "lausche an", prep: "mit", slotCount: 2 },
    ],
    dialogue: [
      { id: "dlg_show", label: "zeige …", verb: "zeige", prep: null, slotCount: 1 },
      { id: "dlg_give", label: "gib …", verb: "gib", prep: null, slotCount: 1 },
    ],
  };
  const DIR_VALUES = new Set(Object.keys(DIR_TO_DE).map(function (k) { return DIR_TO_DE[k].toLowerCase(); }));

  const state = {
    sessionId: null,
    payload: null,
    ws: null,
    wsConnected: false,
    reconnectTimer: null,
    reconnectDelayMs: 1000,
    history: [],
    historyIdx: 0,
    selectedMapLevel: null,
    readingMode: "theme",
    fontScale: 1,
    toastTimer: null,
    affordancesExpanded: false,
    composerMenuOpen: false,
    composer: null,
    tabCycle: null,
    llmModels: [],
    llmServerActive: false,
    sceneRenderSeq: 0,
    sceneImageCache: new Map(),
    sceneState: { roomUrl: null, portraitUrls: [] },
    forceScrollLogBottom: false,
    pendingScrollBottom: false,
    lastRenderedLogCount: 0,
  };

  const el = {
    chapterTitle: document.getElementById("chapterTitle"),
    moduleSelect: document.getElementById("moduleSelect"),
    undoBtn: document.getElementById("undoBtn"),
    restartBtn: document.getElementById("restartBtn"),
    saveLoadBtn: document.getElementById("saveLoadBtn"),
    inventoryBtn: document.getElementById("inventoryBtn"),
    invBadge: document.getElementById("invBadge"),
    notesBtn: document.getElementById("notesBtn"),
    notesBadge: document.getElementById("notesBadge"),
    layoutBtn: document.getElementById("layoutBtn"),
    affordancesBtn: document.getElementById("affordancesBtn"),
    llmToggleBtn: document.getElementById("llmToggleBtn"),
    llmModelSelect: document.getElementById("llmModelSelect"),
    readingModeBtn: document.getElementById("readingModeBtn"),
    fontDecBtn: document.getElementById("fontDecBtn"),
    fontIncBtn: document.getElementById("fontIncBtn"),
    quitBtn: document.getElementById("quitBtn"),
    connStatus: document.getElementById("connStatus"),
    hudRoom: document.getElementById("hudRoom"),
    hudTime: document.getElementById("hudTime"),
    hudWeather: document.getElementById("hudWeather"),
    hudElevation: document.getElementById("hudElevation"),
    hudStability: document.getElementById("hudStability"),
    hudQuest: document.getElementById("hudQuest"),
    hudNpcs: document.getElementById("hudNpcs"),
    hudExits: document.getElementById("hudExits"),
    mediaDeck: document.getElementById("mediaDeck"),
    sceneCard: document.getElementById("sceneCard"),
    dialogueBanner: document.getElementById("dialogueBanner"),
    sceneViewport: document.getElementById("sceneViewport"),
    sceneStage: document.getElementById("sceneStage"),
    sceneCanvas: document.getElementById("sceneCanvas"),
    darknessVeil: document.getElementById("darknessVeil"),
    minimapCard: document.getElementById("minimapCard"),
    minimapLevels: document.getElementById("minimapLevels"),
    minimapSvg: document.getElementById("minimapSvg"),
    minimapLegend: document.getElementById("minimapLegend"),
    gameOverBanner: document.getElementById("gameOverBanner"),
    gameOverUndoBtn: document.getElementById("gameOverUndoBtn"),
    gameOverRestartBtn: document.getElementById("gameOverRestartBtn"),
    parserMeta: document.getElementById("parserMeta"),
    questToggleBtn: document.getElementById("questToggleBtn"),
    copyLogBtn: document.getElementById("copyLogBtn"),
    storyLog: document.getElementById("storyLog"),
    recoveryBar: document.getElementById("recoveryBar"),
    composerBar: document.getElementById("composerBar"),
    affordancesBar: document.getElementById("affordancesBar"),
    commandForm: document.getElementById("commandForm"),
    inputModePill: document.getElementById("inputModePill"),
    commandInput: document.getElementById("commandInput"),
    busyBadge: document.getElementById("busyBadge"),
    cancelBusyBtn: document.getElementById("cancelBusyBtn"),
    sendBtn: document.getElementById("sendBtn"),
    inventoryDrawer: document.getElementById("inventoryDrawer"),
    closeInventoryBtn: document.getElementById("closeInventoryBtn"),
    inventoryTable: document.getElementById("inventoryTable"),
    inventoryHead: document.getElementById("inventoryHead"),
    inventoryBody: document.getElementById("inventoryBody"),
    inventoryEmpty: document.getElementById("inventoryEmpty"),
    notesDrawer: document.getElementById("notesDrawer"),
    closeNotesBtn: document.getElementById("closeNotesBtn"),
    notesQuestsList: document.getElementById("notesQuestsList"),
    notesQuestsEmpty: document.getElementById("notesQuestsEmpty"),
    notesLeadsList: document.getElementById("notesLeadsList"),
    notesLeadsEmpty: document.getElementById("notesLeadsEmpty"),
    saveModal: document.getElementById("saveModal"),
    closeSaveModalBtn: document.getElementById("closeSaveModalBtn"),
    saveForm: document.getElementById("saveForm"),
    saveSlotInput: document.getElementById("saveSlotInput"),
    saveList: document.getElementById("saveList"),
    shutdownOverlay: document.getElementById("shutdownOverlay"),
    toastRegion: document.getElementById("toastRegion"),
  };

  function showToast(message) {
    el.toastRegion.textContent = message;
    el.toastRegion.hidden = false;
    if (state.toastTimer) {
      window.clearTimeout(state.toastTimer);
    }
    state.toastTimer = window.setTimeout(function () {
      el.toastRegion.hidden = true;
    }, 2600);
  }

  function loadReadingPrefs() {
    try {
      const savedMode = window.localStorage.getItem("narratrix_reading_mode");
      if (savedMode && READING_MODES.includes(savedMode)) {
        state.readingMode = savedMode;
      }
      const savedScale = Number(window.localStorage.getItem("narratrix_font_scale"));
      if (Number.isFinite(savedScale) && savedScale >= 0.8 && savedScale <= 1.5) {
        state.fontScale = savedScale;
      }
    } catch (_err) {
      // Ignore storage access errors in restricted contexts.
    }
    applyReadingPrefs();
  }

  function applyReadingPrefs() {
    document.documentElement.setAttribute("data-reading-mode", state.readingMode);
    document.documentElement.style.setProperty("--font-scale", state.fontScale.toFixed(2));
    el.readingModeBtn.textContent = READING_LABELS[state.readingMode] || "Ansicht: Theme";
    try {
      window.localStorage.setItem("narratrix_reading_mode", state.readingMode);
      window.localStorage.setItem("narratrix_font_scale", state.fontScale.toFixed(2));
    } catch (_err) {
      // Ignore storage errors.
    }
  }

  function escapeRegex(str) {
    return String(str).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function appendEntityAwareText(text, target, entityMatcher) {
    if (!text) return;
    if (!entityMatcher || !entityMatcher.regex) {
      target.appendChild(document.createTextNode(text));
      return;
    }
    const re = new RegExp(entityMatcher.regex.source, "gi");
    let lastIndex = 0;
    let match = re.exec(text);
    while (match !== null) {
      if (match.index > lastIndex) {
        target.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const matchedText = match[0];
      const canonical = entityMatcher.canonicalByLower[matchedText.toLowerCase()] || matchedText;
      const isNpc = entityMatcher.npcSet.has(canonical.toLowerCase());
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "inline-entity";
      btn.textContent = matchedText;
      btn.title = state.composer
        ? "In aktiven Slot übernehmen"
        : (isNpc ? "Sprechen mit " : "Untersuchen: ") + canonical + " (Rechtsklick: einfügen)";
      btn.addEventListener("click", function () {
        if (state.composer) {
          fillComposerSlot(canonical);
        } else {
          sendCommand((isNpc ? "rede mit " : "schaue ") + canonical);
        }
      });
      btn.addEventListener("contextmenu", function (ev) {
        ev.preventDefault();
        insertSnippet(canonical);
      });
      target.appendChild(btn);
      lastIndex = match.index + matchedText.length;
      if (matchedText.length === 0) {
        re.lastIndex += 1;
      }
      match = re.exec(text);
    }
    if (lastIndex < text.length) {
      target.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function buildEntityMatcher(payload) {
    const snap = (payload && payload.snapshot) || {};
    const ac = (payload && payload.autocomplete) || {};
    const entities = Array.isArray(ac.entities) ? ac.entities : [];
    const npcs = Array.isArray(snap.present_npcs) ? snap.present_npcs : [];
    const npcSet = new Set(npcs.map(function (n) { return String(n || "").trim().toLowerCase(); }));

    const seen = new Set();
    const canonicalByLower = {};
    const names = [];
    entities.forEach(function (raw) {
      const clean = String(raw || "").trim();
      const low = clean.toLowerCase();
      if (clean.length < 3 || DIR_VALUES.has(low) || seen.has(low)) return;
      seen.add(low);
      canonicalByLower[low] = clean;
      names.push(clean);
    });
    if (names.length === 0) {
      return null;
    }
    names.sort(function (a, b) { return b.length - a.length; });
    const pattern = "(?<![\\p{L}\\p{N}_])(" + names.map(escapeRegex).join("|") + ")(?![\\p{L}\\p{N}_])";
    let regex = null;
    try {
      regex = new RegExp(pattern, "giu");
    } catch (_err) {
      return null;
    }
    return { regex: regex, canonicalByLower: canonicalByLower, npcSet: npcSet };
  }

  function renderRichText(rawText, container, entityMatcher) {
    const tokenRegex = /(<\/?[a-zA-Z0-9_]+>)/g;
    const parts = String(rawText || "").split(tokenRegex);
    const stack = [];

    for (let i = 0; i < parts.length; i += 1) {
      const part = parts[i];
      if (!part) continue;
      if (part.startsWith("<") && part.endsWith(">")) {
        const inner = part.slice(1, -1);
        if (inner.startsWith("/")) {
          const closing = inner.slice(1).toLowerCase();
          if (ALLOWED_TAGS.has(closing) && stack.length > 0) {
            stack.pop();
            continue;
          }
        } else {
          const opening = inner.toLowerCase();
          if (ALLOWED_TAGS.has(opening)) {
            stack.push(opening);
            continue;
          }
        }
      }
      const activeTag = stack.length > 0 ? stack[stack.length - 1] : null;
      if (activeTag) {
        const span = document.createElement("span");
        span.className = "rt-" + activeTag;
        appendEntityAwareText(part, span, entityMatcher);
        container.appendChild(span);
      } else {
        appendEntityAwareText(part, container, entityMatcher);
      }
    }
  }

  function stripRichTags(text) {
    return String(text || "").replace(/<\/?[a-zA-Z0-9_]+>/g, "");
  }

  function applyTheme(palette) {
    if (!palette) return;
    const root = document.documentElement;
    const mapping = {
      "--bg": palette.color_bg,
      "--panel": palette.color_panel,
      "--border": palette.color_ui_border,
      "--text": palette.color_text,
      "--text-dim": palette.color_text_dim,
      "--accent": palette.color_accent,
      "--accent-dim": palette.color_accent_dim,
      "--alert": palette.color_alert,
      "--input-color": palette.color_input,
      "--loading": palette.color_loading,
      "--user-echo": palette.color_user_echo,
      "--dialogue-border": palette.color_dialogue_border,
      "--info": palette.color_info,
      "--selection": palette.color_selection,
    };
    Object.keys(mapping).forEach(function (cssVar) {
      if (mapping[cssVar]) {
        root.style.setProperty(cssVar, mapping[cssVar]);
      }
    });
  }

  function setBusy(isBusy) {
    const busy = Boolean(isBusy);
    el.busyBadge.hidden = !busy;
    el.cancelBusyBtn.hidden = !busy;
    el.sendBtn.disabled = busy;
  }

  function setConnectionStatus(mode, label) {
    el.connStatus.className = "status-pill status-" + mode;
    el.connStatus.textContent = label;
  }

  async function apiJson(url, options) {
    const resp = await fetch(url, options);
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || ("HTTP " + resp.status));
    }
    return data;
  }

  function insertSnippet(snippet) {
    const clean = String(snippet || "").trim();
    if (!clean) return;
    const input = el.commandInput;
    const cur = input.value || "";
    const start = typeof input.selectionStart === "number" ? input.selectionStart : cur.length;
    const end = typeof input.selectionEnd === "number" ? input.selectionEnd : cur.length;
    const before = cur.slice(0, start);
    const after = cur.slice(end);
    const prefix = before && !before.endsWith(" ") ? " " : "";
    const suffix = !after || !after.startsWith(" ") ? " " : "";
    const inserted = prefix + clean + suffix;
    input.value = (before + inserted + after).slice(0, 1000);
    const nextPos = Math.min(input.value.length, start + inserted.length);
    input.focus();
    input.setSelectionRange(nextPos, nextPos);
  }

  function renderHud(payload) {
    const snap = payload.snapshot || {};
    el.chapterTitle.textContent = payload.chapter_title || "Narratrix 6.0";
    document.documentElement.setAttribute("data-ui-mode", payload.ui_mode || "classic");
    el.layoutBtn.textContent =
      payload.ui_mode === "cinematic" ? "Layout: Cinematic" : "Layout: Classic";
    el.affordancesBtn.setAttribute("aria-pressed", String(Boolean(payload.show_affordances)));
    el.questToggleBtn.setAttribute("aria-pressed", String(Boolean(payload.show_quest_hud)));

    el.hudRoom.textContent = snap.room_name || "Unbekannt";
    el.hudTime.textContent = snap.time_display || ("T+" + (snap.time || 0) + "m");
    el.hudWeather.textContent = snap.weather || "clear";

    const elev = Number(snap.elevation || 0);
    el.hudElevation.hidden = elev === 0;
    el.hudElevation.textContent = "Ebene " + elev;

    el.hudStability.hidden = !snap.show_stability;
    el.hudStability.textContent = "Stabilität " + Math.round(Number(snap.stability || 100)) + "%";

    const questInfo = snap.active_quest_info || "";
    el.hudQuest.hidden = !(payload.show_quest_hud && questInfo);
    el.hudQuest.textContent = questInfo ? "Ziel: " + questInfo : "";

    const npcs = Array.isArray(snap.present_npcs) ? snap.present_npcs : [];
    el.hudNpcs.textContent = npcs.length ? "Anwesend: " + npcs.join(", ") : "";

    const exits = Array.isArray(snap.exits) ? snap.exits : [];
    el.hudExits.textContent = exits.length ? "Ausgänge: " + exits.join(", ") : "";

    const caps = payload.capabilities || {};
    const llmOn = Boolean(caps.llm_enabled);
    const llmModel = String(caps.llm_model || "");
    el.llmToggleBtn.setAttribute("aria-pressed", String(llmOn));
    el.llmToggleBtn.textContent = llmOn ? "LLM: An" : "LLM: Aus";

    const showModelPicker = llmOn || state.llmModels.length > 0;
    el.llmModelSelect.hidden = !showModelPicker;
    if (showModelPicker) {
      const options = state.llmModels.slice();
      if (llmModel && !options.includes(llmModel)) {
        options.unshift(llmModel);
      }
      el.llmModelSelect.replaceChildren();
      options.forEach(function (m) {
        const opt = document.createElement("option");
        opt.value = m;
        opt.textContent = m;
        el.llmModelSelect.appendChild(opt);
      });
      if (llmModel) {
        el.llmModelSelect.value = llmModel;
      }
    }

    el.parserMeta.textContent =
      (caps.parser || "Parser") +
      (llmOn ? " • LLM" + (llmModel ? " (" + llmModel + ")" : " aktiv") : " • Lokal");
    const canUndo = Boolean(payload.can_undo);
    if (el.undoBtn) {
      el.undoBtn.disabled = !canUndo;
    }
    if (el.gameOverUndoBtn) {
      el.gameOverUndoBtn.hidden = !canUndo;
    }
    el.gameOverBanner.hidden = !snap.game_over;
  }

  function loadSceneImage(url) {
    if (!url) return Promise.resolve(null);
    if (state.sceneImageCache.has(url)) {
      return state.sceneImageCache.get(url);
    }
    if (state.sceneImageCache.size >= SCENE_CACHE_LIMIT) {
      const oldestKey = state.sceneImageCache.keys().next().value;
      if (oldestKey !== undefined) {
        state.sceneImageCache.delete(oldestKey);
      }
    }
    const promise = new Promise(function (resolve) {
      const img = new Image();
      img.onload = function () {
        resolve(img);
      };
      img.onerror = function () {
        state.sceneImageCache.delete(url);
        resolve(null);
      };
      img.src = url;
    });
    state.sceneImageCache.set(url, promise);
    return promise;
  }

  function fitSceneStage() {
    if (!el.sceneViewport || !el.sceneStage || el.sceneCard.hidden) return;
    const cs = window.getComputedStyle(el.sceneViewport);
    const padX = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0);
    const padY = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0);
    const availW = el.sceneViewport.clientWidth - padX;
    const availH = el.sceneViewport.clientHeight - padY;
    if (availW <= 0 || availH <= 0) return;

    const intScale = Math.floor(Math.min(availW / STAGE_WIDTH, availH / STAGE_HEIGHT));
    let stageW;
    let stageH;
    if (intScale >= 1) {
      stageW = STAGE_WIDTH * intScale;
      stageH = STAGE_HEIGHT * intScale;
    } else {
      const fit = Math.min(availW / STAGE_WIDTH, availH / STAGE_HEIGHT);
      stageW = Math.max(1, Math.floor(STAGE_WIDTH * fit));
      stageH = Math.max(1, Math.floor(STAGE_HEIGHT * fit));
    }
    el.sceneStage.style.width = stageW + "px";
    el.sceneStage.style.height = stageH + "px";
  }

  function renderSceneCanvas(roomUrl, portraitUrls) {
    if (!el.sceneCanvas) return;
    const seq = ++state.sceneRenderSeq;
    state.sceneState = {
      roomUrl: roomUrl || null,
      portraitUrls: Array.isArray(portraitUrls) ? portraitUrls.slice() : [],
    };

    const roomPromise = roomUrl ? loadSceneImage(roomUrl) : Promise.resolve(null);
    const portraitPromises = state.sceneState.portraitUrls.map(loadSceneImage);

    Promise.all([roomPromise, Promise.all(portraitPromises)]).then(function (results) {
      if (seq !== state.sceneRenderSeq) return;
      const roomImg = results[0];
      const loadedPortraits = results[1].filter(Boolean);
      const ctx = el.sceneCanvas.getContext("2d");
      if (!ctx) return;

      ctx.clearRect(0, 0, STAGE_WIDTH, STAGE_HEIGHT);
      ctx.fillStyle = "#05070b";
      ctx.fillRect(0, 0, STAGE_WIDTH, STAGE_HEIGHT);

      if (roomImg) {
        const nw = roomImg.naturalWidth || STAGE_WIDTH;
        const nh = roomImg.naturalHeight || STAGE_HEIGHT;
        const isHighRes = nw > STAGE_WIDTH || nh > STAGE_HEIGHT;
        ctx.imageSmoothingEnabled = isHighRes;
        if (isHighRes && "imageSmoothingQuality" in ctx) {
          ctx.imageSmoothingQuality = "high";
        }
        const scale = Math.min(STAGE_WIDTH / nw, STAGE_HEIGHT / nh);
        const dw = Math.round(nw * scale);
        const dh = Math.round(nh * scale);
        const dx = Math.round((STAGE_WIDTH - dw) / 2);
        const dy = Math.round((STAGE_HEIGHT - dh) / 2);
        ctx.drawImage(roomImg, dx, dy, dw, dh);
      }

      if (roomImg && loadedPortraits.length > 0) {
        ctx.fillStyle = "rgba(5, 7, 12, 0.30)";
        ctx.fillRect(0, 0, STAGE_WIDTH, STAGE_HEIGHT);
      }

      if (loadedPortraits.length > 0) {
        const count = loadedPortraits.length;
        const slotW = count === 1
          ? PORTRAIT_SIZE
          : Math.min(PORTRAIT_SIZE, Math.floor(STAGE_WIDTH / count));
        const totalW = slotW * count;
        const startX = Math.floor((STAGE_WIDTH - totalW) / 2);

        loadedPortraits.forEach(function (img, idx) {
          const nw = img.naturalWidth || PORTRAIT_SIZE;
          const nh = img.naturalHeight || PORTRAIT_SIZE;
          const isHighRes = nw > 256 || nh > 256;
          ctx.imageSmoothingEnabled = isHighRes;
          if (isHighRes && "imageSmoothingQuality" in ctx) {
            ctx.imageSmoothingQuality = "high";
          }
          const scale = Math.min(slotW / nw, slotW / nh);
          const dw = Math.max(1, Math.round(nw * scale));
          const dh = Math.max(1, Math.round(nh * scale));
          const slotX = startX + idx * slotW;
          const dx = Math.round(slotX + (slotW - dw) / 2);
          const dy = STAGE_HEIGHT - dh;

          ctx.save();
          ctx.shadowColor = "rgba(0, 0, 0, 0.55)";
          ctx.shadowBlur = 0;
          ctx.shadowOffsetX = 1;
          ctx.shadowOffsetY = 1;
          ctx.drawImage(img, dx, dy, dw, dh);
          ctx.restore();
        });
      }
    });
  }

  function renderMedia(payload) {
    const snap = payload.snapshot || {};
    const media = payload.media || {};
    const roomUrl = media.room_img_url || media.room_img_fallback_url || null;
    const isDarkWithoutVariant = Boolean(snap.room_is_dark && !snap.room_has_dark_img);

    const isDialogueHeader = Boolean(snap.dialogue_active && snap.dialogue_header);
    el.dialogueBanner.hidden = false;
    el.dialogueBanner.classList.toggle("is-dialogue", isDialogueHeader);
    el.dialogueBanner.textContent = isDialogueHeader
      ? snap.dialogue_header
      : (snap.room_name || "\u00a0");

    const portraitUrls = [];
    if (snap.dialogue_active && media.dialogue_img_url) {
      portraitUrls.push(media.dialogue_img_url);
    }

    if (el.sceneCanvas) {
      const labelParts = [];
      if (snap.room_name) {
        labelParts.push("Szene: " + snap.room_name);
      } else {
        labelParts.push("Aktuelle Raumszene");
      }
      if (snap.dialogue_active && snap.dialogue_header) {
        labelParts.push(snap.dialogue_header);
      }
      el.sceneCanvas.setAttribute("aria-label", labelParts.join(" — "));
    }

    if (roomUrl || portraitUrls.length > 0) {
      el.sceneCard.hidden = false;
      el.darknessVeil.hidden = !isDarkWithoutVariant;
      renderSceneCanvas(roomUrl, portraitUrls);
      window.requestAnimationFrame(fitSceneStage);
    } else {
      state.sceneRenderSeq += 1;
      state.sceneState = { roomUrl: null, portraitUrls: [] };
      el.sceneCard.hidden = true;
      el.darknessVeil.hidden = true;
    }

    renderMinimap(payload);
    el.mediaDeck.classList.toggle("all-hidden", el.sceneCard.hidden && el.minimapCard.hidden);
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs || {}).forEach(function (key) {
      node.setAttribute(key, String(attrs[key]));
    });
    return node;
  }

  function renderMinimap(payload) {
    const layout = payload.minimap_layout;
    if (!layout || !layout.nodes || Object.keys(layout.nodes).length === 0) {
      el.minimapCard.hidden = true;
      return;
    }
    el.minimapCard.hidden = false;

    const levels = Array.isArray(layout.available_levels) ? layout.available_levels : [0];
    const playerLevel = Number(layout.player_level || 0);
    if (state.selectedMapLevel === null || !levels.includes(state.selectedMapLevel)) {
      state.selectedMapLevel = playerLevel;
    }
    const activeLevel = state.selectedMapLevel;

    el.minimapLevels.replaceChildren();
    levels.forEach(function (lvl) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-compact";
      btn.textContent = "E" + lvl;
      btn.setAttribute("aria-pressed", String(lvl === activeLevel));
      btn.addEventListener("click", function () {
        state.selectedMapLevel = lvl;
        renderMinimap(state.payload);
      });
      el.minimapLevels.appendChild(btn);
    });

    const nodes = layout.nodes;
    const levelIds = Object.keys(nodes).filter(function (rid) {
      const n = nodes[rid];
      return n.z === activeLevel || (Array.isArray(n.elevations) && n.elevations.includes(activeLevel - n.z));
    });

    el.minimapSvg.replaceChildren();
    if (levelIds.length === 0) {
      el.minimapLegend.textContent = "Keine Räume auf Ebene " + activeLevel;
      return;
    }

    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    levelIds.forEach(function (rid) {
      const n = nodes[rid];
      if (n.x < minX) minX = n.x;
      if (n.x > maxX) maxX = n.x;
      if (n.y < minY) minY = n.y;
      if (n.y > maxY) maxY = n.y;
    });

    const step = 64;
    const padX = 48;
    const padY = 40;
    const width = Math.max(260, (maxX - minX + 1) * step + padX * 2);
    const height = Math.max(160, (maxY - minY + 1) * step + padY * 2);
    el.minimapSvg.setAttribute("viewBox", "0 0 " + width + " " + height);

    function coordX(n) {
      return padX + (n.x - minX) * step + step * 0.5;
    }
    function coordY(n) {
      return padY + (n.y - minY) * step + step * 0.5;
    }

    const levelSet = new Set(levelIds);
    const drawnEdges = new Set();

    levelIds.forEach(function (rid) {
      const n = nodes[rid];
      const x1 = coordX(n);
      const y1 = coordY(n);

      (n.visited_edges || []).forEach(function (edge) {
        const targetId = edge[1];
        if (!levelSet.has(targetId)) return;
        const pairKey = rid < targetId ? rid + "|" + targetId : targetId + "|" + rid;
        if (drawnEdges.has(pairKey)) return;
        drawnEdges.add(pairKey);
        const t = nodes[targetId];
        el.minimapSvg.appendChild(
          svgEl("line", {
            x1: x1,
            y1: y1,
            x2: coordX(t),
            y2: coordY(t),
            stroke: "var(--border)",
            "stroke-width": 2,
          })
        );
      });

      (n.visited_sight_edges || []).forEach(function (edge) {
        const targetId = edge[1];
        if (!levelSet.has(targetId)) return;
        const t = nodes[targetId];
        el.minimapSvg.appendChild(
          svgEl("line", {
            x1: x1,
            y1: y1,
            x2: coordX(t),
            y2: coordY(t),
            stroke: "var(--info)",
            "stroke-width": 1.5,
            "stroke-dasharray": "4 3",
          })
        );
      });

      (n.unvisited_dirs || []).forEach(function (uDir) {
        const delta = STUB_DELTAS[String(uDir || "").toLowerCase()];
        if (!delta) return;
        const sx = x1 + Math.round(delta[0] * 28);
        const sy = y1 + Math.round(delta[1] * 22);
        el.minimapSvg.appendChild(
          svgEl("line", {
            class: "minimap-stub",
            x1: x1,
            y1: y1,
            x2: sx,
            y2: sy,
            stroke: "var(--map-stub)",
            "stroke-width": 1.8,
            "stroke-linecap": "round",
          })
        );
        el.minimapSvg.appendChild(
          svgEl("circle", {
            class: "minimap-stub-dot",
            cx: sx,
            cy: sy,
            r: 1.6,
            fill: "var(--map-stub)",
          })
        );
      });
    });

    const curNode = nodes[layout.current_location];
    const adjacentDirByRoom = {};
    if (curNode && Array.isArray(curNode.visited_edges)) {
      curNode.visited_edges.forEach(function (edge) {
        const rawDir = String(edge[0] || "").toLowerCase();
        const targetId = String(edge[1] || "");
        if (targetId && !adjacentDirByRoom[targetId]) {
          adjacentDirByRoom[targetId] = DIR_TO_DE[rawDir] || rawDir;
        }
      });
    }
    const defaultLegend = curNode ? "Position: " + curNode.name : "";

    levelIds.forEach(function (rid) {
      const n = nodes[rid];
      const cx = coordX(n);
      const cy = coordY(n);
      const isCur = rid === layout.current_location;
      const moveDir = !isCur ? adjacentDirByRoom[rid] : null;
      const canTravel = !isCur && !moveDir && Boolean(n.name);
      const boxW = 34;
      const boxH = 24;

      const statusParts = [];
      if (n.has_npc) statusParts.push("Anwesend");
      if (n.has_noise) statusParts.push("Geräusch");
      if (n.is_dark) statusParts.push("Dunkel");
      if (n.outdoor) statusParts.push("Draußen");
      if (moveDir) statusParts.push("Klick: gehe " + moveDir);
      else if (canTravel) statusParts.push("Klick: gehe zu " + n.name);
      const legendText = (n.name || rid) + (statusParts.length ? " — " + statusParts.join(" • ") : "");

      const gAttrs = moveDir
        ? {
            class: "minimap-node minimap-node-adjacent",
            role: "button",
            tabindex: "0",
            "aria-label": "Gehe nach " + moveDir + " (" + (n.name || rid) + ")",
          }
        : canTravel
          ? {
              class: "minimap-node minimap-node-travel",
              role: "button",
              tabindex: "0",
              "aria-label": "Gehe zu " + (n.name || rid),
            }
          : { class: "minimap-node" };
      const g = svgEl("g", gAttrs);
      const title = svgEl("title", {});
      title.textContent = legendText;
      g.appendChild(title);

      const fillCol = n.outdoor
        ? (n.is_dark ? "var(--map-outdoor-dark-fill)" : "var(--map-outdoor-fill)")
        : (n.is_dark ? "var(--map-indoor-dark-fill)" : "var(--map-indoor-fill)");
      const strokeCol = isCur
        ? "var(--accent)"
        : (n.outdoor ? "var(--map-outdoor-stroke)" : "var(--map-indoor-stroke)");

      g.appendChild(
        svgEl("rect", {
          class: n.outdoor ? "minimap-room-outdoor" : "minimap-room-indoor",
          x: cx - boxW / 2,
          y: cy - boxH / 2,
          width: boxW,
          height: boxH,
          rx: 4,
          fill: fillCol,
          stroke: strokeCol,
          "stroke-width": isCur ? 2.6 : 1.6,
        })
      );

      if (n.has_up || (Array.isArray(n.elevations) && n.elevations.length > 0)) {
        const ux = cx - boxW / 2;
        const uy = cy - boxH / 2;
        g.appendChild(
          svgEl("polygon", {
            class: "minimap-elev-up",
            points: (ux + 3) + "," + (uy + 6) + " " + (ux + 7) + "," + (uy + 6) + " " + (ux + 5) + "," + (uy + 2),
            fill: "var(--map-elev)",
          })
        );
      }

      if (n.has_down) {
        const dx = cx - boxW / 2;
        const dy = cy + boxH / 2;
        g.appendChild(
          svgEl("polygon", {
            class: "minimap-elev-down",
            points: (dx + 3) + "," + (dy - 6) + " " + (dx + 7) + "," + (dy - 6) + " " + (dx + 5) + "," + (dy - 2),
            fill: "var(--map-elev)",
          })
        );
      }

      if (n.has_npc) {
        g.appendChild(
          svgEl("circle", {
            cx: cx + boxW / 2 - 5,
            cy: cy - boxH / 2 + 5,
            r: 3.5,
            fill: "var(--dialogue-border)",
          })
        );
      }

      if (n.has_noise) {
        g.appendChild(
          svgEl("circle", {
            cx: cx - boxW / 2 + 5,
            cy: cy - boxH / 2 + 5,
            r: 3.5,
            fill: "var(--loading)",
          })
        );
      }

      const shortLbl = String(n.name || rid).slice(0, 4).toUpperCase();
      const text = svgEl("text", {
        x: cx,
        y: cy + 4,
        "text-anchor": "middle",
        fill: isCur ? "var(--accent)" : "var(--text)",
        "font-size": 9,
        "font-family": "monospace",
      });
      text.textContent = shortLbl;
      g.appendChild(text);

      g.addEventListener("mouseenter", function () {
        el.minimapLegend.textContent = legendText;
      });
      g.addEventListener("focus", function () {
        el.minimapLegend.textContent = legendText;
      });
      if (moveDir) {
        g.addEventListener("click", function () {
          sendCommand("gehe " + moveDir);
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            sendCommand("gehe " + moveDir);
          }
        });
      } else if (canTravel) {
        const travelTarget = String(n.name);
        g.addEventListener("click", function () {
          sendCommand("gehe zu " + travelTarget);
        });
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            sendCommand("gehe zu " + travelTarget);
          }
        });
      }
      el.minimapSvg.appendChild(g);
    });

    const compassX = width - 14;
    const compassGroup = svgEl("g", {
      class: "minimap-compass",
      "aria-hidden": "true",
    });
    compassGroup.appendChild(
      svgEl("polygon", {
        points: compassX + ",6 " + (compassX - 3.5) + ",11 " + (compassX + 3.5) + ",11",
        fill: "var(--text-dim)",
      })
    );
    const compassText = svgEl("text", {
      x: compassX,
      y: 20,
      "text-anchor": "middle",
      fill: "var(--text-dim)",
      "font-size": 9,
      "font-weight": "bold",
      "font-family": "monospace",
    });
    compassText.textContent = "N";
    compassGroup.appendChild(compassText);
    el.minimapSvg.appendChild(compassGroup);

    el.minimapSvg.onmouseleave = function () {
      el.minimapLegend.textContent = defaultLegend;
    };
    el.minimapLegend.textContent = defaultLegend;
  }

  function scrollLogToBottom() {
    if (!el.storyLog) return;
    el.storyLog.scrollTop = el.storyLog.scrollHeight;
  }

  function isSaveModalOpen() {
    return Boolean(el.saveModal && el.saveModal.open);
  }

  function isEditableTarget(node) {
    if (!node || !(node instanceof Element)) return false;
    if (node.closest("#saveModal")) return true;
    const tag = node.tagName;
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || Boolean(node.isContentEditable);
  }

  function focusCommandInput() {
    if (!el.commandInput || el.commandInput.disabled) return;
    if (isSaveModalOpen() || (el.shutdownOverlay && !el.shutdownOverlay.hidden)) return;
    if (document.activeElement !== el.commandInput) {
      el.commandInput.focus({ preventScroll: true });
    }
  }

  function renderLogs(payload) {
    const snap = payload.snapshot || {};
    const logs = Array.isArray(snap.logs) ? snap.logs : [];
    const nearBottom =
      el.storyLog.scrollHeight - el.storyLog.scrollTop - el.storyLog.clientHeight < 60;
    const shouldScroll = state.forceScrollLogBottom || nearBottom || logs.length <= 8;
    const entityMatcher = buildEntityMatcher(payload);
    const linkifyKinds = new Set(["story", "info", "event", "location"]);

    const frag = document.createDocumentFragment();
    let currentTurn = null;
    logs.forEach(function (entry) {
      const kind = String((entry && entry.type) || "story").toLowerCase();
      if (!currentTurn || kind === "user") {
        currentTurn = document.createElement("div");
        currentTurn.className = "log-turn";
        frag.appendChild(currentTurn);
      }
      if (
        entry &&
        entry.table &&
        Array.isArray(entry.table.columns) &&
        Array.isArray(entry.table.rows) &&
        entry.table.rows.length > 0
      ) {
        const wrap = document.createElement("div");
        wrap.className = "log-table-wrap";
        const titleEl = document.createElement("div");
        titleEl.className = "log-table-title";
        titleEl.textContent = String(entry.table.title || "Inventar");
        wrap.appendChild(titleEl);

        const tbl = document.createElement("table");
        tbl.className = "inv-table log-inv-table";
        tbl.appendChild(buildInventoryColgroup(entry.table.columns));
        const thead = document.createElement("thead");
        const tbody = document.createElement("tbody");
        populateInventorySections(
          thead,
          tbody,
          entry.table.columns,
          entry.table.rows,
          function (rawName) {
            if (state.composer) {
              fillComposerSlot(rawName);
            } else {
              sendCommand("untersuche " + rawName);
            }
          }
        );
        tbl.appendChild(thead);
        tbl.appendChild(tbody);
        wrap.appendChild(tbl);
        currentTurn.appendChild(wrap);
        return;
      }
      const p = document.createElement("p");
      p.className = "log-entry log-entry-" + kind;
      renderRichText(
        (entry && entry.text) || "",
        p,
        linkifyKinds.has(kind) ? entityMatcher : null
      );
      currentTurn.appendChild(p);
    });
    el.storyLog.replaceChildren(frag);
    state.pendingScrollBottom = shouldScroll;
    state.lastRenderedLogCount = logs.length;
  }

  function renderInputMode(payload) {
    const snap = payload.snapshot || {};
    const aff = snap.affordances || {};
    const mode = String(aff.mode || "explore").toLowerCase();
    const modeConfig = {
      dialogue: {
        label: "DIALOG",
        placeholder: "Antwort, Frage oder Themennummer … (Tab, tschüss zum Beenden)",
      },
      disambiguation: {
        label: "AUSWAHL",
        placeholder: "Option per Nummer wählen oder 'stop' …",
      },
      hidden: {
        label: "VERSTECKT",
        placeholder: "Aktion im Versteck … ('raus' zum Verlassen)",
      },
    };
    const cfg = modeConfig[mode];
    if (cfg) {
      el.inputModePill.hidden = false;
      el.inputModePill.textContent = cfg.label;
      el.inputModePill.setAttribute("data-mode", mode);
      el.commandInput.placeholder = cfg.placeholder;
    } else {
      el.inputModePill.hidden = true;
      el.inputModePill.textContent = "";
      el.inputModePill.removeAttribute("data-mode");
      el.commandInput.placeholder =
        "Befehl eingeben … (Tab: Vervollständigen, / für Fokus, ↑↓ Verlauf)";
    }
  }

  function buildComposerCommand(composer) {
    if (!composer) return "";
    if (composer.slotCount === 1) {
      return composer.slots[0] ? (composer.verb + " " + composer.slots[0]).trim() : "";
    }
    if (!composer.slots[0] || !composer.slots[1]) return "";
    return (composer.verb + " " + composer.slots[0] + " " + composer.prep + " " + composer.slots[1]).trim();
  }

  function startComposer(template) {
    state.composerMenuOpen = false;
    state.composer = {
      templateId: template.id,
      verb: template.verb,
      prep: template.prep,
      slotCount: template.slotCount,
      slots: new Array(template.slotCount).fill(null),
      activeSlot: 0,
    };
    renderComposer(state.payload);
  }

  function closeComposer() {
    state.composer = null;
    state.composerMenuOpen = false;
    renderComposer(state.payload);
  }

  function fillComposerSlot(entityName) {
    if (!state.composer) return;
    const clean = String(entityName || "").trim();
    if (!clean) return;
    const idx = state.composer.activeSlot;
    state.composer.slots[idx] = clean;
    const nextEmpty = state.composer.slots.indexOf(null);
    if (nextEmpty === -1) {
      const cmd = buildComposerCommand(state.composer);
      state.composer = null;
      renderComposer(state.payload);
      if (cmd) {
        sendCommand(cmd);
      }
      return;
    }
    state.composer.activeSlot = nextEmpty;
    renderComposer(state.payload);
  }

  function renderRecoveryHints(payload) {
    const hints = Array.isArray(payload.recovery_hints) ? payload.recovery_hints : [];
    if (hints.length === 0) {
      el.recoveryBar.hidden = true;
      el.recoveryBar.replaceChildren();
      return;
    }
    el.recoveryBar.hidden = false;
    const frag = document.createDocumentFragment();
    hints.forEach(function (hint) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn chip-action";
      btn.textContent = hint.label || hint.command || "";
      btn.addEventListener("click", function () {
        sendCommand(hint.command);
      });
      frag.appendChild(btn);
    });
    el.recoveryBar.replaceChildren(frag);
  }

  function renderComposer(payload) {
    el.composerBar.replaceChildren();
    if (!payload) {
      el.composerBar.hidden = true;
      return;
    }
    const snap = payload.snapshot || {};
    const mode = String((snap.affordances && snap.affordances.mode) || "explore").toLowerCase();

    if (!state.composer && !state.composerMenuOpen) {
      el.composerBar.hidden = true;
      return;
    }

    el.composerBar.hidden = false;
    if (!state.composer && state.composerMenuOpen) {
      const templates = mode === "dialogue" ? COMPOSER_TEMPLATES.dialogue : COMPOSER_TEMPLATES.explore;
      const row = document.createElement("div");
      row.className = "composer-starters";
      templates.forEach(function (tpl) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip-btn chip-action";
        btn.textContent = tpl.label;
        btn.addEventListener("click", function () {
          startComposer(tpl);
        });
        row.appendChild(btn);
      });
      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.className = "btn btn-compact";
      cancelBtn.textContent = "✕";
      cancelBtn.setAttribute("aria-label", "Kombinieren schließen");
      cancelBtn.addEventListener("click", closeComposer);
      row.appendChild(cancelBtn);
      el.composerBar.appendChild(row);
      return;
    }

    const composer = state.composer;
    const header = document.createElement("div");
    header.className = "composer-header";

    const tplRow = document.createElement("div");
    tplRow.className = "composer-template";
    const verbSpan = document.createElement("span");
    verbSpan.textContent = composer.verb;
    tplRow.appendChild(verbSpan);

    for (let i = 0; i < composer.slotCount; i += 1) {
      if (i === 1 && composer.prep) {
        const prepSpan = document.createElement("span");
        prepSpan.textContent = composer.prep;
        tplRow.appendChild(prepSpan);
      }
      const slotBtn = document.createElement("button");
      slotBtn.type = "button";
      const val = composer.slots[i];
      slotBtn.className =
        "composer-slot" +
        (val ? " composer-slot-filled" : "") +
        (i === composer.activeSlot ? " composer-slot-active" : "");
      slotBtn.textContent = val || ("[" + (i + 1) + "]");
      slotBtn.addEventListener("click", function () {
        composer.activeSlot = i;
        renderComposer(state.payload);
      });
      tplRow.appendChild(slotBtn);
    }

    const actions = document.createElement("div");
    actions.className = "composer-actions";
    const readyCmd = buildComposerCommand(composer);
    const runBtn = document.createElement("button");
    runBtn.type = "button";
    runBtn.className = "btn btn-compact btn-accent";
    runBtn.textContent = "Ausführen";
    runBtn.disabled = !readyCmd;
    runBtn.addEventListener("click", function () {
      if (!readyCmd) return;
      state.composer = null;
      renderComposer(state.payload);
      sendCommand(readyCmd);
    });
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "btn btn-compact";
    closeBtn.textContent = "✕";
    closeBtn.setAttribute("aria-label", "Kombinieren abbrechen");
    closeBtn.addEventListener("click", closeComposer);
    actions.appendChild(runBtn);
    actions.appendChild(closeBtn);

    header.appendChild(tplRow);
    header.appendChild(actions);
    el.composerBar.appendChild(header);

    const candRow = document.createElement("div");
    candRow.className = "composer-candidates";
    const seen = new Set();
    const candidates = [];
    const invRows = (snap.inventory_table && Array.isArray(snap.inventory_table.rows))
      ? snap.inventory_table.rows
      : [];
    invRows.forEach(function (r) {
      const name = String(r.raw_name || r.name || r.item || "").trim();
      const key = name.toLowerCase();
      if (name && !seen.has(key)) {
        seen.add(key);
        candidates.push(name);
      }
    });
    const acEntities = (payload.autocomplete && Array.isArray(payload.autocomplete.entities))
      ? payload.autocomplete.entities
      : [];
    acEntities.forEach(function (raw) {
      const name = String(raw || "").trim();
      const key = name.toLowerCase();
      if (name && !DIR_VALUES.has(key) && !seen.has(key)) {
        seen.add(key);
        candidates.push(name);
      }
    });
    candidates.forEach(function (name) {
      const cBtn = document.createElement("button");
      cBtn.type = "button";
      cBtn.className = "chip-btn chip-object";
      cBtn.textContent = name;
      cBtn.addEventListener("click", function () {
        fillComposerSlot(name);
      });
      candRow.appendChild(cBtn);
    });
    el.composerBar.appendChild(candRow);
  }

  function renderAffordances(payload) {
    const snap = payload.snapshot || {};
    const aff = snap.affordances || {};
    const chips = Array.isArray(aff.chips) ? aff.chips : [];
    const mode = String(aff.mode || "explore").toLowerCase();
    if (!aff.enabled || chips.length === 0) {
      el.affordancesBar.hidden = true;
      el.affordancesBar.replaceChildren();
      return;
    }
    el.affordancesBar.hidden = false;
    const hasOverflow = chips.length > AFFORDANCE_COLLAPSE_LIMIT;
    const visibleChips =
      hasOverflow && !state.affordancesExpanded
        ? chips.slice(0, AFFORDANCE_COLLAPSE_LIMIT)
        : chips;

    const frag = document.createDocumentFragment();
    visibleChips.forEach(function (chip) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn chip-" + (chip.kind || "action");
      btn.textContent = chip.label || chip.command || "";
      btn.title = (chip.hint || chip.command || "") + " (Rechtsklick: ins Eingabefeld)";
      btn.addEventListener("click", function () {
        if (state.composer && ["object", "npc", "portal"].includes(String(chip.kind || ""))) {
          fillComposerSlot(chip.insert_text || chip.label || chip.command);
        } else {
          sendCommand(chip.command);
        }
      });
      btn.addEventListener("contextmenu", function (ev) {
        ev.preventDefault();
        insertSnippet(chip.insert_text || chip.command);
      });
      frag.appendChild(btn);
    });
    if (hasOverflow) {
      const moreBtn = document.createElement("button");
      moreBtn.type = "button";
      moreBtn.className = "chip-btn chip-overflow";
      moreBtn.textContent = state.affordancesExpanded
        ? "Weniger"
        : "+" + (chips.length - AFFORDANCE_COLLAPSE_LIMIT) + " mehr";
      moreBtn.addEventListener("click", function () {
        state.affordancesExpanded = !state.affordancesExpanded;
        renderAffordances(state.payload);
      });
      frag.appendChild(moreBtn);
    }
    if (mode === "explore" || mode === "dialogue") {
      const composeBtn = document.createElement("button");
      composeBtn.type = "button";
      composeBtn.className = "chip-btn chip-overflow";
      composeBtn.textContent = "Kombinieren …";
      composeBtn.addEventListener("click", function () {
        state.composerMenuOpen = !state.composerMenuOpen;
        if (!state.composerMenuOpen) {
          state.composer = null;
        }
        renderComposer(state.payload);
      });
      frag.appendChild(composeBtn);
    }
    el.affordancesBar.replaceChildren(frag);
  }

  function renderNotebook(payload) {
    const nb = payload.notebook || {};
    const quests = nb.quests || {};
    const active = Array.isArray(quests.active) ? quests.active : [];
    const completed = Array.isArray(quests.completed) ? quests.completed : [];
    const failed = Array.isArray(quests.failed) ? quests.failed : [];
    const notes = Array.isArray(nb.notes) ? nb.notes : [];

    el.notesBadge.textContent = String(active.length + notes.length);

    el.notesQuestsList.replaceChildren();
    const totalQuests = active.length + completed.length + failed.length;
    el.notesQuestsEmpty.hidden = totalQuests > 0;

    active.forEach(function (q) {
      const li = document.createElement("li");
      li.className = "quest-item quest-status-active";
      const title = document.createElement("div");
      title.className = "quest-title";
      title.textContent = "★ " + (q.title || q.id || "Aufgabe");
      li.appendChild(title);
      if (q.stage_desc) {
        const desc = document.createElement("div");
        desc.className = "quest-desc";
        desc.textContent = q.stage_desc;
        li.appendChild(desc);
      }
      el.notesQuestsList.appendChild(li);
    });
    completed.forEach(function (titleText) {
      const li = document.createElement("li");
      li.className = "quest-item quest-status-done";
      li.textContent = "✓ " + titleText;
      el.notesQuestsList.appendChild(li);
    });
    failed.forEach(function (titleText) {
      const li = document.createElement("li");
      li.className = "quest-item quest-status-failed";
      li.textContent = "! " + titleText;
      el.notesQuestsList.appendChild(li);
    });

    el.notesLeadsList.replaceChildren();
    el.notesLeadsEmpty.hidden = notes.length > 0;
    notes.forEach(function (entry) {
      const li = document.createElement("li");
      li.className = "lead-item";
      li.textContent = entry.text || "";
      el.notesLeadsList.appendChild(li);
    });
  }

  function computeInventoryColWidths(cols) {
    const weights = {
      item: 3.2,
      found_at: 2.6,
      combinable: 1.35,
      weight: 1.25,
      used: 1.0,
    };
    const raw = cols.map(function (col) {
      const k = String((col && col.key) || "");
      return weights[k] !== undefined ? weights[k] : 1.5;
    });
    const total = raw.reduce(function (sum, w) { return sum + w; }, 0) || 1;
    return raw.map(function (w) {
      return ((w / total) * 100).toFixed(2) + "%";
    });
  }

  function buildInventoryColgroup(cols) {
    const colgroup = document.createElement("colgroup");
    const widths = computeInventoryColWidths(cols);
    widths.forEach(function (w) {
      const col = document.createElement("col");
      col.style.width = w;
      colgroup.appendChild(col);
    });
    return colgroup;
  }

  function populateInventorySections(headEl, bodyEl, cols, rows, onRowExamine) {
    headEl.replaceChildren();
    bodyEl.replaceChildren();

    const headTr = document.createElement("tr");
    cols.forEach(function (col) {
      const th = document.createElement("th");
      const label = String(col.label || col.key || "");
      th.textContent = label;
      th.title = label;
      if (col.align === "right") {
        th.className = "col-right";
      }
      headTr.appendChild(th);
    });
    headEl.appendChild(headTr);

    rows.forEach(function (row) {
      const tr = document.createElement("tr");
      const rawName = String(row.raw_name || row.name || row.item || "");
      tr.title = "Linksklick: untersuchen • Rechtsklick: einfügen";
      cols.forEach(function (col) {
        const td = document.createElement("td");
        const val = String(row[col.key] !== undefined ? row[col.key] : "—");
        td.textContent = val;
        td.title = val;
        if (col.align === "right") {
          td.className = "col-right";
        }
        tr.appendChild(td);
      });
      tr.addEventListener("click", function () {
        if (!rawName) return;
        onRowExamine(rawName);
      });
      tr.addEventListener("contextmenu", function (ev) {
        ev.preventDefault();
        if (rawName) {
          insertSnippet(rawName);
        }
      });
      bodyEl.appendChild(tr);
    });
  }

  function renderInventory(payload) {
    const snap = payload.snapshot || {};
    const table = snap.inventory_table || { columns: [], rows: [] };
    const cols = Array.isArray(table.columns) ? table.columns : [];
    const rows = Array.isArray(table.rows) ? table.rows : [];
    el.invBadge.textContent = String(rows.length);

    if (el.inventoryTable) {
      const oldGroup = el.inventoryTable.querySelector("colgroup");
      if (oldGroup) {
        oldGroup.remove();
      }
    }

    if (rows.length === 0) {
      el.inventoryHead.replaceChildren();
      el.inventoryBody.replaceChildren();
      el.inventoryEmpty.hidden = false;
      return;
    }
    el.inventoryEmpty.hidden = true;

    if (el.inventoryTable) {
      el.inventoryTable.insertBefore(buildInventoryColgroup(cols), el.inventoryHead);
    }

    populateInventorySections(
      el.inventoryHead,
      el.inventoryBody,
      cols,
      rows,
      function (rawName) {
        if (state.composer) {
          fillComposerSlot(rawName);
        } else {
          sendCommand("schaue " + rawName);
        }
      }
    );
  }

  function applyPayload(payload) {
    if (!payload) return;
    state.payload = payload;
    applyTheme(payload.theme);
    renderHud(payload);
    renderMedia(payload);
    renderLogs(payload);
    renderInputMode(payload);
    renderRecoveryHints(payload);
    renderComposer(payload);
    renderAffordances(payload);
    renderInventory(payload);
    renderNotebook(payload);
    setBusy(Boolean(payload.busy));
    if (state.pendingScrollBottom) {
      scrollLogToBottom();
      window.requestAnimationFrame(scrollLogToBottom);
      state.pendingScrollBottom = false;
      if (!payload.busy) {
        state.forceScrollLogBottom = false;
      }
    }
  }

  function connectWebSocket(sessionId) {
    if (state.reconnectTimer) {
      window.clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
    }
    if (state.ws) {
      try {
        state.ws.close();
      } catch (_err) {
        // Ignore close errors.
      }
      state.ws = null;
    }

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = proto + "//" + window.location.host + "/ws/" + encodeURIComponent(sessionId);
    const ws = new WebSocket(url);
    state.ws = ws;

    ws.addEventListener("open", function () {
      state.wsConnected = true;
      state.reconnectDelayMs = 1000;
      setConnectionStatus("live", "WS Live");
    });

    ws.addEventListener("message", function (ev) {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === "snapshot" && msg.data) {
          applyPayload(msg.data);
        } else if (msg.type === "busy") {
          setBusy(Boolean(msg.busy));
          if (msg.cancelled) {
            showToast("Anfrage abgebrochen");
          }
        } else if (msg.type === "error" && msg.message) {
          setBusy(false);
          showToast(msg.message);
        }
      } catch (_err) {
        // Ignore malformed messages.
      }
    });

    ws.addEventListener("close", function () {
      state.wsConnected = false;
      if (state.sessionId === sessionId) {
        setConnectionStatus("http", "HTTP Fallback");
        const delay = state.reconnectDelayMs;
        state.reconnectDelayMs = Math.min(10000, state.reconnectDelayMs * 1.5);
        state.reconnectTimer = window.setTimeout(function () {
          if (state.sessionId === sessionId) {
            connectWebSocket(sessionId);
          }
        }, delay);
      }
    });
  }

  async function createSession(targetModule) {
    setBusy(true);
    setConnectionStatus("connecting", "Starte …");
    try {
      const payload = await apiJson("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(targetModule ? { module: targetModule } : {}),
      });
      state.sessionId = payload.session_id;
      state.selectedMapLevel = null;
      if (payload.module_id && el.moduleSelect.value !== payload.module_id) {
        el.moduleSelect.value = payload.module_id;
      }
      applyPayload(payload);
      connectWebSocket(payload.session_id);
    } catch (err) {
      setConnectionStatus("offline", "Offline");
      showToast("Session-Start fehlgeschlagen: " + err.message);
    } finally {
      setBusy(false);
    }
  }

  async function sendWsOrHttp(wsMessage, httpPath, bodyObj) {
    if (!state.sessionId) return;
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify(wsMessage));
      return;
    }
    setBusy(true);
    try {
      const payload = await apiJson(
        "/api/sessions/" + encodeURIComponent(state.sessionId) + httpPath,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(bodyObj || {}),
        }
      );
      applyPayload(payload.payload || payload);
    } catch (err) {
      showToast("Fehler: " + err.message);
    } finally {
      setBusy(false);
    }
  }

  function cancelPendingRequest() {
    if (!state.sessionId) return;
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify({ type: "cancel" }));
      setBusy(false);
      showToast("Anfrage abgebrochen");
      return;
    }
    apiJson("/api/sessions/" + encodeURIComponent(state.sessionId) + "/cancel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    }).catch(function () {
      // Ignore cancel errors.
    });
    setBusy(false);
    showToast("Anfrage abgebrochen");
  }

  function sendCommand(rawCmd) {
    const cleaned = String(rawCmd || "").trim();
    if (!cleaned || !state.sessionId) return;
    state.forceScrollLogBottom = true;
    sendWsOrHttp(
      { type: "command", input: cleaned, echo: true },
      "/command",
      { input: cleaned, echo: true }
    );
    focusCommandInput();
  }

  async function refreshSavesList() {
    try {
      const data = await apiJson("/api/saves");
      const saves = Array.isArray(data.saves) ? data.saves : [];
      el.saveList.replaceChildren();
      if (saves.length === 0) {
        const li = document.createElement("li");
        li.className = "empty-msg";
        li.textContent = "Noch keine Spielstände vorhanden.";
        el.saveList.appendChild(li);
        return;
      }
      saves.forEach(function (entry) {
        const li = document.createElement("li");
        li.className = "save-item";
        const info = document.createElement("div");
        const title = document.createElement("div");
        title.textContent = entry.stem || entry.filename;
        const meta = document.createElement("div");
        meta.className = "save-meta";
        meta.textContent =
          (entry.location || "?") + " • Zeit: " + (entry.time || 0) + "m";
        info.appendChild(title);
        info.appendChild(meta);

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-compact";
        btn.textContent = "Laden";
        btn.addEventListener("click", function () {
          sendWsOrHttp(
            { type: "load", slot: entry.stem },
            "/load",
            { slot: entry.stem }
          );
          if (typeof el.saveModal.close === "function") {
            el.saveModal.close();
          } else {
            el.saveModal.hidden = true;
          }
          showToast("Lade '" + entry.stem + "' …");
        });
        li.appendChild(info);
        li.appendChild(btn);
        el.saveList.appendChild(li);
      });
    } catch (err) {
      showToast("Spielstände konnten nicht geladen werden: " + err.message);
    }
  }

  async function refreshLlmModels() {
    try {
      const data = await apiJson("/api/llm/models");
      state.llmServerActive = Boolean(data.active);
      state.llmModels = Array.isArray(data.models) ? data.models : [];
      if (state.payload) {
        renderHud(state.payload);
      }
    } catch (_err) {
      state.llmServerActive = false;
    }
  }

  async function bootstrap() {
    loadReadingPrefs();
    try {
      const modInfo = await apiJson("/api/modules");
      const modules = Array.isArray(modInfo.modules) ? modInfo.modules : [];
      el.moduleSelect.replaceChildren();
      modules.forEach(function (mod) {
        const opt = document.createElement("option");
        opt.value = mod.id;
        opt.textContent = mod.title || mod.id;
        el.moduleSelect.appendChild(opt);
      });
      const defMod = modInfo.default_module || (modules[0] && modules[0].id);
      if (defMod) {
        el.moduleSelect.value = defMod;
      }
      await createSession(null);
      refreshLlmModels();
    } catch (err) {
      setConnectionStatus("offline", "Offline");
      showToast("Server nicht erreichbar: " + err.message);
    }
  }

  el.moduleSelect.addEventListener("change", function () {
    createSession(el.moduleSelect.value);
    focusCommandInput();
  });

  if (el.undoBtn) {
    el.undoBtn.addEventListener("click", function () {
      sendCommand("rückgängig");
    });
  }

  el.restartBtn.addEventListener("click", function () {
    sendWsOrHttp({ type: "restart" }, "/restart", {});
  });

  el.quitBtn.addEventListener("click", async function () {
    if (!window.confirm("Narratrix wirklich beenden? Nicht gespeicherter Fortschritt geht verloren.")) {
      return;
    }
    try {
      await apiJson("/api/shutdown", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
    } catch (err) {
      showToast("Beenden fehlgeschlagen: " + err.message);
      return;
    }
    if (state.reconnectTimer) {
      window.clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
    }
    state.sessionId = null;
    if (state.ws) {
      try {
        state.ws.close();
      } catch (_err) {
        // Ignore close errors during shutdown.
      }
      state.ws = null;
    }
    setBusy(false);
    setConnectionStatus("offline", "Beendet");
    el.shutdownOverlay.hidden = false;
    try {
      window.close();
    } catch (_err) {
      // Browser may block closing tabs not opened by script; overlay remains visible.
    }
  });

  if (el.gameOverUndoBtn) {
    el.gameOverUndoBtn.addEventListener("click", function () {
      sendCommand("rückgängig");
    });
  }

  el.gameOverRestartBtn.addEventListener("click", function () {
    sendWsOrHttp({ type: "restart" }, "/restart", {});
  });

  el.layoutBtn.addEventListener("click", function () {
    if (!state.payload) return;
    const next = state.payload.ui_mode === "cinematic" ? "classic" : "cinematic";
    sendWsOrHttp({ type: "settings", ui_mode: next }, "/settings", { ui_mode: next });
  });

  el.affordancesBtn.addEventListener("click", function () {
    if (!state.payload) return;
    const next = !state.payload.show_affordances;
    sendWsOrHttp(
      { type: "settings", show_affordances: next },
      "/settings",
      { show_affordances: next }
    );
  });

  el.llmToggleBtn.addEventListener("click", function () {
    if (!state.payload) return;
    const caps = state.payload.capabilities || {};
    const next = !caps.llm_enabled;
    const payloadObj = { llm_enabled: next };
    if (next && el.llmModelSelect.value) {
      payloadObj.llm_model = el.llmModelSelect.value;
    }
    sendWsOrHttp(
      Object.assign({ type: "settings" }, payloadObj),
      "/settings",
      payloadObj
    );
    if (next) {
      refreshLlmModels();
    }
    showToast(next ? "LLM-Modus aktiviert" : "LLM-Modus deaktiviert");
  });

  el.llmModelSelect.addEventListener("change", function () {
    const chosen = el.llmModelSelect.value;
    if (!chosen) return;
    sendWsOrHttp(
      { type: "settings", llm_model: chosen },
      "/settings",
      { llm_model: chosen }
    );
    showToast("LLM-Modell: " + chosen);
    focusCommandInput();
  });

  el.questToggleBtn.addEventListener("click", function () {
    if (!state.payload) return;
    const next = !state.payload.show_quest_hud;
    sendWsOrHttp(
      { type: "settings", show_quest_hud: next },
      "/settings",
      { show_quest_hud: next }
    );
  });

  el.readingModeBtn.addEventListener("click", function () {
    const idx = READING_MODES.indexOf(state.readingMode);
    state.readingMode = READING_MODES[(idx + 1) % READING_MODES.length];
    applyReadingPrefs();
  });

  el.fontDecBtn.addEventListener("click", function () {
    state.fontScale = Math.max(0.8, state.fontScale - 0.1);
    applyReadingPrefs();
  });

  el.fontIncBtn.addEventListener("click", function () {
    state.fontScale = Math.min(1.5, state.fontScale + 0.1);
    applyReadingPrefs();
  });

  el.inventoryBtn.addEventListener("click", function () {
    const willOpen = el.inventoryDrawer.hidden;
    el.inventoryDrawer.hidden = !willOpen;
    el.inventoryBtn.setAttribute("aria-expanded", String(willOpen));
    if (willOpen) {
      el.notesDrawer.hidden = true;
      el.notesBtn.setAttribute("aria-expanded", "false");
    }
  });

  el.closeInventoryBtn.addEventListener("click", function () {
    el.inventoryDrawer.hidden = true;
    el.inventoryBtn.setAttribute("aria-expanded", "false");
    focusCommandInput();
  });

  el.notesBtn.addEventListener("click", function () {
    const willOpen = el.notesDrawer.hidden;
    el.notesDrawer.hidden = !willOpen;
    el.notesBtn.setAttribute("aria-expanded", String(willOpen));
    if (willOpen) {
      el.inventoryDrawer.hidden = true;
      el.inventoryBtn.setAttribute("aria-expanded", "false");
    }
  });

  el.closeNotesBtn.addEventListener("click", function () {
    el.notesDrawer.hidden = true;
    el.notesBtn.setAttribute("aria-expanded", "false");
    focusCommandInput();
  });

  el.saveLoadBtn.addEventListener("click", function () {
    refreshSavesList();
    if (typeof el.saveModal.showModal === "function") {
      el.saveModal.showModal();
    } else {
      el.saveModal.hidden = false;
    }
  });

  el.closeSaveModalBtn.addEventListener("click", function () {
    if (typeof el.saveModal.close === "function") {
      el.saveModal.close();
    } else {
      el.saveModal.hidden = true;
    }
    focusCommandInput();
  });

  if (el.saveModal) {
    el.saveModal.addEventListener("close", function () {
      focusCommandInput();
    });
  }

  el.saveForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    const slot = el.saveSlotInput.value.trim() || "savegame";
    sendWsOrHttp({ type: "save", slot: slot }, "/save", { slot: slot });
    window.setTimeout(refreshSavesList, 250);
    showToast("Gespeichert unter '" + slot + "'");
  });

  el.copyLogBtn.addEventListener("click", async function () {
    const logs = (state.payload && state.payload.snapshot && state.payload.snapshot.logs) || [];
    const text = logs
      .map(function (entry) {
        return stripRichTags(entry.text || "");
      })
      .join("\n");
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      showToast("Spielverlauf kopiert");
    } catch (_err) {
      showToast("Zwischenablage nicht verfügbar");
    }
  });

  el.cancelBusyBtn.addEventListener("click", function () {
    cancelPendingRequest();
  });

  el.commandForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    const cmd = el.commandInput.value.trim();
    if (!cmd) return;
    state.history.push(cmd);
    state.historyIdx = state.history.length;
    el.commandInput.value = "";
    sendCommand(cmd);
  });

  function applyTabAutocomplete() {
    const ac = (state.payload && state.payload.autocomplete) || {};
    const verbs = Array.isArray(ac.verbs) ? ac.verbs : [];
    const entities = Array.isArray(ac.entities) ? ac.entities : [];
    const rawVal = el.commandInput.value || "";

    if (
      state.tabCycle &&
      state.tabCycle.lastApplied === rawVal &&
      state.tabCycle.matches.length > 0
    ) {
      state.tabCycle.idx = (state.tabCycle.idx + 1) % state.tabCycle.matches.length;
      const nextVal = state.tabCycle.base + state.tabCycle.matches[state.tabCycle.idx];
      state.tabCycle.lastApplied = nextVal;
      el.commandInput.value = nextVal;
      el.commandInput.setSelectionRange(nextVal.length, nextVal.length);
      return;
    }

    let base = "";
    let query = rawVal;
    let pool = [];

    const firstSpaceIdx = rawVal.indexOf(" ");
    if (firstSpaceIdx === -1) {
      base = "";
      query = rawVal;
      pool = verbs.concat(entities);
    } else {
      const tokens = rawVal.split(/\s+/);
      let splitPos = firstSpaceIdx + 1;
      for (let i = tokens.length - 2; i >= 1; i -= 1) {
        if (AUTOCOMPLETE_PREPS.has(tokens[i].toLowerCase())) {
          const prefixWords = tokens.slice(0, i + 1).join(" ");
          splitPos = prefixWords.length + 1;
          break;
        }
      }
      base = rawVal.slice(0, splitPos);
      query = rawVal.slice(splitPos);
      pool = entities;
    }

    const qLow = query.trim().toLowerCase();
    const seen = new Set();
    const starts = [];
    const contains = [];
    pool.forEach(function (item) {
      const text = String(item || "").trim();
      if (!text) return;
      const low = text.toLowerCase();
      if (seen.has(low)) return;
      seen.add(low);
      if (!qLow || low.startsWith(qLow)) {
        starts.push(text);
      } else if (low.includes(qLow)) {
        contains.push(text);
      }
    });
    const matches = starts.length > 0 ? starts : contains;
    if (matches.length === 0) return;

    const completed = base + matches[0];
    state.tabCycle = {
      base: base,
      matches: matches,
      idx: 0,
      lastApplied: completed,
    };
    el.commandInput.value = completed;
    el.commandInput.setSelectionRange(completed.length, completed.length);
  }

  el.commandInput.addEventListener("input", function () {
    state.tabCycle = null;
  });

  el.commandInput.addEventListener("keydown", function (ev) {
    if (ev.key === "Tab") {
      ev.preventDefault();
      applyTabAutocomplete();
      return;
    }
    state.tabCycle = null;
    if (ev.key === "ArrowUp") {
      if (state.history.length > 0) {
        ev.preventDefault();
        state.historyIdx = Math.max(0, state.historyIdx - 1);
        el.commandInput.value = state.history[state.historyIdx] || "";
      }
    } else if (ev.key === "ArrowDown") {
      if (state.history.length > 0) {
        ev.preventDefault();
        state.historyIdx = Math.min(state.history.length, state.historyIdx + 1);
        el.commandInput.value =
          state.historyIdx < state.history.length ? state.history[state.historyIdx] : "";
      }
    }
  });

  document.addEventListener("mouseup", function (ev) {
    if (isEditableTarget(ev.target)) return;
    const sel = window.getSelection ? window.getSelection() : null;
    if (sel && sel.toString().length > 0) return;
    window.setTimeout(function () {
      const lateSel = window.getSelection ? window.getSelection() : null;
      if (lateSel && lateSel.toString().length > 0) return;
      focusCommandInput();
    }, 0);
  });

  document.addEventListener("keydown", function (ev) {
    if (
      ev.key === "/" &&
      document.activeElement !== el.commandInput &&
      !isEditableTarget(document.activeElement)
    ) {
      ev.preventDefault();
      focusCommandInput();
      return;
    }
    if (ev.key === "Escape") {
      if (!el.cancelBusyBtn.hidden) {
        cancelPendingRequest();
      } else if (state.composer || state.composerMenuOpen) {
        closeComposer();
        focusCommandInput();
      } else if (!el.inventoryDrawer.hidden) {
        el.inventoryDrawer.hidden = true;
        el.inventoryBtn.setAttribute("aria-expanded", "false");
        focusCommandInput();
      } else if (!el.notesDrawer.hidden) {
        el.notesDrawer.hidden = true;
        el.notesBtn.setAttribute("aria-expanded", "false");
        focusCommandInput();
      }
      return;
    }
    if (
      document.activeElement !== el.commandInput &&
      !isEditableTarget(document.activeElement) &&
      !isSaveModalOpen() &&
      (!el.shutdownOverlay || el.shutdownOverlay.hidden) &&
      !ev.ctrlKey &&
      !ev.metaKey &&
      !ev.altKey
    ) {
      const active = document.activeElement;
      const isInteractive =
        active instanceof Element &&
        Boolean(active.closest("button, a, [role='button'], summary"));
      if (ev.key.length === 1 && ev.key !== " ") {
        focusCommandInput();
      } else if ((ev.key === " " || ev.key === "Backspace") && !isInteractive) {
        focusCommandInput();
      }
    }
  });

  if (typeof ResizeObserver === "function" && el.sceneViewport) {
    const sceneResizeObserver = new ResizeObserver(fitSceneStage);
    sceneResizeObserver.observe(el.sceneViewport);
  }
  window.addEventListener("resize", fitSceneStage);

  bootstrap();
})();
