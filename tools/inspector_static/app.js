(() => {
  "use strict";

  const state = {
    modules: [],
    currentChapter: "",
    version: "",
    data: null,
    selectedRoomId: null,
    selectedEdgeIdx: null,
    liveTimer: null,
  };

  const els = {
    chapterSelect: document.getElementById("chapter-select"),
    simSelect: document.getElementById("sim-select"),
    reloadBtn: document.getElementById("reload-btn"),
    liveChk: document.getElementById("live-reload-chk"),
    statusBadge: document.getElementById("status-badge"),
    chapterMeta: document.getElementById("chapter-meta"),
    errorBanner: document.getElementById("error-banner"),
    summaryStrip: document.getElementById("summary-strip"),
    zFilter: document.getElementById("z-filter"),
    roomSvg: document.getElementById("room-svg"),
    roomDetail: document.getElementById("room-detail"),
    treeSelect: document.getElementById("tree-select"),
    treeSvg: document.getElementById("tree-svg"),
    treeDetail: document.getElementById("tree-detail"),
    copyMermaidBtn: document.getElementById("copy-mermaid-btn"),
    questSelect: document.getElementById("quest-select"),
    questSvg: document.getElementById("quest-svg"),
    questDetail: document.getElementById("quest-detail"),
    timelinesContainer: document.getElementById("timelines-container"),
    systemicsContainer: document.getElementById("systemics-container"),
    chExit: document.getElementById("ch-exit"),
    chPortal: document.getElementById("ch-portal"),
    chSight: document.getElementById("ch-sight"),
    chAcoustic: document.getElementById("ch-acoustic"),
    chLight: document.getElementById("ch-light"),
  };

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function svgEl(tag, attrs = {}) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v !== undefined && v !== null) node.setAttribute(k, String(v));
    }
    return node;
  }

  async function fetchJson(url) {
    const res = await fetch(url, { cache: "no-store" });
    return await res.json();
  }

  function initTabs() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".tab-panel").forEach((p) => {
          p.classList.toggle("active", p.id === `panel-${target}`);
        });
      });
    });
  }

  async function loadModules() {
    const res = await fetchJson("/api/modules");
    state.modules = res.modules || [];
    els.chapterSelect.innerHTML = "";
    for (const mod of state.modules) {
      const group = document.createElement("optgroup");
      group.label = `${mod.title} (${mod.module_id})`;
      for (const ch of mod.chapters) {
        const opt = document.createElement("option");
        opt.value = ch.source;
        opt.textContent = ch.label;
        group.appendChild(opt);
      }
      els.chapterSelect.appendChild(group);
    }
    state.currentChapter = res.default_chapter || "";
    if (state.currentChapter) els.chapterSelect.value = state.currentChapter;
    if (typeof res.default_sim_minutes === "number") {
      els.simSelect.value = String(res.default_sim_minutes);
    }
  }

  async function loadInspection() {
    const chapter = els.chapterSelect.value || state.currentChapter;
    const sim = Number(els.simSelect.value || 0);
    state.currentChapter = chapter;
    els.statusBadge.textContent = "Lade ...";
    const payload = await fetchJson(
      `/api/inspect?chapter=${encodeURIComponent(chapter)}&sim_minutes=${sim}`
    );
    state.version = payload.version || "";
    if (!payload.ok) {
      els.errorBanner.textContent = `Fehler beim Laden/Validieren:\n${payload.error}`;
      els.errorBanner.classList.remove("hidden");
      els.statusBadge.textContent = "Fehler";
      els.statusBadge.className = "badge badge-err";
      return;
    }
    els.errorBanner.classList.add("hidden");
    state.data = payload;
    renderAll();
  }

  function renderSummary() {
    const d = state.data;
    if (!d) return;
    const s = d.summary || {};
    const diag = d.diagnostics || {};
    const errCount = diag.error_count || 0;

    els.chapterMeta.textContent = `${d.meta.name} — Start: ${d.meta.start_room} | Wetter: ${d.meta.weather}`;
    els.statusBadge.textContent = errCount ? `${errCount} Diagnose-Fehler` : `OK (${d.files_watched || 0} Dateien)`;
    els.statusBadge.className = errCount ? "badge badge-err" : "badge badge-ok";

    const items = [
      ["Räume", s.rooms],
      ["Kanäle", s.edges],
      ["Objekte", s.objects],
      ["NPCs", s.npcs],
      ["Events", s.events],
      ["Trees", s.narrative_trees],
      ["Quests", s.quests],
      ["Clocks", s.clocks],
      ["Relationen", s.relationships],
    ];
    els.summaryStrip.innerHTML = items
      .map(([k, v]) => `<span class="stat-chip">${esc(k)}: <strong>${esc(v ?? 0)}</strong></span>`)
      .join("");
  }

  function populateZFilter() {
    const nodes = state.data?.room_graph?.nodes || [];
    const levels = Array.from(new Set(nodes.map((n) => Math.round(n.coords?.[2] ?? 0)))).sort((a, b) => a - b);
    const prev = els.zFilter.value || "all";
    els.zFilter.innerHTML = `<option value="all">Alle Ebenen</option>`;
    for (const z of levels) {
      const opt = document.createElement("option");
      opt.value = String(z);
      opt.textContent = `Z = ${z}`;
      els.zFilter.appendChild(opt);
    }
    if (Array.from(els.zFilter.options).some((o) => o.value === prev)) {
      els.zFilter.value = prev;
    }
  }

  function renderRoomGraph() {
    const svg = els.roomSvg;
    svg.innerHTML = "";
    const nodes = state.data?.room_graph?.nodes || [];
    const edges = state.data?.room_graph?.edges || [];
    const zVal = els.zFilter.value;

    const visibleNodes = zVal === "all"
      ? nodes
      : nodes.filter((n) => String(Math.round(n.coords?.[2] ?? 0)) === zVal);
    if (!visibleNodes.length) return;

    const byId = new Map(visibleNodes.map((n) => [n.id, n]));
    const xs = visibleNodes.map((n) => n.coords[0]);
    const ys = visibleNodes.map((n) => n.coords[1]);
    const minX = Math.min(...xs);
    const minY = Math.min(...ys);
    const maxX = Math.max(...xs);
    const maxY = Math.max(...ys);
    const spacingX = 170;
    const spacingY = 105;
    const padX = 110;
    const padY = 70;
    const width = Math.max(700, (maxX - minX) * spacingX + padX * 2);
    const height = Math.max(460, (maxY - minY) * spacingY + padY * 2);
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

    const pos = new Map();
    for (const n of visibleNodes) {
      const px = padX + (n.coords[0] - minX) * spacingX;
      const py = padY + (n.coords[1] - minY) * spacingY;
      pos.set(n.id, { x: px, y: py });
    }

    const showExit = els.chExit.checked;
    const showPortal = els.chPortal.checked;
    const showSight = els.chSight.checked;
    const showAcoustic = els.chAcoustic.checked;
    const showLight = els.chLight.checked;

    edges.forEach((e, idx) => {
      const p1 = pos.get(e.source);
      const p2 = pos.get(e.target);
      if (!p1 || !p2) return;
      if (e.kind === "exit" && !showExit) return;
      if (e.kind === "portal" && !showPortal) return;
      if (e.kind === "acoustic" && !showAcoustic) return;

      let stroke = "#58a6ff";
      let dash = "";
      if (e.kind === "portal") { stroke = "#bc8cff"; dash = "6 4"; }
      else if (e.kind === "acoustic") { stroke = "#f0883e"; dash = "3 4"; }

      if (!e.passable && e.kind !== "acoustic") {
        dash = "2 3";
      }

      const line = svgEl("line", {
        x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y,
        stroke, "stroke-width": state.selectedEdgeIdx === idx ? 4 : 2.2,
        "stroke-dasharray": dash || null,
        "stroke-opacity": e.passable || e.kind === "acoustic" ? 0.85 : 0.45,
        style: "cursor:pointer",
      });
      line.addEventListener("click", () => {
        state.selectedEdgeIdx = idx;
        state.selectedRoomId = null;
        showEdgeDetail(e);
        renderRoomGraph();
      });
      svg.appendChild(line);

      const mx = (p1.x + p2.x) / 2;
      const my = (p1.y + p2.y) / 2;
      if (showSight && (e.can_peek || e.clear_sight)) {
        svg.appendChild(svgEl("circle", { cx: mx - 6, cy: my, r: 4, fill: "#3fb950" }));
      }
      if (showAcoustic && e.acoustic_transmission > 0.1) {
        svg.appendChild(svgEl("circle", { cx: mx + 6, cy: my, r: 4, fill: "#f0883e" }));
      }
      if (showLight && e.light_mode && e.light_mode !== "none") {
        svg.appendChild(svgEl("circle", { cx: mx, cy: my - 7, r: 3.5, fill: "#f2cc60" }));
      }
    });

    for (const n of visibleNodes) {
      const p = pos.get(n.id);
      const selected = state.selectedRoomId === n.id;
      const g = svgEl("g", { style: "cursor:pointer" });
      g.addEventListener("click", () => {
        state.selectedRoomId = n.id;
        state.selectedEdgeIdx = null;
        showRoomDetail(n);
        renderRoomGraph();
      });

      const fill = n.dark ? "#131720" : "#1c2632";
      const stroke = selected ? "#3fb9a8" : (n.is_start ? "#f2cc60" : "#3a4b5c");
      g.appendChild(svgEl("rect", {
        x: p.x - 62, y: p.y - 24, width: 124, height: 48, rx: 8,
        fill, stroke, "stroke-width": selected ? 3 : 1.5,
      }));

      const titleText = n.name.length > 18 ? n.name.slice(0, 17) + "…" : n.name;
      const t1 = svgEl("text", {
        x: p.x, y: p.y - 4, "text-anchor": "middle", fill: "#e6edf3",
        "font-size": 12, "font-weight": 600,
      });
      t1.textContent = titleText;
      g.appendChild(t1);

      const subParts = [n.id];
      if (n.npcs?.length) subParts.push(`${n.npcs.length} NPC`);
      if (n.dark) subParts.push("dunkel");
      const t2 = svgEl("text", {
        x: p.x, y: p.y + 13, "text-anchor": "middle", fill: "#93a4b5", "font-size": 10,
      });
      t2.textContent = subParts.join(" · ");
      g.appendChild(t2);
      svg.appendChild(g);
    }
  }

  function showRoomDetail(room) {
    const npcsHtml = (room.npcs || []).length
      ? `<ul>${room.npcs.map((n) => `<li><strong>${esc(n.name)}</strong> (${esc(n.id)}, Zustand: ${esc(n.state)})</li>`).join("")}</ul>`
      : `<p class="muted">Keine NPCs</p>`;
    const objsHtml = (room.objects || []).length
      ? `<ul>${room.objects.map((o) => `<li>${esc(o.name)} <span class="muted">(${esc(o.id)} · ${esc(o.type)})</span></li>`).join("")}</ul>`
      : `<p class="muted">Keine Objekte</p>`;
    els.roomDetail.innerHTML = `
      <h3>${esc(room.name)}</h3>
      <p class="muted">ID: <code>${esc(room.id)}</code> · Z=${esc(room.coords?.[2] ?? 0)} · Gravitation=${esc(room.gravity)}</p>
      <p>${room.dark ? "🌙 Dunkel " : ""}${room.outdoor ? "🌿 Outdoor " : ""}${room.private ? `🔒 Privat (${esc(room.owner || "—")})` : ""}</p>
      <h4>Anwesende NPCs (${room.npcs.length})</h4>
      ${npcsHtml}
      <h4>Objekte (${room.object_count})</h4>
      ${objsHtml}
    `;
  }

  function showEdgeDetail(edge) {
    const doors = (edge.doors || []).length ? edge.doors.map(esc).join(", ") : "—";
    els.roomDetail.innerHTML = `
      <h3>Kanal: ${esc(edge.source)} → ${esc(edge.target)}</h3>
      <p>Typ: <strong>${esc(edge.kind)}</strong> · Richtung: <strong>${esc(edge.direction || edge.direction_text || "—")}</strong></p>
      <ul>
        <li>Passierbar: <strong>${edge.passable ? "Ja" : "Nein"}</strong> (entsperrbar: ${edge.passable_if_unlocked ? "Ja" : "Nein"})</li>
        <li>Sicht: Spähen=${edge.can_peek ? "Ja" : "Nein"}, Klare Sicht=${edge.clear_sight ? "Ja" : "Nein"}</li>
        <li>Lichtmodus: <strong>${esc(edge.light_mode)}</strong></li>
        <li>Schallübertragung: <strong>${Math.round((edge.acoustic_transmission || 0) * 100)}%</strong></li>
        <li>Gegenstände durchreichbar: ${edge.can_pass_items ? "Ja" : "Nein"}${edge.max_pass_weight ? ` (max ${edge.max_pass_weight} kg)` : ""}</li>
        <li>Portal: ${esc(edge.portal_name || edge.portal_id || "—")}</li>
        <li>Türen: ${doors}</li>
      </ul>
    `;
  }

  function renderTreeSection() {
    const trees = state.data?.narrative_trees || [];
    const prev = els.treeSelect.value;
    els.treeSelect.innerHTML = "";
    if (!trees.length) {
      els.treeSvg.innerHTML = "";
      els.treeDetail.innerHTML = "<p class='muted'>Keine narrative_trees in diesem Kapitel.</p>";
      return;
    }
    for (const t of trees) {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = `${t.title} (${t.id})`;
      els.treeSelect.appendChild(opt);
    }
    if (trees.some((t) => t.id === prev)) els.treeSelect.value = prev;
    drawSelectedTree();
  }

  function drawSelectedTree() {
    const trees = state.data?.narrative_trees || [];
    const tree = trees.find((t) => t.id === els.treeSelect.value) || trees[0];
    if (!tree) return;

    const svg = els.treeSvg;
    svg.innerHTML = "";
    const nodes = tree.nodes || [];
    const byId = new Map(nodes.map((n) => [n.id, n]));
    const depthMap = new Map();
    const q = [];
    if (tree.start_node && byId.has(tree.start_node)) {
      depthMap.set(tree.start_node, 0);
      q.push(tree.start_node);
    }
    while (q.length) {
      const cur = q.shift();
      const d = depthMap.get(cur);
      const n = byId.get(cur);
      for (const b of n.branches || []) {
        if (byId.has(b.to) && !depthMap.has(b.to)) {
          depthMap.set(b.to, d + 1);
          q.push(b.to);
        }
      }
    }
    for (const n of nodes) {
      if (!depthMap.has(n.id)) depthMap.set(n.id, 0);
    }

    const cols = new Map();
    for (const n of nodes) {
      const lv = depthMap.get(n.id);
      if (!cols.has(lv)) cols.set(lv, []);
      cols.get(lv).push(n);
    }

    const maxCol = Math.max(...cols.keys(), 0);
    const maxRows = Math.max(...Array.from(cols.values()).map((c) => c.length), 1);
    const width = Math.max(780, (maxCol + 1) * 230 + 120);
    const height = Math.max(420, maxRows * 110 + 90);
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

    const pos = new Map();
    for (const [lv, list] of cols.entries()) {
      list.forEach((n, idx) => {
        pos.set(n.id, { x: 110 + lv * 230, y: 75 + idx * 110 });
      });
    }

    for (const n of nodes) {
      const p1 = pos.get(n.id);
      for (const br of n.branches || []) {
        const p2 = pos.get(br.to);
        if (!p1 || !p2) continue;
        const line = svgEl("line", {
          x1: p1.x + 70, y1: p1.y, x2: p2.x - 70, y2: p2.y,
          stroke: "#bc8cff", "stroke-width": 2,
        });
        svg.appendChild(line);
        const lbl = svgEl("text", {
          x: (p1.x + p2.x) / 2, y: (p1.y + p2.y) / 2 - 6,
          "text-anchor": "middle", fill: "#93a4b5", "font-size": 10,
        });
        lbl.textContent = br.id;
        svg.appendChild(lbl);
      }
    }

    for (const n of nodes) {
      const p = pos.get(n.id);
      const isStart = n.id === tree.start_node;
      const stroke = n.terminal ? "#f0883e" : (isStart ? "#f2cc60" : "#3fb9a8");
      const g = svgEl("g", { style: "cursor:pointer" });
      g.appendChild(svgEl("rect", {
        x: p.x - 70, y: p.y - 24, width: 140, height: 48, rx: 8,
        fill: "#1c2632", stroke, "stroke-width": 2,
      }));
      const txt = svgEl("text", {
        x: p.x, y: p.y - 2, "text-anchor": "middle", fill: "#e6edf3", "font-size": 12, "font-weight": 600,
      });
      txt.textContent = n.id;
      g.appendChild(txt);
      const sub = svgEl("text", {
        x: p.x, y: p.y + 14, "text-anchor": "middle", fill: "#93a4b5", "font-size": 10,
      });
      sub.textContent = n.terminal ? `END (${n.outcome || "—"})` : `${n.branches.length} Branches`;
      g.appendChild(sub);
      g.addEventListener("click", () => {
        const brHtml = (n.branches || []).map((b) =>
          `<li><strong>→ ${esc(b.to)}</strong> (${esc(b.id)}, Prio ${b.priority})<br><span class="muted">${esc(b.condition_summary || "immer")}</span></li>`
        ).join("");
        els.treeDetail.innerHTML = `
          <h3>${esc(tree.title)} — ${esc(n.id)}</h3>
          <p class="muted">${esc(n.desc || "")}</p>
          ${n.on_enter_summary ? `<p><strong>on_enter:</strong> ${esc(n.on_enter_summary)}</p>` : ""}
          ${n.terminal ? `<p><strong>Terminal Outcome:</strong> ${esc(n.outcome || "—")}</p>` : ""}
          <h4>Branches (${n.branches.length})</h4>
          <ul>${brHtml || "<li class='muted'>Keine</li>"}</ul>
        `;
      });
      svg.appendChild(g);
    }

    els.treeDetail.innerHTML = `
      <h3>${esc(tree.title)}</h3>
      <p class="muted">ID: <code>${esc(tree.id)}</code> · Start: ${esc(tree.start_node)} · auto_start=${tree.auto_start} · carry_over=${tree.carry_over}</p>
      <p>Klicke auf einen Knoten links, um Branches &amp; Bedingungen anzuzeigen.</p>
    `;
  }

  function renderQuestsSection() {
    const quests = state.data?.quests || [];
    const prev = els.questSelect.value;
    els.questSelect.innerHTML = "";
    if (!quests.length) {
      els.questSvg.innerHTML = "";
      els.questDetail.innerHTML = "<p class='muted'>Keine Quests definiert.</p>";
      return;
    }
    for (const q of quests) {
      const opt = document.createElement("option");
      opt.value = q.id;
      opt.textContent = `${q.title} (${q.id})`;
      els.questSelect.appendChild(opt);
    }
    if (quests.some((q) => q.id === prev)) els.questSelect.value = prev;
    drawSelectedQuest();
  }

  function drawSelectedQuest() {
    const quests = state.data?.quests || [];
    const quest = quests.find((q) => q.id === els.questSelect.value) || quests[0];
    if (!quest) return;

    const svg = els.questSvg;
    svg.innerHTML = "";
    const stages = quest.stages || [];
    const width = Math.max(760, stages.length * 180 + 80);
    svg.setAttribute("viewBox", `0 0 ${width} 320`);

    const pos = new Map();
    stages.forEach((s, idx) => {
      pos.set(s.stage, { x: 95 + idx * 175, y: 150 });
    });

    for (const tr of quest.transitions || []) {
      const p1 = pos.get(tr.from);
      const p2 = pos.get(tr.to);
      if (!p1 || !p2) continue;
      const dx = (p2.x - p1.x) / 2;
      const curve = svgEl("path", {
        d: `M ${p1.x} ${p1.y - 22} Q ${p1.x + dx} ${p1.y - 90} ${p2.x} ${p2.y - 22}`,
        fill: "none", stroke: "#58a6ff", "stroke-width": 2,
      });
      svg.appendChild(curve);
    }

    for (const s of stages) {
      const p = pos.get(s.stage);
      const g = svgEl("g");
      g.appendChild(svgEl("rect", {
        x: p.x - 56, y: p.y - 22, width: 112, height: 44, rx: 8,
        fill: "#1c2632", stroke: s.stage === quest.start_stage ? "#f2cc60" : "#3fb9a8", "stroke-width": 2,
      }));
      const t = svgEl("text", {
        x: p.x, y: p.y + 4, "text-anchor": "middle", fill: "#e6edf3", "font-size": 12, "font-weight": 600,
      });
      t.textContent = `Stage ${s.stage}`;
      g.appendChild(t);
      svg.appendChild(g);
    }

    els.questDetail.innerHTML = `
      <h3>${esc(quest.title)}</h3>
      <p class="muted">${esc(quest.desc)}</p>
      <h4>Stages</h4>
      <ul>${stages.map((s) => `<li><strong>Stage ${s.stage}:</strong> ${esc(s.text)}</li>`).join("")}</ul>
    `;
  }

  function renderTimelines() {
    const npcs = state.data?.npc_timelines || [];
    const sim = state.data?.simulation || [];
    const hasClock = state.data?.meta?.clock_start_minutes !== null && state.data?.meta?.clock_start_minutes !== undefined;
    const spanMax = hasClock ? 1440 : Math.max(240, ...npcs.flatMap((n) => (n.schedule || []).map((s) => s.end_min || 0)));

    let html = `<div class="card"><h3>NPC-Tagespläne &amp; Schedule (${hasClock ? "00:00–24:00" : `0–${spanMax} min`})</h3>`;
    for (const npc of npcs) {
      html += `<div class="timeline-row"><div class="timeline-head"><strong>${esc(npc.name)} (${esc(npc.id)})</strong><span class="muted">Start: ${esc(npc.location)} · Verhalten: ${esc(npc.behavior_id)}</span></div>`;
      html += `<div class="timeline-track">`;
      for (const s of npc.schedule || []) {
        const sMin = typeof s.start_min === "number" ? s.start_min : 0;
        const eMin = typeof s.end_min === "number" ? s.end_min : spanMax;
        const leftPct = Math.max(0, Math.min(100, (sMin / spanMax) * 100));
        const widthPct = Math.max(4, Math.min(100 - leftPct, ((Math.max(eMin, sMin + 15) - sMin) / spanMax) * 100));
        const targetText = s.target || Object.keys(s.rooms || {}).join("/");
        html += `<div class="timeline-bar ${s.mandatory ? "mandatory" : ""}" style="left:${leftPct}%;width:${widthPct}%" title="${esc(s.from_label)}-${esc(s.to_label)} ${esc(targetText)}">${esc(s.from_label)}${s.to_label ? `–${esc(s.to_label)}` : ""}: ${esc(targetText)}</div>`;
      }
      html += `</div>`;
      if ((npc.overrides || []).length) {
        html += `<div class="muted" style="font-size:11px;margin-top:3px">Overrides: ${npc.overrides.map((o) => `${esc(o.target)} (${esc(o.condition_summary)})`).join(" | ")}</div>`;
      }
      html += `</div>`;
    }
    html += `</div>`;

    if (sim.length) {
      html += `<div class="card"><h3>Vorausschau-Simulation (${sim.length} Schritte)</h3><table class="data-table"><thead><tr><th>Zeit</th><th>Bewegte Räume &amp; Events</th></tr></thead><tbody>`;
      for (const step of sim) {
        const activeRooms = Object.entries(step.rooms || {})
          .filter(([, info]) => (info.npcs || []).length || (info.events || []).length)
          .map(([rid, info]) => `<strong>${esc(rid)}</strong>: ${[...(info.npcs || []), ...(info.events || []).map((e) => `⚡${e}`)].map(esc).join(", ")}`)
          .join(" · ");
        html += `<tr><td>${esc(step.time_label)}</td><td>${activeRooms || "—"}</td></tr>`;
      }
      html += `</tbody></table></div>`;
    }
    els.timelinesContainer.innerHTML = html;
  }

  function renderSystemics() {
    const sys = state.data?.systemics || {};
    const diag = state.data?.diagnostics || {};
    const rels = sys.relationships || [];
    const clocks = sys.clocks || [];
    const asym = diag.exit_asymmetry || [];

    const relRows = rels.map((r) =>
      `<tr><td>${esc(r.source)} → ${esc(r.target)}</td><td>${esc(r.trust)}</td><td>${esc(r.suspicion)}</td><td>${esc(r.attitude)}</td><td>${esc((r.tags || []).join(", ") || "—")}</td></tr>`
    ).join("");

    const clockRows = clocks.map((c) =>
      `<tr><td>${esc(c.title)} (${esc(c.id)})</td><td>${esc(c.initial)} / ${esc(c.max)}</td><td>${c.active ? "Aktiv" : "Pausiert"}</td><td>time=${esc(c.tick_on_time ?? "—")}, noise=${esc(c.tick_on_noise ?? "—")}, witness=${esc(c.tick_on_witness ?? "—")}</td></tr>`
    ).join("");

    const allIssues = [
      ...(diag.quest_issues || []).map((x) => `Quest: ${x}`),
      ...(diag.tree_issues || []).map((x) => `Tree: ${x}`),
    ];

    els.systemicsContainer.innerHTML = `
      <div class="card">
        <h3>Diagnose &amp; Konsistenz</h3>
        <p>${allIssues.length ? `<ul>${allIssues.map((i) => `<li style="color:#ffb8b3">${esc(i)}</li>`).join("")}</ul>` : "✅ Keine Quest- oder Narrative-Tree-Fehler."}</p>
        <h4>Exit-Asymmetrien (${asym.length})</h4>
        ${asym.length ? `<ul>${asym.map((a) => `<li class="muted">${esc(a.source)} (${esc(a.direction)} → ${esc(a.target)})</li>`).join("")}</ul>` : "<p class='muted'>Alle Ausgänge sind reziprok.</p>"}
      </div>
      <div class="card">
        <h3>Beziehungen (${rels.length})</h3>
        <table class="data-table"><thead><tr><th>Akteure</th><th>Trust</th><th>Suspicion</th><th>Attitude</th><th>Tags</th></tr></thead><tbody>${relRows || "<tr><td colspan='5' class='muted'>Keine</td></tr>"}</tbody></table>
      </div>
      <div class="card">
        <h3>Plot-Clocks (${clocks.length})</h3>
        <table class="data-table"><thead><tr><th>Clock</th><th>Stand</th><th>Status</th><th>Auto-Ticks</th></tr></thead><tbody>${clockRows || "<tr><td colspan='4' class='muted'>Keine</td></tr>"}</tbody></table>
      </div>
    `;
  }

  function renderAll() {
    renderSummary();
    populateZFilter();
    renderRoomGraph();
    renderTreeSection();
    renderQuestsSection();
    renderTimelines();
    renderSystemics();
  }

  async function pollWatch() {
    if (!els.liveChk.checked || !state.currentChapter) return;
    try {
      const w = await fetchJson(`/api/watch?chapter=${encodeURIComponent(state.currentChapter)}`);
      if (w.version && w.version !== state.version) {
        await loadInspection();
      }
    } catch {
      // Ignore transient poll errors while server restarts
    }
  }

  async function boot() {
    initTabs();
    await loadModules();
    await loadInspection();

    els.chapterSelect.addEventListener("change", loadInspection);
    els.simSelect.addEventListener("change", loadInspection);
    els.reloadBtn.addEventListener("click", loadInspection);
    els.zFilter.addEventListener("change", renderRoomGraph);
    [els.chExit, els.chPortal, els.chSight, els.chAcoustic, els.chLight].forEach((chk) => {
      chk.addEventListener("change", renderRoomGraph);
    });
    els.treeSelect.addEventListener("change", drawSelectedTree);
    els.questSelect.addEventListener("change", drawSelectedQuest);
    els.copyMermaidBtn.addEventListener("click", async () => {
      const m = state.data?.narrative_trees_mermaid || "";
      if (navigator.clipboard && m) {
        await navigator.clipboard.writeText(m);
        els.copyMermaidBtn.textContent = "Kopiert!";
        setTimeout(() => { els.copyMermaidBtn.textContent = "Mermaid kopieren"; }, 1200);
      }
    });

    state.liveTimer = setInterval(pollWatch, 1200);
  }

  boot();
})();
