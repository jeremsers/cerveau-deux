/**
 * Exocortex Cognitive Command Center - Frontend Application Logic (v0.5.2).
 * Cyber-Dark Single Page Application (SPA).
 */

// =============================================================================
// ÉTAT GLOBAL DE L'APPLICATION
// =============================================================================
const state = {
  currentView: "timeline",
  activeProjectId: "exocortex",
  projects: [],
  selectedDate: null,
  dates: [],
  loadedViews: new Set(),
  modalRawMarkdown: "",
  epistemicSubTab: "chats",
  // Vocabulaires servis par /api/meta/vocabulary (v0.5.4) : aucune liste codée en dur côté front
  modes: {},
};

const UNCLASSIFIED_MODE = "non_classe";

function modeInfo(mode) {
  return state.modes[mode] || state.modes[UNCLASSIFIED_MODE] || { label: mode || "Non classé", color: "#64748b" };
}

async function loadVocabulary() {
  const vocab = await apiGet("/api/meta/vocabulary");
  state.modes = Object.fromEntries((vocab.cognitive_modes || []).map((m) => [m.key, m]));

  const statusSelect = document.getElementById("chats-status-filter");
  if (statusSelect) {
    statusSelect.innerHTML = `<option value="">Tous les statuts</option>`;
    (vocab.distillation_statuses || []).forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.key;
      opt.innerText = s.label;
      statusSelect.appendChild(opt);
    });
  }
  const topicSelect = document.getElementById("chats-topic-filter");
  if (topicSelect) {
    topicSelect.innerHTML = `<option value="">Tous les topics</option>`;
    (vocab.semantic_topics || []).forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t;
      opt.innerText = t;
      topicSelect.appendChild(opt);
    });
  }
}

// =============================================================================
// UTILITAIRES API REST & PRESSE-PAPIER
// =============================================================================

// Jeton local exigé par l'API pour les écritures et routes sensibles (v0.5.2, D1)
let apiToken = null;

async function fetchApiToken() {
  const res = await fetch("/api/auth/token", { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error(`Jeton local refusé (HTTP ${res.status})`);
  apiToken = (await res.json()).token;
  return apiToken;
}

async function apiRequest(endpoint, options = {}) {
  try {
    const send = async () =>
      fetch(endpoint, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          "X-Exocortex-Token": apiToken || (await fetchApiToken()),
          ...options.headers,
        },
      });
    let res = await send();
    if (res.status === 401) {
      // Jeton régénéré côté serveur : on le relit une fois
      await fetchApiToken();
      res = await send();
    }
    if (!res.ok) {
      const errData = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(errData.detail || `Erreur HTTP ${res.status}`);
    }
    return await res.json();
  } catch (err) {
    console.error(`[API Error] ${endpoint}:`, err);
    throw err;
  }
}

const apiGet = (url) => apiRequest(url, { method: "GET" });
const apiPost = (url, body) => apiRequest(url, { method: "POST", body: JSON.stringify(body) });
const apiPatch = (url, body) => apiRequest(url, { method: "PATCH", body: JSON.stringify(body) });
const apiDelete = (url) => apiRequest(url, { method: "DELETE" });

/**
 * Échappe toute donnée insérée dans un gabarit HTML (v0.5.2, D2) : chats, titres de fenêtres,
 * URL et fiches proviennent de sources externes et ne doivent jamais être interprétés.
 */
function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;")
    .replace(/`/g, "&#96;");
}

/** Rend du Markdown en HTML assaini (DOMPurify) ; repli en texte brut si une bibliothèque manque. */
function renderMarkdownSafe(container, markdown) {
  if (typeof marked !== "undefined" && typeof DOMPurify !== "undefined") {
    container.innerHTML = DOMPurify.sanitize(marked.parse(markdown || ""));
  } else {
    container.textContent = markdown || "";
  }
}

async function copyToClipboard(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    await navigator.clipboard.writeText(text);
  } else {
    // Fallback document.execCommand
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }
}

// =============================================================================
// SYSTÈME DE TOAST NOTIFICATIONS
// =============================================================================

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  const bgColors = {
    info: "bg-cyber-800 border-cyber-cyan text-slate-100",
    success: "bg-emerald-950/90 border-emerald-500 text-emerald-200",
    error: "bg-rose-950/90 border-rose-500 text-rose-200",
    warning: "bg-amber-950/90 border-amber-500 text-amber-200",
  };

  const icons = {
    info: "ℹ️",
    success: "✅",
    error: "❌",
    warning: "⚠️",
  };

  toast.className = `toast px-4 py-2.5 rounded-lg border text-xs font-medium shadow-xl flex items-center gap-2.5 max-w-sm ${bgColors[type] || bgColors.info}`;
  toast.innerHTML = `
    <span>${icons[type] || "ℹ️"}</span>
    <span class="flex-1">${esc(message)}</span>
  `;

  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(0.5rem)";
    toast.style.transition = "all 0.3s ease";
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

// =============================================================================
// MODALE POLYVALENTE MARKDOWN
// =============================================================================

function openMarkdownModal(title, markdownContent) {
  state.modalRawMarkdown = markdownContent;
  const modal = document.getElementById("modal-markdown");
  const modalTitle = document.getElementById("modal-markdown-title");
  const modalBody = document.getElementById("modal-markdown-body");

  if (modalTitle) modalTitle.innerHTML = `<span>📄</span> <span>${esc(title)}</span>`;
  if (modalBody) renderMarkdownSafe(modalBody, markdownContent);

  if (modal) modal.classList.remove("hidden");
}

function closeMarkdownModal() {
  const modal = document.getElementById("modal-markdown");
  if (modal) modal.classList.add("hidden");
}

// =============================================================================
// BANDEAU GLOBAL & STATUT SYSTÈME LIVE
// =============================================================================

async function updateSystemStatus() {
  try {
    const data = await apiGet("/api/system/status");

    // VRAM
    const vramVal = document.getElementById("vram-val");
    if (vramVal && data.vram) {
      vramVal.innerText = `${data.vram.used_gb} / ${data.vram.total_gb} Go`;
    }

    // Ollama
    const ollamaDot = document.getElementById("ollama-dot");
    const ollamaVal = document.getElementById("ollama-val");
    if (ollamaVal && ollamaDot) {
      if (data.ollama_alive) {
        ollamaDot.className = "w-2 h-2 rounded-full bg-emerald-400";
        ollamaVal.innerText = "Actif";
        ollamaVal.className = "font-semibold text-emerald-400";
      } else {
        ollamaDot.className = "w-2 h-2 rounded-full bg-rose-400";
        ollamaVal.innerText = "Hors-ligne";
        ollamaVal.className = "font-semibold text-rose-400";
      }
    }

    // DriftGuard
    const driftDot = document.getElementById("drift-dot");
    const driftVal = document.getElementById("drift-val");
    if (driftVal && driftDot) {
      const drift = data.drift_state || {};
      document.getElementById("topbar-drift")?.setAttribute("title", drift.active ? drift.diagnostic || "" : "");
      if (drift.active) {
        driftDot.className = "w-2 h-2 rounded-full bg-amber-400 pulse-glow";
        driftVal.innerText = "DRIFT DÉTECTÉ";
        driftVal.className = "font-semibold text-amber-400";
      } else {
        driftDot.className = "w-2 h-2 rounded-full bg-emerald-400";
        driftVal.innerText = "STABLE";
        driftVal.className = "font-semibold text-emerald-400";
      }
    }

    // Dernière consolidation nocturne : nuit manquée signalée (v0.9.6, F1)
    const nightDot = document.getElementById("night-dot");
    const nightVal = document.getElementById("night-val");
    if (nightDot && nightVal && data.consolidation) {
      const night = data.consolidation;
      let label = "jamais";
      let color = "amber";
      if (night.running) {
        label = "en cours";
        color = "sky";
      } else if (night.hours_ago !== null && night.hours_ago !== undefined) {
        label = night.hours_ago < 1 ? "< 1 h" : `il y a ${Math.round(night.hours_ago)} h`;
        color = night.stale ? "amber" : night.cpu_only ? "sky" : "emerald";
      }
      nightDot.className = `w-2 h-2 rounded-full bg-${color}-400`;
      nightVal.innerText = `${label}${night.cpu_only && !night.running ? " (CPU)" : ""}`;
      nightVal.className = `font-semibold text-${color}-400`;
      document.getElementById("topbar-night")?.setAttribute(
        "title",
        night.stale ? "Aucune consolidation terminée récemment : le démon la lance après 3 h, dès 20 min d'inactivité." : ""
      );
    }

    // Sauvegarde Bootloader pour ouverture instantanée
    state.bootloaderContent = data.bootloader_content || "# Context Bootloader\n\nAucun bootloader actif.";
  } catch (err) {
    console.warn("Impossible de rafraîchir le statut système :", err);
  }
}

// =============================================================================
// NAVIGATION PAR ONGLETS (SPA)
// =============================================================================

function switchView(viewName) {
  state.currentView = viewName;

  // Mise à jour de l'apparence des onglets
  document.querySelectorAll(".nav-tab").forEach((tab) => {
    if (tab.dataset.view === viewName) {
      tab.className = "nav-tab active px-3.5 py-1.5 rounded-md text-xs font-medium transition flex items-center gap-2 text-slate-100 bg-cyber-blue/30 border border-cyber-blue/50 text-cyber-cyan";
    } else {
      tab.className = "nav-tab px-3.5 py-1.5 rounded-md text-xs font-medium transition flex items-center gap-2 text-slate-400 hover:text-slate-200 hover:bg-cyber-800";
    }
  });

  // Affichage du bon conteneur
  document.querySelectorAll(".view-panel").forEach((panel) => {
    if (panel.id === `view-${viewName}`) {
      panel.classList.remove("hidden");
    } else {
      panel.classList.add("hidden");
    }
  });

  // Chargement paresseux des données
  if (!state.loadedViews.has(viewName)) {
    state.loadedViews.add(viewName);
    loadViewData(viewName);
  }
}

function loadViewData(viewName) {
  switch (viewName) {
    case "timeline":
      initTimelineView();
      break;
    case "carto":
      loadCartographyView();
      break;
    case "archaeology":
      loadArchaeologyView();
      break;
    case "circadian":
      loadCircadianView();
      break;
    case "epistemic":
      loadEpistemicView();
      break;
    case "kanban":
      initKanbanView();
      break;
    case "scales":
      loadScalesView();
      break;
    case "social":
      loadSocialView();
      break;
    case "ideas":
      loadIdeasView();
      break;
    case "compiler":
      loadCompilerView();
      break;
  }
}

// =============================================================================
// VUE 1 : CHRONOLOGIE & TUNNELS D'HYPERFOCUS
// =============================================================================

async function initTimelineView() {
  try {
    const dates = await apiGet("/api/telemetry/dates");
    state.dates = dates;

    const select = document.getElementById("timeline-date-select");
    if (!select) return;

    select.innerHTML = "";
    if (!dates || dates.length === 0) {
      select.innerHTML = `<option value="">Aucune date disponible</option>`;
      return;
    }

    dates.forEach((d, idx) => {
      const opt = document.createElement("option");
      opt.value = d;
      opt.innerText = idx === 0 ? `${d} (Dernière activité)` : d;
      select.appendChild(opt);
    });

    state.selectedDate = dates[0];
    await loadTimelineForDate(state.selectedDate);
  } catch (err) {
    showToast("Échec chargement des dates de chronologie", "error");
  }
}

async function loadTimelineForDate(dateStr) {
  if (!dateStr) return;
  try {
    const data = await apiGet(`/api/telemetry/timeline?date=${encodeURIComponent(dateStr)}`);
    const events = data.events || [];
    const metric = data.daily_metric || {};

    // 1. KPIs Journaliers
    const totalSec = metric.total_active_sec || 0;
    const hrs = Math.floor(totalSec / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    // Journée issue du cold start Takeout : valeurs estimées, signalées comme telles (A9)
    document.getElementById("kpi-total-time").innerText = `${hrs}h ${mins}m${metric.is_estimated ? " (estimé)" : ""}`;
    document.getElementById("kpi-tunnels-count").innerText = metric.hyperfocus_tunnel_count || 0;
    document.getElementById("kpi-gemini-turns").innerText = metric.total_chat_turns || 0;

    const focusRatio = totalSec > 0 ? Math.round(((metric.total_deep_work_sec || 0) / totalSec) * 100) : 0;
    document.getElementById("kpi-focus-ratio").innerText = `${focusRatio}%`;

    // 2. Tunnels d'Hyperfocus
    const tunnelsList = document.getElementById("tunnels-list");
    const tunnelsBadge = document.getElementById("tunnels-badge");
    const tunnels = data.focus_tunnels || [];
    tunnelsBadge.innerText = tunnels.length;
    tunnelsList.innerHTML = "";

    if (tunnels.length === 0) {
      tunnelsList.innerHTML = `<p class="text-xs text-slate-500 italic">Aucun tunnel ≥ 30 min identifié ce jour.</p>`;
    } else {
      tunnels.forEach((t) => {
        const durMin = Math.round((t.duration_sec || 0) / 60);
        const card = document.createElement("div");
        card.className = "p-2.5 rounded-lg bg-cyber-900 border border-cyber-700/80 space-y-1 text-xs";
        card.innerHTML = `
          <div class="flex items-center justify-between">
            <span class="font-bold text-emerald-400">🔥 ${durMin} min</span>
            <span class="text-[10px] font-mono text-slate-400">${esc(t.start_time?.slice(11, 16) || "")} - ${esc(t.end_time?.slice(11, 16) || "")}</span>
          </div>
          <div class="font-semibold text-slate-200">${esc(t.executable || "App")} <span class="text-[10px] font-mono text-purple-300">#${esc(t.topic)}</span></div>
          <div class="text-[11px] text-slate-400 truncate">${esc(t.top_window_title || "Sans titre")}</div>
        `;
        tunnelsList.appendChild(card);
      });
    }

    // 3. Diagramme de Gantt Plotly
    renderGanttChart(events);

    // 4. Table des Activités Détaillées
    renderActivityTable(events);
  } catch (err) {
    showToast(`Erreur chargement chronologie (${dateStr})`, "error");
  }
}

function renderGanttChart(events) {
  const container = document.getElementById("gantt-chart-container");
  if (!container) return;

  if (!events || events.length === 0) {
    container.innerHTML = `<div class="h-full flex items-center justify-center text-slate-500 text-xs italic">Aucune donnée d'activité pour ce jour.</div>`;
    return;
  }

  const traces = [];
  const groupedByMode = {};

  events.forEach((ev) => {
    const mode = ev.cognitive_mode || UNCLASSIFIED_MODE;
    if (!groupedByMode[mode]) {
      groupedByMode[mode] = { x0: [], x1: [], y: [], text: [] };
    }
    groupedByMode[mode].x0.push(ev.timestamp_start);
    groupedByMode[mode].x1.push(ev.timestamp_end);
    groupedByMode[mode].y.push(ev.executable || "Autre");
    groupedByMode[mode].text.push(`${esc(ev.window_title || "")}<br>${esc(ev.url_or_path || "")}`);
  });

  Object.keys(groupedByMode).forEach((mode) => {
    const g = groupedByMode[mode];
    traces.push({
      type: "bar",
      orientation: "h",
      name: modeInfo(mode).label,
      base: g.x0,
      x: g.x1.map((end, i) => new Date(end) - new Date(g.x0[i])),
      y: g.y,
      marker: { color: modeInfo(mode).color },
      hoverinfo: "text",
      hovertext: g.text,
    });
  });

  const layout = {
    barmode: "stack",
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { l: 90, r: 20, t: 10, b: 30 },
    height: 310,
    xaxis: {
      type: "date",
      gridcolor: "#1f293d",
      tickformat: "%H:%M",
    },
    yaxis: {
      automargin: true,
      gridcolor: "#1f293d",
      tickfont: { size: 10 },
    },
    legend: {
      orientation: "h",
      y: 1.15,
      x: 0,
      font: { size: 10 },
    },
  };

  Plotly.newPlot("gantt-chart-container", traces, layout, { responsive: true, displayModeBar: false });
}

function renderActivityTable(events) {
  const tbody = document.getElementById("timeline-table-body");
  if (!tbody) return;

  window._allTimelineEvents = events;
  filterAndRenderTimelineTable();
}

function filterAndRenderTimelineTable() {
  const tbody = document.getElementById("timeline-table-body");
  const filterInput = document.getElementById("timeline-search-filter");
  const q = (filterInput?.value || "").toLowerCase().trim();
  const events = window._allTimelineEvents || [];

  const filtered = q
    ? events.filter(
        (e) =>
          (e.executable || "").toLowerCase().includes(q) ||
          (e.window_title || "").toLowerCase().includes(q) ||
          (e.url_or_path || "").toLowerCase().includes(q) ||
          (e.cognitive_mode || "").toLowerCase().includes(q)
      )
    : events;

  tbody.innerHTML = "";
  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" class="py-4 text-center text-slate-500 italic">Aucune activité correspondante.</td></tr>`;
    return;
  }

  // Affichage des 100 premières lignes
  filtered.slice(0, 100).forEach((ev) => {
    const tr = document.createElement("tr");
    tr.className = "hover:bg-cyber-800/40 transition";
    const startH = (ev.timestamp_start || "").slice(11, 19);
    const durSec = ev.duration_sec || 0;
    const durStr = durSec > 60 ? `${Math.floor(durSec / 60)}m ${durSec % 60}s` : `${durSec}s`;

    let contextHtml = `<div class="truncate max-w-md font-sans text-slate-200" title="${esc(ev.window_title)}">${esc(ev.window_title || "Sans titre")}</div>`;
    if (ev.url_or_path) {
      contextHtml += `<div class="text-[10px] text-cyber-cyan truncate max-w-md font-mono" title="${esc(ev.url_or_path)}">${esc(ev.url_or_path)}</div>`;
    }

    tr.innerHTML = `
      <td class="py-2 px-3 text-slate-400">${esc(startH)}</td>
      <td class="py-2 px-3 text-slate-300 font-semibold">${esc(durStr)}</td>
      <td class="py-2 px-3 text-slate-100 font-semibold">${esc(ev.executable || "App")}</td>
      <td class="py-2 px-3">${contextHtml}</td>
      <td class="py-2 px-3"><span class="px-2 py-0.5 rounded text-[10px] bg-cyber-800 border border-cyber-700 text-slate-300">${esc(modeInfo(ev.cognitive_mode).label)}</span></td>
    `;
    tbody.appendChild(tr);
  });
}

// =============================================================================
// VUE 2 : CARTOGRAPHIE & GRAPHRAG VISUEL
// =============================================================================

async function loadCartographyView() {
  try {
    const [treemapData, topicsList] = await Promise.all([
      apiGet("/api/telemetry/treemap"),
      apiGet("/api/telemetry/archaeology").then((d) => d.topics || []),
    ]);

    // Remplissage du select topic GraphRAG
    const ragTopicSelect = document.getElementById("graphrag-topic-filter");
    if (ragTopicSelect) {
      ragTopicSelect.innerHTML = `<option value="">Tous les Topics</option>`;
      topicsList.forEach((t) => {
        const opt = document.createElement("option");
        opt.value = t;
        opt.innerText = t;
        ragTopicSelect.appendChild(opt);
      });
    }

    // 1. Plotly Treemap
    renderTreemapChart(treemapData);

    // 2. Plotly Donut des Modes Cognitifs
    renderDonutChart(treemapData);
  } catch (err) {
    showToast("Échec chargement cartographie cognitive", "error");
  }
}

function renderTreemapChart(data) {
  const container = document.getElementById("treemap-chart-container");
  if (!container || !data || data.length === 0) return;

  // Hiérarchie Mode -> Topic -> Exécutable, nœuds identifiés par un id unique (v0.5.4, B6) :
  // un même topic sous deux modes, ou un même exécutable sous deux topics, reste distinct.
  const nodes = new Map();
  const addNode = (id, label, parent, value) => {
    const node = nodes.get(id) || { id, label, parent, value: 0 };
    node.value += value;
    nodes.set(id, node);
  };

  data.forEach((row) => {
    const mode = row.cognitive_mode || UNCLASSIFIED_MODE;
    const topic = row.semantic_topic || "Non_Classe";
    const exec = row.executable || "App";
    const sec = row.total_sec || 0;
    const modeId = `m:${mode}`;
    const topicId = `${modeId}|t:${topic}`;
    addNode(modeId, modeInfo(mode).label, "", sec);
    addNode(topicId, topic, modeId, sec);
    addNode(`${topicId}|e:${exec}`, exec, topicId, sec);
  });

  const all = Array.from(nodes.values());
  const trace = {
    type: "treemap",
    ids: all.map((n) => n.id),
    labels: all.map((n) => n.label),
    parents: all.map((n) => n.parent),
    values: all.map((n) => n.value),
    branchvalues: "total",
    textinfo: "label+value",
    marker: { line: { width: 1, color: "#1e293b" } },
  };

  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    margin: { l: 0, r: 0, t: 0, b: 0 },
    height: 380,
  };

  Plotly.newPlot("treemap-chart-container", [trace], layout, { responsive: true, displayModeBar: false });
}

function renderDonutChart(data) {
  const container = document.getElementById("donut-chart-container");
  if (!container || !data) return;

  const modeTotals = {};
  data.forEach((row) => {
    const m = row.cognitive_mode || UNCLASSIFIED_MODE;
    modeTotals[m] = (modeTotals[m] || 0) + (row.total_sec || 0);
  });
  const modeKeys = Object.keys(modeTotals);

  const trace = {
    type: "pie",
    labels: modeKeys.map((m) => modeInfo(m).label),
    values: modeKeys.map((m) => modeTotals[m]),
    hole: 0.5,
    marker: {
      colors: modeKeys.map((m) => modeInfo(m).color),
    },
    textinfo: "percent",
  };

  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    showlegend: true,
    legend: { orientation: "h", y: -0.1 },
    margin: { l: 10, r: 10, t: 10, b: 10 },
    height: 380,
  };

  Plotly.newPlot("donut-chart-container", [trace], layout, { responsive: true, displayModeBar: false });
}

// Recherche GraphRAG
async function runGraphRAGSearch() {
  const input = document.getElementById("graphrag-input-query");
  const topicSel = document.getElementById("graphrag-topic-filter");
  const q = (input?.value || "").trim();
  if (!q) {
    showToast("Veuillez saisir une requête de recherche.", "warning");
    return;
  }

  const topicParam = topicSel?.value ? `&topic=${encodeURIComponent(topicSel.value)}` : "";
  const resultsContainer = document.getElementById("graphrag-results-container");
  const hop0Container = document.getElementById("graphrag-hop0-cards");
  const hop1Container = document.getElementById("graphrag-hop1-cards");
  const statsSpan = document.getElementById("graphrag-stats");
  const vizContainer = document.getElementById("graphrag-network-viz");

  try {
    showToast("Recherche GraphRAG multi-sauts en cours...", "info");
    const data = await apiGet(`/api/graphrag/search?q=${encodeURIComponent(q)}${topicParam}`);

    resultsContainer.classList.remove("hidden");
    hop0Container.innerHTML = "";
    hop1Container.innerHTML = "";
    vizContainer.innerHTML = "";

    const hop0 = data.primary_nodes || [];
    const hop1 = data.linked_neighbors || [];
    const sources = data.source_nodes || [];

    statsSpan.innerText = `${hop0.length} nœuds Hop 0 (k-NN) | ${hop1.length} voisins Hop 1 (Wikilinks) | ${sources.length} source(s) lue(s) ou vue(s)`;

    // Rendu Cartes Hop 0
    if (hop0.length === 0) {
      hop0Container.innerHTML = `<p class="text-xs text-slate-500 italic">Aucune note Hop 0 correspondante.</p>`;
    } else {
      hop0.forEach((n) => {
        const card = document.createElement("div");
        card.className = "cyber-card p-3 space-y-1.5 cursor-pointer hover:border-cyber-cyan transition";
        card.innerHTML = `
          <div class="flex items-center justify-between">
            <span class="font-bold text-slate-100 text-xs">${esc(n.title)}</span>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-cyber-cyan/20 text-cyber-cyan">${esc(n.similarity_pct)}% sim</span>
          </div>
          <div class="text-[10px] font-mono text-purple-300">#${esc(n.semantic_topic)}</div>
          <p class="text-[11px] text-slate-400 line-clamp-3 leading-relaxed">${esc(n.excerpt)}</p>
        `;
        card.onclick = () => loadAndOpenConcept(n.slug);
        hop0Container.appendChild(card);
      });
    }

    // Sources lues ou regardées (v0.7.2) : après vos fiches, similarité pondérée
    sources.forEach((n) => {
      const card = document.createElement("div");
      card.className = "cyber-card p-3 space-y-1.5 cursor-pointer hover:border-amber-400 transition";
      card.dataset.action = "open-source";
      card.dataset.slug = n.slug;
      card.innerHTML = `
          <div class="flex items-center justify-between">
            <span class="font-bold text-slate-100 text-xs">${n.source_kind === "youtube" ? "▶️" : "📚"} ${esc(n.title)}</span>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-amber-500/20 text-amber-300">${esc(n.similarity_pct)}% sim · source</span>
          </div>
          <div class="text-[10px] font-mono text-purple-300">#${esc(n.semantic_topic)}</div>
          <p class="text-[11px] text-slate-400 line-clamp-3 leading-relaxed">${esc(n.excerpt)}</p>
        `;
      hop0Container.appendChild(card);
    });

    // Rendu Cartes Hop 1
    if (hop1.length === 0) {
      hop1Container.innerHTML = `<p class="text-xs text-slate-500 italic">Aucun rebond Hop 1 détecté.</p>`;
    } else {
      hop1.forEach((n) => {
        const card = document.createElement("div");
        card.className = "cyber-card p-3 space-y-1.5 cursor-pointer hover:border-purple-400 transition";
        card.innerHTML = `
          <div class="flex items-center justify-between">
            <span class="font-bold text-slate-100 text-xs">${esc(n.title)}</span>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-purple-500/20 text-purple-300">Score: ${esc(n.score)}</span>
          </div>
          <div class="text-[10px] font-mono text-purple-300">#${esc(n.semantic_topic)}</div>
          <p class="text-[11px] text-slate-400 line-clamp-3 leading-relaxed">${esc(n.excerpt)}</p>
        `;
        card.onclick = () => loadAndOpenConcept(n.slug);
        hop1Container.appendChild(card);
      });
    }

    // Topologie Visuelle Rapide (Bulles de Nœuds)
    (data.nodes || []).forEach((nd) => {
      const bubble = document.createElement("div");
      const isHop0 = nd.type === "primary";
      bubble.className = `px-3 py-1.5 rounded-full text-xs font-mono flex items-center gap-1.5 cursor-pointer border ${
        isHop0 ? "bg-cyber-cyan/10 border-cyber-cyan/50 text-cyber-cyan hover:bg-cyber-cyan/20" : "bg-purple-900/30 border-purple-500/50 text-purple-300 hover:bg-purple-900/50"
      }`;
      const isSource = nd.type === "source";
      bubble.innerHTML = `<span>${isSource ? "📚" : isHop0 ? "🎯" : "🔗"}</span> <span>${esc(nd.label)}</span>`;
      bubble.onclick = () => (isSource ? loadAndOpenSource(nd.id.replace(/^source:/, "")) : loadAndOpenConcept(nd.id));
      vizContainer.appendChild(bubble);
    });

    showToast("Recherche GraphRAG terminée.", "success");
  } catch (err) {
    showToast(`Erreur GraphRAG : ${err.message}`, "error");
  }
}

async function loadAndOpenSource(slug) {
  try {
    const data = await apiGet(`/api/sources/${encodeURIComponent(slug)}`);
    openMarkdownModal(`Source : ${data.title}`, data.raw_markdown);
  } catch (err) {
    showToast(`Source introuvable : ${err.message}`, "error");
  }
}

async function loadAndOpenConcept(slug) {
  try {
    const data = await apiGet(`/api/concepts/${encodeURIComponent(slug)}`);
    openMarkdownModal(`Concept : ${data.title} (${slug}.md)`, data.raw_markdown);
  } catch (err) {
    showToast(`Impossible d'ouvrir le concept '${slug}' : ${err.message}`, "error");
  }
}

// =============================================================================
// VUE 3 : ARCHÉOLOGIE LONGITUDINALE
// =============================================================================

async function loadArchaeologyView() {
  try {
    const data = await apiGet("/api/telemetry/archaeology");
    window._archaeologyData = data;

    // 1. Plotly Stacked Area Chart
    renderArchaeologyAreaChart(data);

    // 2. Matrice de Pérennité Cognitive
    filterAndRenderArchaeologyTable();
  } catch (err) {
    showToast("Échec chargement archéologie cognitive", "error");
  }
}

function renderArchaeologyAreaChart(data) {
  const container = document.getElementById("archaeology-area-chart");
  if (!container || !data || !data.monthly_series) return;

  const series = data.monthly_series;
  const topics = data.topics || [];

  const months = series.map((s) => s.month);
  const traces = [];

  topics.forEach((topic) => {
    traces.push({
      x: months,
      y: series.map((s) => s[topic] || 0),
      name: topic,
      stackgroup: "one",
      type: "scatter",
      mode: "none",
    });
  });

  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { l: 40, r: 20, t: 20, b: 40 },
    height: 380,
    xaxis: { gridcolor: "#1f293d", tickangle: -45 },
    yaxis: { gridcolor: "#1f293d" },
    legend: { orientation: "h", y: -0.25 },
  };

  Plotly.newPlot("archaeology-area-chart", traces, layout, { responsive: true, displayModeBar: false });
}

function filterAndRenderArchaeologyTable() {
  const tbody = document.getElementById("archaeology-table-body");
  const filterInput = document.getElementById("archaeology-search-filter");
  const q = (filterInput?.value || "").toLowerCase().trim();
  const archetypes = window._archaeologyData?.archetypes || [];

  const filtered = q ? archetypes.filter((a) => a.topic.toLowerCase().includes(q) || a.archetype.toLowerCase().includes(q)) : archetypes;

  tbody.innerHTML = "";
  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="py-4 text-center text-slate-500 italic">Aucun sujet correspondant.</td></tr>`;
    return;
  }

  filtered.forEach((item) => {
    const tr = document.createElement("tr");
    tr.className = "hover:bg-cyber-800/40 transition";

    let badgeClass = "bg-slate-800 text-slate-300 border-slate-700";
    if (item.archetype.includes("Pilier")) badgeClass = "bg-blue-950/80 text-blue-300 border-blue-500/50";
    else if (item.archetype.includes("Passion")) badgeClass = "bg-amber-950/80 text-amber-300 border-amber-500/50";
    else if (item.archetype.includes("Émergent")) badgeClass = "bg-emerald-950/80 text-emerald-300 border-emerald-500/50";

    tr.innerHTML = `
      <td class="py-2.5 px-3 font-semibold text-slate-200">${esc(item.topic)}</td>
      <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded text-[10px] font-sans border ${badgeClass}">${esc(item.archetype)}</span></td>
      <td class="py-2.5 px-3 text-right font-bold text-cyber-cyan">${esc(item.session_count)}</td>
      <td class="py-2.5 px-3 text-slate-400">${esc(item.first_focus)}</td>
      <td class="py-2.5 px-3 text-slate-400">${esc(item.last_focus)}</td>
      <td class="py-2.5 px-3 text-right text-slate-300">${esc(item.span_days)} j</td>
      <td class="py-2.5 px-3 text-right text-slate-400">${item.total_chars.toLocaleString("fr-FR")}</td>
    `;
    tbody.appendChild(tr);
  });
}

// =============================================================================
// VUE 4 : RYTHMES CIRCADIENS & CHRONOBIOLOGIE
// =============================================================================

async function loadCircadianView() {
  try {
    const data = await apiGet("/api/telemetry/circadian");

    document.getElementById("circadian-total-events").innerText = `${(data.total_events || 0).toLocaleString("fr-FR")} horodatages`;
    // Diagnostic déduit des données par l'API (seuils explicites), plus de libellé figé (B9)
    const diag = data.diagnosis || {};
    document.getElementById("circadian-profile-label").innerText = `Profil : ${diag.label || "—"}`;
    document.getElementById("circadian-profile-desc").innerText = diag.description || "";

    // 1. Heatmap 24h x 7j
    renderCircadianHeatmap(data);

    // 2. Bar chart des Quadrants
    renderCircadianQuadrants(data.quadrants);
  } catch (err) {
    showToast("Échec chargement rythmes circadiens", "error");
  }
}

function renderCircadianHeatmap(data) {
  const container = document.getElementById("circadian-heatmap");
  if (!container || !data) return;

  const trace = {
    type: "heatmap",
    z: data.matrix,
    x: data.hours.map((h) => `${h}h`),
    y: data.days,
    colorscale: "Viridis",
  };

  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { l: 80, r: 20, t: 10, b: 30 },
    height: 310,
    xaxis: { gridcolor: "#1f293d" },
    yaxis: { gridcolor: "#1f293d" },
  };

  Plotly.newPlot("circadian-heatmap", [trace], layout, { responsive: true, displayModeBar: false });
}

function renderCircadianQuadrants(quadrants) {
  const container = document.getElementById("circadian-quadrants-chart");
  if (!container || !quadrants) return;

  const trace = {
    type: "bar",
    x: Object.keys(quadrants),
    y: Object.values(quadrants),
    marker: {
      color: ["#8b5cf6", "#38bdf8", "#10b981", "#f59e0b"],
    },
  };

  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { l: 40, r: 20, t: 10, b: 40 },
    height: 270,
    xaxis: { gridcolor: "#1f293d", tickfont: { size: 10 } },
    yaxis: { gridcolor: "#1f293d" },
  };

  Plotly.newPlot("circadian-quadrants-chart", [trace], layout, { responsive: true, displayModeBar: false });
}

// =============================================================================
// VUE 7 : ÉCHELLES, CRISTALLISATION & CYCLES D'OBSESSION (v0.6.2)
// =============================================================================

const QUADRANT_COLORS = { forge: "#38bdf8", boulimie: "#f43f5e", atelier: "#10b981", veille: "#f59e0b" };

function scalesPeriodParam() {
  const days = document.getElementById("scales-period")?.value || "";
  return days ? `?days=${encodeURIComponent(days)}` : "";
}

async function loadScalesView() {
  await Promise.all([loadScalesHierarchy(), loadScalesMatrix(), loadScalesObsessions()]);
}

async function loadScalesHierarchy() {
  try {
    const data = await apiGet(`/api/telemetry/hierarchy${scalesPeriodParam()}`);
    renderScalesSunburst(data.nodes || []);
  } catch (err) {
    showToast("Échec chargement de la carte multi-échelle", "error");
  }
}

function renderScalesSunburst(nodes) {
  const container = document.getElementById("scales-sunburst");
  if (!container) return;
  if (nodes.length === 0) {
    container.innerHTML = `<p class="text-xs text-slate-500 p-4">Aucune activité classée sur la période.</p>`;
    return;
  }
  // Nœuds identifiés par leur chemin complet (motif B6) : un même sous-domaine ou une même
  // entité sous deux parents reste distinct. Niveau 4 = mode cognitif, libellé du vocabulaire ;
  // les couleurs suivent la palette par pilier de Plotly (les enfants héritent de leur pilier).
  const trace = {
    type: "sunburst",
    ids: nodes.map((n) => n.id),
    // Plotly interprète un pseudo-HTML (<b>, <a href>) dans les libellés : on les échappe
    labels: nodes.map((n) => esc(n.level === 4 ? modeInfo(n.label).label : n.label)),
    parents: nodes.map((n) => n.parent),
    values: nodes.map((n) => n.value),
    branchvalues: "total",
    maxdepth: 3,
    insidetextorientation: "radial",
    hovertemplate: "<b>%{label}</b><br>%{value:.0f} min<br>%{percentParent:.0%} du parent<extra></extra>",
    marker: { line: { width: 1, color: "#0f172a" } },
  };
  const layout = { template: "plotly_dark", paper_bgcolor: "transparent", margin: { l: 0, r: 0, t: 0, b: 0 }, height: 540 };
  Plotly.newPlot("scales-sunburst", [trace], layout, { responsive: true, displayModeBar: false });
}

async function loadScalesMatrix() {
  try {
    const data = await apiGet(`/api/telemetry/crystallization${scalesPeriodParam()}`);
    renderScalesMatrix(data);
  } catch (err) {
    showToast("Échec chargement de la matrice de cristallisation", "error");
  }
}

function renderScalesMatrix(data) {
  const rows = data.rows || [];
  const quadrants = data.quadrants || {};
  const byQuadrant = {};
  rows.forEach((r) => (byQuadrant[r.quadrant] = byQuadrant[r.quadrant] || []).push(r));

  const traces = Object.keys(byQuadrant).map((q) => ({
    type: "scatter",
    mode: "markers+text",
    name: (quadrants[q] || q).split(" :")[0],
    x: byQuadrant[q].map((r) => r.consumption_min),
    y: byQuadrant[q].map((r) => r.crystallization_min),
    text: byQuadrant[q].map((r) => esc(r.sub_topic)),
    customdata: byQuadrant[q].map((r) => [esc(r.macro_topic), Math.round(r.ratio * 100), r.commits, r.notes_created + r.notes_enriched]),
    textposition: "top center",
    textfont: { size: 9, color: "#94a3b8" },
    hovertemplate: "<b>%{text}</b> (%{customdata[0]})<br>Consommation : %{x:.0f} min<br>Cristallisation : %{y:.0f} min<br>"
      + "Part cristallisée : %{customdata[1]} %<br>Commits : %{customdata[2]} · Fiches : %{customdata[3]}<extra></extra>",
    marker: {
      color: QUADRANT_COLORS[q] || "#64748b",
      size: byQuadrant[q].map((r) => Math.max(8, Math.min(40, Math.sqrt(r.consumption_min + r.crystallization_min) * 2))),
      opacity: 0.8,
    },
  }));
  const maxVal = Math.max(10, ...rows.map((r) => Math.max(r.consumption_min, r.crystallization_min)));
  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { l: 60, r: 20, t: 10, b: 50 },
    height: 380,
    xaxis: { title: "Consommation (min)", gridcolor: "#1f293d", rangemode: "tozero" },
    yaxis: { title: "Cristallisation (min)", gridcolor: "#1f293d", rangemode: "tozero" },
    shapes: [{ type: "line", x0: 0, y0: 0, x1: maxVal, y1: maxVal, line: { color: "#475569", dash: "dot", width: 1 } }],
    legend: { orientation: "h", y: -0.2 },
  };
  if (rows.length === 0) {
    document.getElementById("scales-matrix-chart").innerHTML = `<p class="text-xs text-slate-500 p-4">Aucune donnée sur la période.</p>`;
  } else {
    Plotly.newPlot("scales-matrix-chart", traces, layout, { responsive: true, displayModeBar: false });
  }

  const table = document.getElementById("scales-matrix-table");
  if (table) {
    table.innerHTML = Object.keys(quadrants).map((q) => {
      const items = (byQuadrant[q] || []).slice(0, 8)
        .map((r) => `<li>${esc(r.sub_topic)} <span class="text-slate-500">(${esc(r.macro_topic)}, ${Math.round(r.ratio * 100)} %)</span></li>`)
        .join("");
      return `<div class="p-2 bg-cyber-900 border border-cyber-700 rounded-lg">
        <div class="font-semibold" style="color:${QUADRANT_COLORS[q] || "#94a3b8"}">${esc(quadrants[q])}</div>
        <ul class="mt-1 space-y-0.5 text-slate-300">${items || '<li class="text-slate-500">—</li>'}</ul></div>`;
    }).join("");
  }
  const w = data.weights || {};
  const weights = document.getElementById("scales-weights");
  if (weights) {
    weights.innerText = `Entrées : exploration + média + ${w.footprint_input_min} min par recherche/vidéo + ${w.chat_turn_input_min} min par réponse d'IA. `
      + `Sorties : production active + ${w.commit_output_min} min par commit + temps des fiches créées (≤ ${w.note_created_max_min} min) `
      + `ou ${w.note_enriched_min} min par fiche enrichie + 1 min par ${w.chars_per_output_min} caractères écrits.`;
  }
}

async function loadScalesObsessions() {
  const level = document.getElementById("scales-obsession-level")?.value || "sub_topic";
  try {
    const data = await apiGet(`/api/telemetry/obsessions?level=${encodeURIComponent(level)}`);
    renderScalesObsessions(data);
  } catch (err) {
    showToast("Échec chargement des cycles d'obsession", "error");
  }
}

function renderScalesObsessions(data) {
  const summary = document.getElementById("scales-obsession-summary");
  if (summary) {
    summary.innerText = data.typical_duration_days
      ? `Courbe-type calculée sur ${data.completed_cycles} cycle(s) terminé(s) : durée médiane ${Math.round(data.typical_duration_days)} jours.`
      : "Pas encore de cycle terminé : la courbe-type apparaîtra après le premier sujet délaissé plus de 7 jours.";
  }

  const traces = Object.entries(data.series || {}).map(([name, points]) => ({
    type: "scatter",
    mode: "lines",
    name: esc(name),
    x: Object.keys(points),
    y: Object.values(points),
    line: { width: 2, shape: "spline" },
  }));
  const container = document.getElementById("scales-obsession-chart");
  if (container) {
    if (traces.length === 0) {
      container.innerHTML = `<p class="text-xs text-slate-500 p-4">Aucun cycle en cours.</p>`;
    } else {
      const layout = {
        template: "plotly_dark",
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
        margin: { l: 50, r: 20, t: 10, b: 40 },
        height: 310,
        xaxis: { gridcolor: "#1f293d" },
        yaxis: { title: "min / jour", gridcolor: "#1f293d", rangemode: "tozero" },
        legend: { orientation: "h", y: -0.25, font: { size: 9 } },
      };
      Plotly.newPlot("scales-obsession-chart", traces, layout, { responsive: true, displayModeBar: false });
    }
  }

  const tbody = document.getElementById("scales-obsession-tbody");
  if (tbody) {
    const rows = [...(data.current || []), ...(data.history || []).slice(0, 15)];
    tbody.innerHTML = rows.map((c) => `<tr class="border-b border-cyber-800 ${c.ongoing ? "text-slate-100" : "text-slate-500"}">
        <td class="py-1.5 px-3">${esc(c.key)} <span class="text-slate-500">(${esc(c.macro_topic)})</span></td>
        <td class="py-1.5 px-3 font-mono">${esc(c.start)}</td>
        <td class="py-1.5 px-3">${esc(c.duration_days)}</td>
        <td class="py-1.5 px-3">${esc(c.launch_intensity_min)}</td>
        <td class="py-1.5 px-3">${c.position != null ? `${Math.round(c.position * 100)} %` : c.ongoing ? "—" : "terminé"}</td>
        <td class="py-1.5 px-3">${esc(c.phase || (c.ongoing ? "en cours" : ""))}</td>
        <td class="py-1.5 px-3 font-mono">${esc(c.expected_end || "")}</td>
      </tr>`).join("") || `<tr><td colspan="7" class="py-3 px-3 text-slate-500">Aucun cycle détecté.</td></tr>`;
  }
}

// =============================================================================
// VUE 8 : RYTHMES SOCIAUX (v0.8.1)
// =============================================================================

const SOCIAL_VERDICTS = {
  procrastination: "Procrastination",
  validation: "Validation",
  "indépendant": "Indépendant",
  "données insuffisantes": "Données insuffisantes",
};

function formatMinutes(value) {
  if (value == null) return "—";
  return value >= 60 ? `${Math.floor(value / 60)} h ${String(Math.round(value % 60)).padStart(2, "0")}` : `${Math.round(value)} min`;
}

async function loadSocialView() {
  const days = document.getElementById("social-period")?.value || "";
  try {
    const data = await apiGet(`/api/social/overview${days ? `?days=${encodeURIComponent(days)}` : ""}`);
    renderSocialView(data);
  } catch (err) {
    showToast("Échec chargement des rythmes sociaux", "error");
  }
}

function renderSocialHeatmap(containerId, matrix, days, colorscale) {
  const layout = {
    template: "plotly_dark",
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    margin: { l: 80, r: 20, t: 10, b: 30 },
    height: 270,
  };
  const trace = { type: "heatmap", z: matrix, x: [...Array(24).keys()].map((h) => `${h}h`), y: days, colorscale };
  Plotly.newPlot(containerId, [trace], layout, { responsive: true, displayModeBar: false });
}

function renderSocialView(data) {
  const totals = data.totals || {};
  document.getElementById("social-kpi-sent").innerText = (totals.sent || 0).toLocaleString("fr-FR");
  document.getElementById("social-kpi-received").innerText = (totals.received || 0).toLocaleString("fr-FR");
  document.getElementById("social-kpi-conversations").innerText = (totals.conversations || 0).toLocaleString("fr-FR");
  const corr = data.correlation || {};
  document.getElementById("social-kpi-verdict").innerText = SOCIAL_VERDICTS[corr.verdict] || corr.verdict || "—";
  document.getElementById("social-kpi-verdict-detail").innerText = corr.same_day_r != null
    ? `r = ${corr.same_day_r} le jour même, ${corr.next_day_r ?? "—"} le lendemain · production les jours de pic : ${formatMinutes(corr.peak_days_production_min)} contre ${formatMinutes(corr.other_days_production_min)}`
    : `${corr.days || 0} jour(s) avec production mesurée (7 requis)`;

  const hm = data.heatmaps || {};
  renderSocialHeatmap("social-heatmap", hm.social || [], hm.days || [], "Viridis");
  renderSocialHeatmap("social-production-heatmap", hm.production || [], hm.days || [], "Cividis");

  const daily = data.daily || [];
  const container = document.getElementById("social-daily-chart");
  if (daily.length === 0) {
    container.innerHTML = `<p class="text-xs text-slate-500 p-4">Aucun message importé (python run_exocortex.py --ingest-social).</p>`;
  } else {
    const x = daily.map((d) => d.day);
    const phaseColors = { burst: "rgba(244,63,94,0.12)", ermite: "rgba(56,189,248,0.10)" };
    const shapes = (data.phases || []).map((p) => ({
      type: "rect", xref: "x", yref: "paper", x0: p.start, x1: p.end, y0: 0, y1: 1,
      fillcolor: phaseColors[p.phase] || "rgba(0,0,0,0)", line: { width: 0 },
    }));
    const traces = [
      { type: "bar", name: "Envoyés", x, y: daily.map((d) => d.sent), marker: { color: "#38bdf8" } },
      { type: "bar", name: "Reçus", x, y: daily.map((d) => d.received), marker: { color: "#8b5cf6" } },
      { type: "scatter", mode: "lines", name: "Production (min)", x, y: daily.map((d) => d.production_min), yaxis: "y2", line: { color: "#10b981", width: 2 } },
    ];
    const layout = {
      template: "plotly_dark", paper_bgcolor: "transparent", plot_bgcolor: "transparent", barmode: "stack",
      margin: { l: 50, r: 50, t: 10, b: 40 }, height: 300, shapes,
      yaxis: { title: "messages", gridcolor: "#1f293d" },
      yaxis2: { title: "min", overlaying: "y", side: "right", showgrid: false, rangemode: "tozero" },
      legend: { orientation: "h", y: -0.2 },
    };
    Plotly.newPlot("social-daily-chart", traces, layout, { responsive: true, displayModeBar: false });
  }
  const phases = document.getElementById("social-phases-list");
  phases.innerHTML = (data.phases || []).map((p) =>
    `<div><span class="${p.phase === "burst" ? "text-rose-400" : "text-sky-400"} font-semibold">${p.phase === "burst" ? "Burst social" : "Ermite"}</span>
     du ${esc(p.start)} au ${esc(p.end)} (${esc(p.days)} jours, ${esc(p.avg_messages)} messages/jour)</div>`).join("")
    || `<div class="text-slate-500">Aucune phase marquée sur la période.</div>`;

  const outbound = new Set(data.outbound_only_sources || []);
  const tbody = document.getElementById("social-conversations-tbody");
  tbody.innerHTML = (data.conversations || []).map((c) => {
    const onlyMine = outbound.has(c.source);
    const total = c.messages_mine + c.messages_theirs;
    const share = onlyMine ? "—" : `${Math.round((c.messages_mine / Math.max(1, total)) * 100)} %`;
    return `<tr class="border-b border-cyber-800">
      <td class="py-1.5 px-3">${esc(c.conversation_name || c.conversation_id)} <span class="text-slate-500">(${esc(c.conversation_type)})</span></td>
      <td class="py-1.5 px-3">${esc(c.source)}${onlyMine ? ' <span class="text-slate-500">· sortant</span>' : ""}</td>
      <td class="py-1.5 px-3">${esc(c.messages_mine)}</td>
      <td class="py-1.5 px-3">${onlyMine ? "—" : esc(c.messages_theirs)}</td>
      <td class="py-1.5 px-3">${share}</td>
      <td class="py-1.5 px-3">${onlyMine ? "—" : `${esc(c.initiations_mine)} / ${esc(c.initiations_theirs)}`}</td>
      <td class="py-1.5 px-3">${onlyMine ? "—" : `${formatMinutes(c.avg_reply_min_mine)} / ${formatMinutes(c.avg_reply_min_theirs)}`}</td>
      <td class="py-1.5 px-3 text-purple-300">${(c.top_sub_topics || []).map((s) => esc(s)).join(", ") || "—"}</td>
      <td class="py-1.5 px-3 font-mono">${esc((c.last_ts || "").slice(0, 10))}</td>
    </tr>`;
  }).join("") || `<tr><td colspan="9" class="py-3 px-3 text-slate-500">Aucune conversation importée.</td></tr>`;
}

// =============================================================================
// AVOCAT DU DIABLE HISTORIQUE (v0.8.3)
// =============================================================================

async function runSocraticChallenge() {
  const idea = (document.getElementById("socratic-idea-input")?.value || "").trim();
  const status = document.getElementById("socratic-status");
  const out = document.getElementById("socratic-result");
  if (idea.length < 10) {
    showToast("Décrivez l'idée en une phrase au moins.", "warning");
    return;
  }
  status.innerText = "Recherche dans votre passé et génération (26B)…";
  out.innerHTML = "";
  try {
    const data = await apiPost("/api/socratic/challenge", { idea });
    status.innerText = data.error ? data.error : `Extraits antérieurs au ${data.cutoff} mobilisés : ${(data.context || []).length}.`;
    renderSocraticChallenge(data);
  } catch (err) {
    status.innerText = "";
    showToast(`Avocat du diable indisponible : ${err.message}`, "error");
  }
}

function renderSocraticChallenge(data) {
  const out = document.getElementById("socratic-result");
  const ch = data.challenge;
  const byLabel = Object.fromEntries((data.context || []).map((c) => [c.label, c]));
  let html = "";
  if (ch) {
    html += `<div class="p-3 bg-rose-950/30 border border-rose-800/50 rounded-lg text-rose-100">${esc(ch.past_self_verdict)}</div>`;
    html += (ch.counter_arguments || []).map((a) => `
      <div class="p-3 bg-cyber-900 border border-cyber-700 rounded-lg space-y-1">
        <div class="flex justify-between gap-2"><span class="text-slate-100">${esc(a.argument)}</span>
          <span class="text-[10px] font-mono text-rose-300 shrink-0">${esc(a.strength)}</span></div>
        <div class="text-[10px] font-mono text-slate-500">${(a.sources || []).map((s) => `[${esc(s)}] ${esc((byLabel[s] || {}).date || "")}`).join(" · ")}</div>
      </div>`).join("");
    if ((ch.blind_spots || []).length) {
      html += `<div class="text-slate-300"><span class="font-semibold">Angles morts :</span><ul class="list-disc pl-5">${ch.blind_spots.map((b) => `<li>${esc(b)}</li>`).join("")}</ul></div>`;
    }
    html += `<div class="text-cyber-cyan font-semibold">❓ ${esc(ch.question)}</div>`;
  }
  if ((data.context || []).length) {
    html += `<details class="text-slate-400"><summary class="cursor-pointer">Extraits de votre passé (${data.context.length})</summary>
      <div class="space-y-1 mt-2">${data.context.map((c) => `<div><span class="font-mono text-slate-500">[${esc(c.label)}] ${esc(c.kind)} ${esc(c.date)}</span> ${esc(c.text)}</div>`).join("")}</div></details>`;
  }
  out.innerHTML = html;
}

// =============================================================================
// VUE 9 : INCUBATEUR D'IDÉES (v0.9.0)
// =============================================================================

const IDEA_KIND_LABELS = { chat: "chat IA", voice: "mémo vocal", social: "message", open_loop: "open loop" };
const IDEA_STATUS_LABELS = { inbox: "Boîte", incubation: "Incubation", promoted: "Promue", archived: "Archivée" };

async function loadIdeasView() {
  const status = document.getElementById("ideas-status-filter")?.value || "";
  try {
    const data = await apiGet(`/api/ideas${status ? `?status=${encodeURIComponent(status)}` : ""}`);
    const ideas = status ? data.ideas : data.ideas.filter((i) => i.status === "inbox" || i.status === "incubation");
    renderIdeas(ideas, data.counts || {});
  } catch (err) {
    showToast("Échec chargement de l'incubateur", "error");
  }
}

function renderIdeas(ideas, counts) {
  document.getElementById("ideas-counts").innerText = Object.entries(IDEA_STATUS_LABELS)
    .map(([k, label]) => `${label} : ${counts[k] || 0}`).join(" · ");
  const groups = {};
  ideas.forEach((idea) => {
    const macro = idea.semantic_topic || "A_Trier";
    const sub = idea.sub_topic || "Sans sous-domaine";
    ((groups[macro] = groups[macro] || {})[sub] = groups[macro][sub] || []).push(idea);
  });
  const container = document.getElementById("ideas-groups");
  const macros = Object.keys(groups).sort();
  if (macros.length === 0) {
    container.innerHTML = `<p class="text-xs text-slate-500">Aucune idée dans cette vue.</p>`;
    return;
  }
  container.innerHTML = macros.map((macro) => `
    <div class="cyber-card p-4 space-y-3">
      <h3 class="text-sm font-bold text-purple-300">#${esc(macro)}</h3>
      ${Object.keys(groups[macro]).sort().map((sub) => `
        <div class="space-y-2">
          <h4 class="text-xs font-semibold uppercase tracking-wider text-slate-400">${esc(sub)}</h4>
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">${groups[macro][sub].map(renderIdeaCard).join("")}</div>
        </div>`).join("")}
    </div>`).join("");
}

function renderIdeaCard(idea) {
  const sources = (idea.sources || []).slice(-3).map((s) =>
    `<li><span class="text-slate-500">${esc(IDEA_KIND_LABELS[s.kind] || s.kind)} · ${esc(s.date)}</span> ${esc((s.excerpt || "").slice(0, 140))}</li>`).join("");
  const actions = idea.status === "promoted"
    ? `<span class="text-[11px] text-emerald-300">Tâche ${esc(idea.promoted_task_id || "")}</span>`
    : `<button type="button" data-action="idea-socratic" data-idea-id="${esc(idea.id)}" class="px-2 py-1 rounded bg-purple-500/20 border border-purple-500/40 text-purple-200 text-[11px]">🧠 Session socratique</button>
       <button type="button" data-action="idea-promote" data-idea-id="${esc(idea.id)}" class="px-2 py-1 rounded bg-emerald-500/20 border border-emerald-500/40 text-emerald-200 text-[11px]">Promouvoir en tâche</button>
       ${idea.status !== "incubation" ? `<button type="button" data-action="idea-status" data-status="incubation" data-idea-id="${esc(idea.id)}" class="px-2 py-1 rounded bg-cyber-800 border border-cyber-700 text-slate-200 text-[11px]">Incuber</button>` : ""}
       ${idea.status !== "archived" ? `<button type="button" data-action="idea-status" data-status="archived" data-idea-id="${esc(idea.id)}" class="px-2 py-1 rounded bg-cyber-800 border border-cyber-700 text-slate-400 text-[11px]">Archiver</button>` : ""}`;
  return `
    <div class="p-3 bg-cyber-900 border border-cyber-700 rounded-lg space-y-2">
      <div class="flex justify-between gap-2">
        <span class="font-semibold text-slate-100 text-xs">${esc(idea.title)}</span>
        <span class="text-[10px] font-mono text-cyber-cyan shrink-0">${esc(IDEA_STATUS_LABELS[idea.status] || idea.status)} · ${esc(idea.mentions)}×</span>
      </div>
      <p class="text-[11px] text-slate-300">${esc(idea.pitch)}</p>
      <div class="text-[10px] text-slate-500">Depuis le ${esc(String(idea.first_seen).slice(0, 10))}, dernière mention le ${esc(String(idea.last_seen).slice(0, 10))}</div>
      <ul class="text-[10px] text-slate-400 space-y-0.5">${sources}</ul>
      <div class="flex flex-wrap gap-2">${actions}</div>
    </div>`;
}

async function copyIdeaSocraticPrompt(ideaId) {
  try {
    showToast("Préparation de la session socratique…", "info");
    const data = await apiGet(`/api/ideas/${encodeURIComponent(ideaId)}/socratic-prompt`);
    await copyToClipboard(data.prompt);
    showToast(data.with_graphrag ? "Session socratique copiée : collez-la dans votre IA." : "Session copiée (sans recherche GraphRAG : GPU occupé).", "success");
  } catch (err) {
    showToast(`Session socratique impossible : ${err.message}`, "error");
  }
}

async function promoteIdea(ideaId) {
  try {
    const res = await apiPost(`/api/ideas/${encodeURIComponent(ideaId)}/promote`, { project_id: state.activeProjectId || "exocortex" });
    showToast(`Idée promue en tâche ${res.task_id}`, "success");
    state.loadedViews.delete("kanban");
    loadIdeasView();
  } catch (err) {
    showToast(`Promotion impossible : ${err.message}`, "error");
  }
}

async function setIdeaStatus(ideaId, status) {
  try {
    await apiPost(`/api/ideas/${encodeURIComponent(ideaId)}/status`, { status });
    loadIdeasView();
  } catch (err) {
    showToast(`Mise à jour impossible : ${err.message}`, "error");
  }
}

// =============================================================================
// VUE 5 : EXPLORATEUR ÉPISTÉMIQUE (CHATS & EMPREINTES)
// =============================================================================

function loadEpistemicView() {
  loadEpistemicChats();
  loadEpistemicFootprints();
}

let _chatSearchDebounceTimer = null;
async function loadEpistemicChats() {
  const q = document.getElementById("chats-search-input")?.value || "";
  const topic = document.getElementById("chats-topic-filter")?.value || "";
  const status = document.getElementById("chats-status-filter")?.value || "";

  const container = document.getElementById("chats-list-container");
  if (!container) return;

  try {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (topic) params.set("topic", topic);
    if (status) params.set("status", status);
    params.set("limit", "50");

    const chats = await apiGet(`/api/epistemic/chats?${params.toString()}`);
    container.innerHTML = "";

    if (chats.length === 0) {
      container.innerHTML = `<p class="text-xs text-slate-500 italic p-4 text-center">Aucune session Gemini ne correspond aux critères.</p>`;
      return;
    }

    chats.forEach((s) => {
      const card = document.createElement("div");
      card.className = "cyber-card p-4 space-y-2.5 transition";

      let topics = [];
      try {
        topics = JSON.parse(s.extracted_topics_json || "[]");
      } catch (e) {}

      let notes = [];
      try {
        notes = JSON.parse(s.generated_notes_json || "[]");
      } catch (e) {}

      const topicsBadges = topics.map((t) => `<span class="px-1.5 py-0.5 rounded bg-cyber-800 text-slate-300 text-[10px] font-mono">#${esc(t)}</span>`).join(" ");

      const notesButtons = notes
        .map((n) => `<button class="text-cyber-cyan hover:underline text-[11px] font-mono mr-2" data-action="open-concept" data-slug="${esc(n)}">[[${esc(n)}]]</button>`)
        .join(" ");

      card.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="font-bold text-slate-100 text-xs">${esc((s.timestamp_start || "").slice(0, 16))}</span>
            <span class="px-2 py-0.5 rounded text-[10px] bg-cyber-blue/20 text-cyber-cyan font-mono">${esc(s.turn_count)} tours</span>
            <span class="px-2 py-0.5 rounded text-[10px] bg-cyber-800 text-slate-400 font-mono">${esc(s.user_char_count)} chars</span>
          </div>
          <div>${topicsBadges}</div>
        </div>
        <div class="text-xs text-slate-300 leading-relaxed">${esc(s.summary || "Aucun résumé cognitif")}</div>
        ${notesButtons ? `<div class="pt-1 text-xs"><span class="text-slate-500 text-[11px]">Notes liées : </span>${notesButtons}</div>` : ""}
        <div class="pt-1 flex justify-end">
          <button class="btn-cyber-ghost px-2.5 py-1 rounded text-[11px]" data-action="toggle-chat" data-session-id="${esc(s.session_id)}">
            💬 Voir les échanges
          </button>
        </div>
        <div class="chat-messages hidden space-y-2 pt-2 border-t border-cyber-700/60"></div>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    showToast("Échec recherche sessions épistémiques", "error");
  }
}

async function toggleChatMessages(sessionId, btn) {
  const container = btn.closest(".cyber-card")?.querySelector(".chat-messages");
  if (!container) return;

  if (!container.classList.contains("hidden")) {
    container.classList.add("hidden");
    btn.innerText = "💬 Voir les échanges";
    return;
  }

  btn.innerText = "Chargement...";
  try {
    const msgs = await apiGet(`/api/epistemic/chats/${encodeURIComponent(sessionId)}/messages`);
    container.innerHTML = "";

    msgs.forEach((m, idx) => {
      const turnDiv = document.createElement("div");
      turnDiv.className = "p-2.5 rounded bg-cyber-900 border border-cyber-700/60 space-y-1.5 text-xs";
      turnDiv.innerHTML = `
        <div class="font-semibold text-slate-400 flex items-center justify-between">
          <span>Tour ${idx + 1} (${esc(m.user_char_count)} chars)</span>
          <span class="font-mono text-[10px]">${esc((m.timestamp || "").slice(11, 19))}</span>
        </div>
        <div class="text-slate-200 whitespace-pre-wrap"><b class="text-cyber-cyan">Utilisateur:</b> ${esc(m.user_prompt)}</div>
        <div class="text-slate-300 whitespace-pre-wrap border-t border-cyber-700/40 pt-1.5"><b class="text-purple-400">Assistant:</b> ${esc(m.ai_response)}</div>
      `;
      container.appendChild(turnDiv);
    });

    container.classList.remove("hidden");
    btn.innerText = "Fermer les échanges";
  } catch (err) {
    showToast("Impossible de charger les messages", "error");
    btn.innerText = "💬 Voir les échanges";
  }
}

async function loadEpistemicFootprints() {
  try {
    const data = await apiGet("/api/epistemic/footprints/summary");
    const kpis = data.kpis || {};

    document.getElementById("fp-kpi-total").innerText = (kpis.total || 0).toLocaleString("fr-FR");
    document.getElementById("fp-kpi-youtube").innerText = (kpis.youtube || 0).toLocaleString("fr-FR");
    document.getElementById("fp-kpi-search").innerText = (kpis.search || 0).toLocaleString("fr-FR");
    document.getElementById("fp-kpi-clustered").innerText = (kpis.clustered || 0).toLocaleString("fr-FR");
    document.getElementById("fp-kpi-linked").innerText = (kpis.linked || 0).toLocaleString("fr-FR");

    // Top 15 Chaînes & Domaines
    const topList = document.getElementById("top-channels-list");
    if (topList) {
      topList.innerHTML = "";
      (data.top_channels_and_domains || []).forEach((c) => {
        const item = document.createElement("div");
        item.className = "flex items-center justify-between p-2 rounded bg-cyber-900 border border-cyber-700/60";
        item.innerHTML = `
          <span class="text-slate-200 font-semibold truncate max-w-xs">${esc(c.channel_or_domain)}</span>
          <div class="flex items-center gap-2">
            <span class="text-[10px] px-1.5 py-0.5 rounded bg-cyber-800 text-slate-400 font-mono">${esc(c.source)}</span>
            <span class="font-bold text-cyber-cyan font-mono">${esc(c.footprint_count)}</span>
          </div>
        `;
        topList.appendChild(item);
      });
    }

    // Burst Clusters
    const burstList = document.getElementById("burst-clusters-list");
    if (burstList) {
      burstList.innerHTML = "";
      (data.burst_clusters || []).forEach((b) => {
        const item = document.createElement("div");
        item.className = "p-2 rounded bg-cyber-900 border border-cyber-700/60 space-y-1";
        item.innerHTML = `
          <div class="flex items-center justify-between">
            <span class="font-bold text-amber-300 font-mono text-[11px]">${esc(b.cluster_id)}</span>
            <span class="text-emerald-400 font-bold">${esc(b.event_count)} événements</span>
          </div>
          <div class="text-[11px] text-slate-400 truncate">${esc(b.samples || "")}</div>
        `;
        burstList.appendChild(item);
      });
    }

    // Recherche initiale dans les empreintes
    searchFootprintsTable();
  } catch (err) {
    console.warn("Échec chargement empreintes :", err);
  }
}

async function searchFootprintsTable() {
  const q = document.getElementById("fp-search-query")?.value || "";
  const source = document.getElementById("fp-source-filter")?.value || "Toutes";
  const tbody = document.getElementById("fp-table-body");
  if (!tbody) return;

  try {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (source) params.set("source", source);
    params.set("limit", "100");

    const list = await apiGet(`/api/epistemic/footprints/search?${params.toString()}`);
    tbody.innerHTML = "";

    if (list.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" class="py-4 text-center text-slate-500 italic">Aucune empreinte correspondante.</td></tr>`;
      return;
    }

    list.forEach((fp) => {
      const tr = document.createElement("tr");
      tr.className = "hover:bg-cyber-800/40 transition";
      tr.innerHTML = `
        <td class="py-2 px-3 text-slate-400">${esc((fp.timestamp || "").slice(0, 16))}</td>
        <td class="py-2 px-3"><span class="px-1.5 py-0.5 rounded text-[10px] bg-cyber-800 text-slate-300">${esc(fp.source)}</span></td>
        <td class="py-2 px-3 text-slate-200 font-semibold">${esc(fp.channel_or_domain || "-")}</td>
        <td class="py-2 px-3 text-slate-100 max-w-sm truncate" title="${esc(fp.title_or_query)}">${esc(fp.title_or_query || "-")}</td>
        <td class="py-2 px-3 text-purple-300">${esc(fp.semantic_topic || "-")}</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    showToast("Échec recherche empreintes", "error");
  }
}

// =============================================================================
// VUE 6 : STUDIO KANBAN SOTA
// =============================================================================

async function initKanbanView() {
  try {
    const projects = await apiGet("/api/kanban/projects");
    state.projects = projects;

    const select = document.getElementById("kanban-project-select");
    if (!select) return;

    select.innerHTML = "";
    projects.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.project_id;
      opt.innerText = `${p.name} (${p.prefix})`;
      select.appendChild(opt);
    });

    state.activeProjectId = projects[0]?.project_id || "exocortex";
    select.value = state.activeProjectId;

    await loadKanbanTasks();
  } catch (err) {
    showToast("Échec initialisation Kanban", "error");
  }
}

async function loadKanbanTasks() {
  try {
    const pid = state.activeProjectId;
    const tag = document.getElementById("kanban-filter-tag")?.value || "Tous";
    const q = document.getElementById("kanban-search-input")?.value || "";

    const params = new URLSearchParams();
    params.set("project_id", pid);
    if (tag && tag !== "Tous") params.set("tag", tag);
    if (q) params.set("q", q);

    const tasks = await apiGet(`/api/kanban/tasks?${params.toString()}`);
    state.kanbanTasks = tasks;

    // Mise à jour de la liste des tags pour le filtre
    updateKanbanTagsFilter(tasks);

    // Distribution des tâches par colonne
    renderKanbanColumns(tasks);
  } catch (err) {
    showToast("Échec chargement des tâches Kanban", "error");
  }
}

function updateKanbanTagsFilter(tasks) {
  const select = document.getElementById("kanban-filter-tag");
  if (!select) return;

  const currentVal = select.value;
  const tags = new Set();
  tasks.forEach((t) => {
    if (t.component_tag) tags.add(t.component_tag);
  });

  select.innerHTML = `<option value="Tous">Tous les modules</option>`;
  Array.from(tags).sort().forEach((tag) => {
    const opt = document.createElement("option");
    opt.value = tag;
    opt.innerText = tag;
    select.appendChild(opt);
  });
  if (tags.has(currentVal)) select.value = currentVal;
}

function renderKanbanColumns(tasks) {
  const cols = {
    radar: document.querySelector('.kanban-col[data-col-status="radar"]'),
    needs_spec: document.querySelector('.kanban-col[data-col-status="needs_spec"]'),
    ready_or_progress: document.querySelector('.kanban-col[data-col-status="ready_or_progress"]'),
    done: document.querySelector('.kanban-col[data-col-status="done"]'),
  };

  const iceboxContainer = document.getElementById("icebox-cards-list");
  if (iceboxContainer) iceboxContainer.innerHTML = "";

  Object.values(cols).forEach((col) => {
    if (col) {
      const list = col.querySelector(".col-cards-list");
      if (list) list.innerHTML = "";
    }
  });

  const counts = { radar: 0, needs_spec: 0, ready_or_progress: 0, done: 0, icebox: 0 };

  tasks.forEach((task) => {
    const status = task.status;
    let targetColKey = status;
    if (status === "ready_for_agent" || status === "in_progress") {
      targetColKey = "ready_or_progress";
    }

    if (status === "icebox") {
      counts.icebox++;
      if (iceboxContainer) iceboxContainer.appendChild(createKanbanCardElement(task));
      return;
    }

    if (cols[targetColKey]) {
      counts[targetColKey]++;
      const list = cols[targetColKey].querySelector(".col-cards-list");
      if (list) list.appendChild(createKanbanCardElement(task));
    }
  });

  // Mise à jour des compteurs
  Object.keys(counts).forEach((key) => {
    if (cols[key]) {
      const badge = cols[key].querySelector(".col-count");
      if (badge) badge.innerText = counts[key];
    }
  });
}

function createKanbanCardElement(task) {
  const card = document.createElement("div");
  card.className = "kanban-card space-y-2";
  card.id = `card-${task.task_id}`;
  // Glisser-déposer entre colonnes (v0.9.1)
  card.draggable = true;
  card.dataset.taskId = task.task_id;
  card.dataset.status = task.status;

  const prioBadges = {
    1: '<span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40">P1</span>',
    2: '<span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-blue-500/20 text-blue-300 border border-blue-500/40">P2</span>',
    3: '<span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">P3</span>',
    4: '<span class="px-1.5 py-0.5 rounded text-[10px] font-bold bg-slate-700 text-slate-300">P4</span>',
  };

  let statusBadge = "";
  if (task.status === "in_progress") {
    statusBadge = '<span class="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 pulse-glow">EN COURS</span>';
  } else if (task.status === "ready_for_agent") {
    statusBadge = '<span class="px-2 py-0.5 rounded text-[10px] font-semibold bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40">PRÊT CODEUR</span>';
  }

  const tid = esc(task.task_id);
  card.innerHTML = `
    <div class="flex items-center justify-between gap-1 text-[11px]">
      <div class="flex items-center gap-1.5 font-mono font-bold text-cyber-cyan">
        <span>${tid}</span>
        ${prioBadges[task.priority] || ""}
        <span class="px-1 py-0.5 rounded text-[10px] bg-cyber-800 text-slate-400 font-sans">${esc(task.complexity)}</span>
      </div>
      <div>${statusBadge}</div>
    </div>

    <div class="font-bold text-xs text-slate-100 leading-tight">${esc(task.title)}</div>
    <div class="text-[10px] text-purple-300 font-mono">#${esc(task.component_tag || "general")}</div>

    ${task.summary_pitch ? `<p class="text-[11px] text-slate-400 line-clamp-2 leading-snug">${esc(task.summary_pitch)}</p>` : ""}

    <!-- Actions 1-Clic SOTA (délégation d'événements : aucun handler inline, CSP v0.5.2) -->
    <div class="pt-2 border-t border-cyber-700/60 flex flex-wrap items-center gap-1.5">
      <button class="btn-cyber-action px-2 py-1 rounded text-[10px] flex items-center gap-1 font-semibold" title="Copier Context-Pack haute-fidélité pour Gemini Web" data-action="copy-context-pack" data-task-id="${tid}">
        <span>📋</span> <span>Context-Pack</span>
      </button>

      <button class="btn-cyber-primary px-2 py-1 rounded text-[10px] flex items-center gap-1 font-semibold" title="Extraire le prompt codeur et basculer en cours" data-action="copy-coder-prompt" data-task-id="${tid}">
        <span>🤖</span> <span>Prompt Codeur</span>
      </button>

      ${task.spec_file_path ? `<button class="btn-cyber-ghost px-2 py-1 rounded text-[10px]" title="Consulter la spec" data-action="view-spec" data-task-id="${tid}">📄 Spec</button>` : ""}

      <!-- Sélecteur rapide de statut -->
      <select class="bg-cyber-900 border border-cyber-700 text-slate-300 text-[10px] rounded px-1.5 py-1 outline-none ml-auto" data-action="change-status" data-task-id="${tid}">
        <option value="radar" ${task.status === "radar" ? "selected" : ""}>Radar</option>
        <option value="needs_spec" ${task.status === "needs_spec" ? "selected" : ""}>Needs Spec</option>
        <option value="ready_for_agent" ${task.status === "ready_for_agent" ? "selected" : ""}>Prêt</option>
        <option value="in_progress" ${task.status === "in_progress" ? "selected" : ""}>En cours</option>
        <option value="done" ${task.status === "done" ? "selected" : ""}>Terminé</option>
        <option value="icebox" ${task.status === "icebox" ? "selected" : ""}>Frigo</option>
      </select>

      <button class="text-slate-500 hover:text-rose-400 text-xs px-1" title="Supprimer la tâche" data-action="delete-task" data-task-id="${tid}">🗑️</button>
    </div>
  `;

  return card;
}

// Actions Métier SOTA
async function copyTaskContextPack(taskId) {
  try {
    const data = await apiGet(`/api/kanban/tasks/${encodeURIComponent(taskId)}/context-pack`);
    await copyToClipboard(data.prompt);
    showToast(`Context-Pack pour ${taskId} copié ! Prêt pour Gemini Web App.`, "success");
  } catch (err) {
    showToast(`Erreur génération Context-Pack : ${err.message}`, "error");
  }
}

async function copyTaskCoderPrompt(taskId) {
  try {
    const data = await apiGet(`/api/kanban/tasks/${encodeURIComponent(taskId)}/coder-prompt?mark_in_progress=true`);
    if (!data.prompt) {
      showToast("Aucune spec ou prompt codeur attaché à ce ticket.", "warning");
      return;
    }
    await copyToClipboard(data.prompt);
    showToast(`Prompt Codeur pour ${taskId} copié ! Ticket passé 'en cours'.`, "success");
    await loadKanbanTasks();
  } catch (err) {
    showToast(`Erreur prompt codeur : ${err.message}`, "error");
  }
}

async function viewTaskSpec(taskId) {
  try {
    const task = state.kanbanTasks.find((t) => t.task_id === taskId);
    if (!task || !task.spec_file_path) {
      showToast("Aucun chemin de spec disponible.", "warning");
      return;
    }
    const coderPromptData = await apiGet(`/api/kanban/tasks/${encodeURIComponent(taskId)}/coder-prompt`);
    openMarkdownModal(`Spécification Technique : ${taskId} - ${task.title}`, coderPromptData.prompt || "# Spécification\n\nContenu non extrait.");
  } catch (err) {
    showToast(`Impossible de lire la spec : ${err.message}`, "error");
  }
}

async function changeTaskStatus(taskId, newStatus) {
  try {
    await apiPatch(`/api/kanban/tasks/${encodeURIComponent(taskId)}/status`, { status: newStatus });
    showToast(`Statut de ${taskId} mis à jour : ${newStatus}`, "info");
    await loadKanbanTasks();
  } catch (err) {
    showToast(`Échec mise à jour du statut : ${err.message}`, "error");
  }
}

async function deleteTask(taskId) {
  if (!confirm(`Confirmer la suppression de la tâche ${taskId} ?`)) return;
  try {
    await apiDelete(`/api/kanban/tasks/${encodeURIComponent(taskId)}`);
    showToast(`Tâche ${taskId} supprimée.`, "info");
    await loadKanbanTasks();
  } catch (err) {
    showToast(`Erreur suppression : ${err.message}`, "error");
  }
}

// =============================================================================
// INITIALISATION DES ÉVÉNEMENTS & DOM LOADED
// =============================================================================

/**
 * Délégation d'événements pour les éléments générés dynamiquement (v0.5.2, D2) :
 * remplace les attributs onclick/onchange inline, interdits par la Content-Security-Policy.
 */
// Statut posé par un dépôt dans une colonne (la colonne « prêt / en cours » reçoit « prêt »)
const KANBAN_DROP_STATUS = { radar: "radar", needs_spec: "needs_spec", ready_or_progress: "ready_for_agent", done: "done" };

function bindKanbanDragAndDrop() {
  document.addEventListener("dragstart", (e) => {
    const card = e.target.closest?.(".kanban-card[draggable='true']");
    if (!card) return;
    e.dataTransfer.setData("text/plain", card.dataset.taskId);
    e.dataTransfer.effectAllowed = "move";
    card.classList.add("dragging");
  });
  document.addEventListener("dragend", (e) => {
    e.target.closest?.(".kanban-card")?.classList.remove("dragging");
    document.querySelectorAll(".kanban-col.drop-target").forEach((c) => c.classList.remove("drop-target"));
  });
  document.addEventListener("dragover", (e) => {
    const col = e.target.closest?.(".kanban-col[data-col-status]");
    if (!col) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    document.querySelectorAll(".kanban-col.drop-target").forEach((c) => c !== col && c.classList.remove("drop-target"));
    col.classList.add("drop-target");
  });
  document.addEventListener("drop", (e) => {
    const col = e.target.closest?.(".kanban-col[data-col-status]");
    if (!col) return;
    e.preventDefault();
    col.classList.remove("drop-target");
    const taskId = e.dataTransfer.getData("text/plain");
    const target = KANBAN_DROP_STATUS[col.dataset.colStatus];
    const card = document.getElementById(`card-${taskId}`);
    const current = card?.dataset.status;
    // Déposer une carte « en cours » dans sa propre colonne ne la ramène pas à « prêt »
    if (!taskId || !target || current === target || (col.dataset.colStatus === "ready_or_progress" && current === "in_progress")) return;
    changeTaskStatus(taskId, target);
  });
}

async function quickAddKanbanTask(input) {
  const title = (input.value || "").trim();
  if (!title) return;
  try {
    await apiPost("/api/kanban/tasks", { project_id: state.activeProjectId, title });
    input.value = "";
    showToast("Tâche ajoutée au Radar.", "success");
    await loadKanbanTasks();
  } catch (err) {
    showToast(`Échec création tâche : ${err.message}`, "error");
  }
}

function bindDelegatedActions() {
  document.addEventListener("click", (e) => {
    const el = e.target.closest("[data-action]");
    if (!el || el.tagName === "SELECT") return;
    const { action, taskId, slug, sessionId } = el.dataset;
    switch (action) {
      case "open-concept":
        loadAndOpenConcept(slug);
        break;
      case "open-source":
        loadAndOpenSource(slug);
        break;
      case "idea-promote":
        promoteIdea(el.dataset.ideaId);
        break;
      case "idea-socratic":
        copyIdeaSocraticPrompt(el.dataset.ideaId);
        break;
      case "idea-status":
        setIdeaStatus(el.dataset.ideaId, el.dataset.status);
        break;
      case "toggle-chat":
        toggleChatMessages(sessionId, el);
        break;
      case "copy-context-pack":
        copyTaskContextPack(taskId);
        break;
      case "copy-coder-prompt":
        copyTaskCoderPrompt(taskId);
        break;
      case "view-spec":
        viewTaskSpec(taskId);
        break;
      case "delete-task":
        deleteTask(taskId);
        break;
    }
  });
  document.addEventListener("change", (e) => {
    const el = e.target.closest("[data-action='change-status']");
    if (el) changeTaskStatus(el.dataset.taskId, el.value);
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  bindDelegatedActions();
  bindKanbanDragAndDrop();
  try {
    await loadVocabulary();
  } catch (err) {
    showToast("Vocabulaire de l'API indisponible", "warning");
  }

  // 1. Initialisation Bandeau & Statut
  updateSystemStatus();
  setInterval(updateSystemStatus, 10000);

  // 2. Boutons d'Action Rapides Topbar
  document.getElementById("btn-open-bootloader")?.addEventListener("click", () => {
    openMarkdownModal("00_BOOTLOADER_DEMAIN.md — Priorités & Context Bootloader", state.bootloaderContent || "# Bootloader\n\nAucune consigne active.");
  });

  document.getElementById("btn-trigger-consolidate")?.addEventListener("click", async () => {
    try {
      showToast("Lancement de la consolidation nocturne...", "info");
      const res = await apiPost("/api/system/trigger-consolidate", {});
      showToast(res.message, "success");
    } catch (err) {
      showToast(`Erreur déclenchement consolidation : ${err.message}`, "error");
    }
  });

  document.getElementById("btn-trigger-drive")?.addEventListener("click", async () => {
    try {
      showToast("Compilation des méga-documents Google Drive...", "info");
      const res = await apiPost("/api/system/trigger-drive-compile", {});
      showToast("4 méga-documents compilés avec succès dans Vault_Data/Google_Drive_Sync/", "success");
    } catch (err) {
      showToast(`Erreur compilation Drive : ${err.message}`, "error");
    }
  });

  // 3. Navigation par Onglets
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchView(btn.dataset.view);
    });
  });

  // Événements Vue 7 : Échelles & Cycles (v0.6.2)
  document.getElementById("scales-period")?.addEventListener("change", () => {
    loadScalesHierarchy();
    loadScalesMatrix();
  });
  document.getElementById("scales-obsession-level")?.addEventListener("change", loadScalesObsessions);
  document.getElementById("social-period")?.addEventListener("change", loadSocialView);
  document.getElementById("btn-socratic-challenge")?.addEventListener("click", runSocraticChallenge);
  document.getElementById("ideas-status-filter")?.addEventListener("change", loadIdeasView);
  document.getElementById("kanban-quick-add")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") quickAddKanbanTask(e.target);
  });

  // 4. Événements Vue 1 : Chronologie
  document.getElementById("timeline-date-select")?.addEventListener("change", (e) => {
    state.selectedDate = e.target.value;
    loadTimelineForDate(state.selectedDate);
  });
  document.getElementById("btn-refresh-timeline")?.addEventListener("click", () => {
    if (state.selectedDate) loadTimelineForDate(state.selectedDate);
  });
  document.getElementById("timeline-search-filter")?.addEventListener("input", filterAndRenderTimelineTable);

  // 5. Événements Vue 2 : Cartographie & GraphRAG
  document.getElementById("btn-run-graphrag")?.addEventListener("click", runGraphRAGSearch);
  document.getElementById("graphrag-input-query")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") runGraphRAGSearch();
  });

  // 6. Événements Vue 3 : Archéologie
  document.getElementById("archaeology-search-filter")?.addEventListener("input", filterAndRenderArchaeologyTable);

  // 7. Événements Vue 5 : Épistémique
  document.getElementById("epistemic-tab-chats")?.addEventListener("click", () => {
    document.getElementById("epistemic-panel-chats").classList.remove("hidden");
    document.getElementById("epistemic-panel-footprints").classList.add("hidden");
    document.getElementById("epistemic-tab-chats").className = "px-3 py-1 text-xs rounded font-medium bg-cyber-blue/30 text-cyber-cyan border border-cyber-blue/50";
    document.getElementById("epistemic-tab-footprints").className = "px-3 py-1 text-xs rounded font-medium text-slate-400 hover:text-slate-200";
  });
  document.getElementById("epistemic-tab-footprints")?.addEventListener("click", () => {
    document.getElementById("epistemic-panel-chats").classList.add("hidden");
    document.getElementById("epistemic-panel-footprints").classList.remove("hidden");
    document.getElementById("epistemic-tab-footprints").className = "px-3 py-1 text-xs rounded font-medium bg-cyber-blue/30 text-cyber-cyan border border-cyber-blue/50";
    document.getElementById("epistemic-tab-chats").className = "px-3 py-1 text-xs rounded font-medium text-slate-400 hover:text-slate-200";
  });

  document.getElementById("chats-search-input")?.addEventListener("input", () => {
    clearTimeout(_chatSearchDebounceTimer);
    _chatSearchDebounceTimer = setTimeout(loadEpistemicChats, 250);
  });
  document.getElementById("chats-topic-filter")?.addEventListener("change", loadEpistemicChats);
  document.getElementById("chats-status-filter")?.addEventListener("change", loadEpistemicChats);
  document.getElementById("fp-search-query")?.addEventListener("input", searchFootprintsTable);
  document.getElementById("fp-source-filter")?.addEventListener("change", searchFootprintsTable);

  // 8. Événements Vue 6 : Kanban
  document.getElementById("kanban-project-select")?.addEventListener("change", (e) => {
    state.activeProjectId = e.target.value;
    loadKanbanTasks();
  });
  document.getElementById("kanban-filter-tag")?.addEventListener("change", loadKanbanTasks);
  document.getElementById("kanban-search-input")?.addEventListener("input", loadKanbanTasks);

  document.getElementById("btn-toggle-icebox")?.addEventListener("click", () => {
    const sec = document.getElementById("kanban-icebox-section");
    if (sec) sec.classList.toggle("hidden");
  });

  // Modale Nouveau Projet
  document.getElementById("btn-new-project-modal")?.addEventListener("click", () => {
    document.getElementById("modal-new-project")?.classList.remove("hidden");
  });
  document.getElementById("btn-close-modal-proj")?.addEventListener("click", () => {
    document.getElementById("modal-new-project")?.classList.add("hidden");
  });
  document.getElementById("btn-cancel-proj")?.addEventListener("click", () => {
    document.getElementById("modal-new-project")?.classList.add("hidden");
  });
  document.getElementById("btn-save-proj")?.addEventListener("click", async () => {
    const name = document.getElementById("new-proj-name")?.value.trim();
    const pid = document.getElementById("new-proj-id")?.value.trim();
    const prefix = document.getElementById("new-proj-prefix")?.value.trim();
    const repo = document.getElementById("new-proj-repo")?.value.trim();
    const desc = document.getElementById("new-proj-desc")?.value.trim();

    if (!name || !pid || !prefix) {
      showToast("Nom, Slug et Préfixe sont obligatoires.", "warning");
      return;
    }

    try {
      await apiPost("/api/kanban/projects", {
        project_id: pid,
        name: name,
        prefix: prefix,
        repo_path: repo || null,
        description: desc || "",
      });
      showToast(`Projet '${name}' créé !`, "success");
      document.getElementById("modal-new-project")?.classList.add("hidden");
      await initKanbanView();
    } catch (err) {
      showToast(`Échec création projet : ${err.message}`, "error");
    }
  });

  // Modale Nouvelle Tâche
  document.getElementById("btn-new-task-modal")?.addEventListener("click", () => {
    document.getElementById("modal-new-task")?.classList.remove("hidden");
  });
  document.getElementById("btn-close-modal-task")?.addEventListener("click", () => {
    document.getElementById("modal-new-task")?.classList.add("hidden");
  });
  document.getElementById("btn-cancel-task")?.addEventListener("click", () => {
    document.getElementById("modal-new-task")?.classList.add("hidden");
  });
  document.getElementById("btn-save-task")?.addEventListener("click", async () => {
    const title = document.getElementById("new-task-title")?.value.trim();
    const tag = document.getElementById("new-task-tag")?.value.trim();
    const prio = parseInt(document.getElementById("new-task-priority")?.value, 10);
    const cplx = document.getElementById("new-task-complexity")?.value;
    const status = document.getElementById("new-task-status")?.value;
    const pitch = document.getElementById("new-task-pitch")?.value.trim();

    if (!title) {
      showToast("Le titre de la tâche est obligatoire.", "warning");
      return;
    }

    try {
      await apiPost("/api/kanban/tasks", {
        project_id: state.activeProjectId,
        title: title,
        component_tag: tag || "general",
        priority: prio,
        complexity: cplx,
        initial_status: status,
        summary_pitch: pitch,
      });
      showToast("Tâche créée avec succès !", "success");
      document.getElementById("modal-new-task")?.classList.add("hidden");
      document.getElementById("new-task-title").value = "";
      document.getElementById("new-task-pitch").value = "";
      await loadKanbanTasks();
    } catch (err) {
      showToast(`Échec création tâche : ${err.message}`, "error");
    }
  });

  // Modale Ingestion Spec Markdown
  document.getElementById("btn-open-ingest-modal")?.addEventListener("click", () => {
    const taskSelect = document.getElementById("ingest-target-task");
    if (taskSelect) {
      taskSelect.innerHTML = `<option value="">Détection automatique (via frontmatter YAML ou titre H1)</option>`;
      (state.kanbanTasks || []).forEach((t) => {
        const opt = document.createElement("option");
        opt.value = t.task_id;
        opt.innerText = `${t.task_id} — ${t.title}`;
        taskSelect.appendChild(opt);
      });
    }
    document.getElementById("modal-ingest-spec")?.classList.remove("hidden");
  });
  document.getElementById("btn-close-modal-ingest")?.addEventListener("click", () => {
    document.getElementById("modal-ingest-spec")?.classList.add("hidden");
  });
  document.getElementById("btn-cancel-ingest")?.addEventListener("click", () => {
    document.getElementById("modal-ingest-spec")?.classList.add("hidden");
  });
  document.getElementById("btn-submit-ingest")?.addEventListener("click", async () => {
    const targetTaskId = document.getElementById("ingest-target-task")?.value || null;
    const rawMarkdown = document.getElementById("ingest-spec-content")?.value.trim();

    if (!rawMarkdown) {
      showToast("Le contenu de la spec ne peut pas être vide.", "warning");
      return;
    }

    try {
      const updated = await apiPost("/api/kanban/specs/ingest", {
        raw_markdown: rawMarkdown,
        target_task_id: targetTaskId,
      });
      showToast(`Spec ingérée pour ${updated.task_id} ! Statut: ready_for_agent.`, "success");
      document.getElementById("modal-ingest-spec")?.classList.add("hidden");
      document.getElementById("ingest-spec-content").value = "";
      await loadKanbanTasks();
    } catch (err) {
      showToast(`Erreur ingestion spec : ${err.message}`, "error");
    }
  });

  // Fermeture Modale Markdown
  document.getElementById("btn-close-modal-markdown")?.addEventListener("click", closeMarkdownModal);
  document.getElementById("btn-copy-modal-raw")?.addEventListener("click", async () => {
    if (state.modalRawMarkdown) {
      await copyToClipboard(state.modalRawMarkdown);
      showToast("Markdown brut copié dans le presse-papier.", "success");
    }
  });

  // 9. Écouteurs Vue 10 : Compilateur Topologique & Coutures (S4_T02)
  document.getElementById("btn-compiler-refresh")?.addEventListener("click", () => loadCompilerFrame());
  document.getElementById("btn-compiler-compare")?.addEventListener("click", () => loadCompilerDeltaAndIsomorphisms());
  document.getElementById("compiler-seams-status-filter")?.addEventListener("change", () => loadCompilerSeams());
  document.getElementById("btn-compiler-capture-snapshot")?.addEventListener("click", async () => {
    try {
      const snap = await apiPost("/api/v2/compiler/snapshots", { trigger_type: "manual", notes: "Capture manuelle Web GUI" });
      showToast(`Snapshot CPU ${snap.snapshot_id} capturé (${snap.node_count} nœuds).`, "success");
      await loadCompilerSnapshotsAndDelta();
    } catch (err) {
      showToast(`Échec capture snapshot : ${err.message}`, "error");
    }
  });

  // 10. Démarrage Vue par Défaut
  switchView("timeline");
});

// =============================================================================
// VUE 10 : COMPILATEUR TOPOLOGIQUE, RADAR K<=3, DELTA & ISOMORPHISMES (S4_T02)
// =============================================================================

async function loadCompilerView() {
  await Promise.all([
    loadCompilerFrame(),
    loadCompilerSnapshotsAndDelta(),
    loadCompilerSeams(),
  ]);
}

function _varianceBandClass(variance) {
  const v = Number(variance || 0);
  if (v >= 0.25) return { card: "variance-high", badge: "bg-rose-500/20 text-rose-300", label: "tension forte" };
  if (v >= 0.12) return { card: "variance-medium", badge: "bg-amber-500/20 text-amber-300", label: "variance modérée" };
  return { card: "variance-low", badge: "bg-emerald-500/20 text-emerald-300", label: "cohésif" };
}

async function loadCompilerFrame() {
  const summaryEl = document.getElementById("compiler-radar-summary");
  const container = document.getElementById("compiler-radar-container");
  if (!container) return;

  const branch = (document.getElementById("compiler-branch-input")?.value || "").trim();
  const query = (document.getElementById("compiler-query-input")?.value || "").trim();
  const qs = new URLSearchParams();
  if (branch) qs.set("branch", branch);
  if (query) qs.set("query", query);
  const url = `/api/v2/compiler/frame${qs.toString() ? `?${qs.toString()}` : ""}`;

  try {
    const frame = await apiGet(url);
    const posture = frame.differential?.posture || "synthese_nuancee";
    if (summaryEl) {
      summaryEl.textContent = `Branche: ${frame.active_branch} | K=${frame.budget_k} | I_eff=${Number(frame.i_eff).toFixed(2)} | Posture: ${posture}${frame.hot_dissonance ? " | DISSONANCE À CHAUD" : ""}`;
    }

    const axes = Array.isArray(frame.active_axes) ? frame.active_axes : [];
    if (!axes.length) {
      container.innerHTML = `<div class="col-span-3 text-xs text-slate-400 italic py-4">Aucun axe actif exposé pour cette requête (état initial propre).</div>`;
      return;
    }

    container.innerHTML = "";
    axes.forEach((ax) => {
      const band = _varianceBandClass(ax.variance);
      const muPct = Math.round(((Math.max(-1, Math.min(1, Number(ax.mu || 0))) + 1) / 2) * 100);
      const children = Array.isArray(ax.children) ? ax.children : [];

      const card = document.createElement("div");
      card.className = `compiler-axis-card ${band.card} space-y-2.5`;
      card.innerHTML = `
        <div class="flex items-start justify-between gap-2">
          <div>
            <div class="text-xs font-bold text-slate-100 font-mono">${esc(ax.axis_id)}</div>
            <div class="text-[11px] text-slate-400">Niveau ${esc(ax.level)} | Δθ=${esc(Number(ax.delta_theta || 0).toFixed(2))}</div>
          </div>
          <span class="text-[10px] font-mono px-2 py-0.5 rounded ${band.badge}">${esc(band.label)} (σ²=${esc(Number(ax.variance || 0).toFixed(2))})</span>
        </div>
        <div class="space-y-1">
          <div class="flex justify-between text-[10px] font-mono text-slate-400">
            <span>-1.0</span>
            <span class="text-cyber-cyan font-semibold">μ=${esc(Number(ax.mu || 0).toFixed(2))}</span>
            <span>+1.0</span>
          </div>
          <div class="compiler-polarity-track">
            <div class="compiler-polarity-fill bg-cyber-cyan" style="left: ${Math.min(50, muPct)}%; width: ${Math.max(4, Math.abs(muPct - 50))}%;"></div>
          </div>
        </div>
      `;

      if (children.length > 0) {
        const toggleBtn = document.createElement("button");
        toggleBtn.type = "button";
        toggleBtn.className = "btn-cyber-ghost px-2 py-1 rounded text-[11px] w-full text-left";
        toggleBtn.textContent = `▾ Déplier ${children.length} sous-axe(s)`;
        const childBox = document.createElement("div");
        childBox.className = "space-y-1.5 pt-1 border-t border-cyber-700/60";
        children.forEach((ch) => {
          const row = document.createElement("div");
          row.className = "flex items-center justify-between text-[11px] font-mono text-slate-300";
          row.innerHTML = `<span>• ${esc(ch.axis_id)}</span><span class="text-cyber-cyan">μ=${esc(Number(ch.mu || 0).toFixed(2))}</span>`;
          childBox.appendChild(row);
        });
        toggleBtn.addEventListener("click", () => {
          childBox.classList.toggle("hidden");
        });
        card.appendChild(toggleBtn);
        card.appendChild(childBox);
      }

      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="col-span-3 text-xs text-rose-300">Erreur chargement radar : ${esc(err.message)}</div>`;
  }
}

async function loadCompilerSnapshotsAndDelta() {
  const t1Sel = document.getElementById("compiler-t1-select");
  const t2Sel = document.getElementById("compiler-t2-select");
  const deltaEl = document.getElementById("compiler-delta-container");
  const isoEl = document.getElementById("compiler-iso-container");

  try {
    const snapshots = await apiGet("/api/v2/compiler/snapshots");
    if (t1Sel && t2Sel) {
      t1Sel.innerHTML = "";
      t2Sel.innerHTML = "";
      if (!snapshots.length) {
        t1Sel.innerHTML = `<option value="">Aucun snapshot encore créé</option>`;
        t2Sel.innerHTML = `<option value="">Aucun snapshot encore créé</option>`;
      } else {
        snapshots.forEach((s) => {
          const label = `${s.snapshot_id} (${String(s.created_at || "").slice(0, 10)} • ${s.trigger_type})`;
          const opt1 = document.createElement("option");
          opt1.value = s.snapshot_id;
          opt1.textContent = label;
          const opt2 = opt1.cloneNode(true);
          t1Sel.appendChild(opt1);
          t2Sel.appendChild(opt2);
        });
        t2Sel.value = snapshots[0].snapshot_id;
        t1Sel.value = snapshots.length >= 2 ? snapshots[1].snapshot_id : snapshots[0].snapshot_id;
      }
    }

    if (snapshots.length < 2) {
      if (deltaEl) {
        deltaEl.innerHTML = `<div class="text-xs text-slate-400 italic py-2">Aucun snapshot encore créé (ou un seul disponible). Capturez au moins deux snapshots pour afficher la timeline ΔP t1 → t2.</div>`;
      }
      if (isoEl) {
        isoEl.innerHTML = `<div class="text-xs text-slate-400 italic py-2">Aucun pont d'isomorphisme disponible sans paire de snapshots.</div>`;
      }
      return;
    }

    await loadCompilerDeltaAndIsomorphisms();
  } catch (err) {
    if (deltaEl) deltaEl.innerHTML = `<div class="text-xs text-rose-300">Erreur chargement snapshots : ${esc(err.message)}</div>`;
  }
}

async function loadCompilerDeltaAndIsomorphisms() {
  const t1 = document.getElementById("compiler-t1-select")?.value || "";
  const t2 = document.getElementById("compiler-t2-select")?.value || "";
  const deltaEl = document.getElementById("compiler-delta-container");
  const isoEl = document.getElementById("compiler-iso-container");

  const qs = new URLSearchParams();
  if (t1) qs.set("t1", t1);
  if (t2) qs.set("t2", t2);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";

  try {
    const [report, isos] = await Promise.all([
      apiGet(`/api/v2/compiler/delta${suffix}`),
      apiGet(`/api/v2/compiler/isomorphisms${suffix}`),
    ]);

    if (deltaEl) {
      const drifted = Array.isArray(report.drifted_branches) ? report.drifted_branches : [];
      const emerged = Array.isArray(report.emerged_branches) ? report.emerged_branches : [];
      const dormant = Array.isArray(report.dormant_branches) ? report.dormant_branches : [];

      if (!drifted.length && !emerged.length && !dormant.length) {
        deltaEl.innerHTML = `<div class="text-xs text-slate-400 italic py-2">Aucune déformation significative détectée entre ${esc(report.snapshot_t1 || "t1")} et ${esc(report.snapshot_t2 || "t2")}.</div>`;
      } else {
        const rowsHtml = drifted
          .map(
            (b) => `
              <div class="p-3 rounded-lg bg-cyber-900/70 border border-cyber-700/70 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <span class="font-mono font-semibold text-cyber-cyan">${esc(b.node_path)}</span>
                  <span class="text-slate-400 ml-2">axe principal : ${esc(b.primary_shifted_axis || "—")}</span>
                </div>
                <div class="font-mono text-[11px] flex items-center gap-3">
                  <span class="text-amber-300">‖Δ‖=${esc(Number(b.branch_drift_norm || 0).toFixed(2))}</span>
                  <span class="text-slate-300">cos=${esc(Number(b.cosine_stability || 1).toFixed(2))}</span>
                  <span class="text-slate-400">Δcroyances=${esc(b.belief_count_delta)}</span>
                </div>
              </div>
            `
          )
          .join("");
        const badges = [];
        if (emerged.length) badges.push(`<span class="text-[11px] font-mono text-emerald-300">Émergentes : ${esc(emerged.join(", "))}</span>`);
        if (dormant.length) badges.push(`<span class="text-[11px] font-mono text-slate-400">Dormantes : ${esc(dormant.join(", "))}</span>`);
        deltaEl.innerHTML = `${rowsHtml}${badges.length ? `<div class="flex flex-wrap gap-3 pt-1">${badges.join("")}</div>` : ""}`;
      }
    }

    if (isoEl) {
      const alerts = Array.isArray(isos) ? isos : [];
      if (!alerts.length) {
        isoEl.innerHTML = `<div class="text-xs text-slate-400 italic py-2">Aucun transfert par isomorphisme détecté sur cette paire de snapshots.</div>`;
      } else {
        isoEl.innerHTML = alerts
          .map(
            (a) => `
              <div class="p-3 rounded-lg bg-cyber-900/70 border border-cyber-blue/40 space-y-1 text-xs">
                <div class="flex items-center justify-between gap-2 font-mono">
                  <span class="text-slate-100">${esc(a.source_branch)} → <span class="text-cyber-cyan">${esc(a.target_branch)}</span></span>
                  <span class="px-2 py-0.5 rounded text-[10px] ${a.confidence === "high" ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300"}">${esc(a.confidence)} (${esc(Number(a.cosine_similarity || 0).toFixed(2))})</span>
                </div>
                <div class="text-[11px] text-slate-400 font-mono">Axe partagé : ${esc(a.shared_axis_id || "—")} | Preuves : ${esc((a.supporting_evidence_ids || []).join(", ") || "aucune")}</div>
              </div>
            `
          )
          .join("");
      }
    }
  } catch (err) {
    if (deltaEl) deltaEl.innerHTML = `<div class="text-xs text-rose-300">Erreur calcul delta : ${esc(err.message)}</div>`;
  }
}

async function loadCompilerSeams() {
  const container = document.getElementById("compiler-seams-container");
  if (!container) return;
  const statusVal = document.getElementById("compiler-seams-status-filter")?.value || "";
  const url = statusVal ? `/api/v2/compiler/seams?status=${encodeURIComponent(statusVal)}` : "/api/v2/compiler/seams";

  try {
    const seams = await apiGet(url);
    if (!Array.isArray(seams) || !seams.length) {
      container.innerHTML = `<div class="text-xs text-slate-400 italic py-2">Aucune couture enregistrée pour ce filtre.</div>`;
      return;
    }

    container.innerHTML = "";
    seams.forEach((seam) => {
      const card = document.createElement("div");
      card.className = "p-3 rounded-lg bg-cyber-900/70 border border-cyber-700/80 space-y-2 text-xs";
      card.innerHTML = `
        <div class="flex items-center justify-between gap-2">
          <span class="font-mono font-semibold text-amber-300">${esc(seam.seam_type)}</span>
          <span class="font-mono text-[11px] text-slate-400">${esc(seam.status)} | Δθ=${esc(Number(seam.delta_theta || 0).toFixed(2))}</span>
        </div>
        <div class="text-slate-200 font-mono text-[11px]">${esc(seam.source_branch)}${seam.target_branch ? ` → ${esc(seam.target_branch)}` : ""} (axe : ${esc(seam.axis_id || "—")})</div>
      `;

      const actions = document.createElement("div");
      actions.className = "flex items-center gap-2";
      [
        { status: "acknowledged", label: "Reconnaître" },
        { status: "resolved", label: "Résoudre" },
      ].forEach((act) => {
        if (seam.status === act.status) return;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn-cyber-ghost px-2.5 py-1 rounded text-[11px]";
        btn.textContent = act.label;
        btn.addEventListener("click", async () => {
          try {
            await apiPatch(`/api/v2/compiler/seams/${encodeURIComponent(seam.seam_id)}`, { status: act.status });
            showToast(`Couture ${seam.seam_id} passée à ${act.status}.`, "success");
            await loadCompilerSeams();
          } catch (err) {
            showToast(`Erreur mise à jour couture : ${err.message}`, "error");
          }
        });
        actions.appendChild(btn);
      });
      if (actions.childElementCount > 0) card.appendChild(actions);
      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="text-xs text-rose-300">Erreur chargement coutures : ${esc(err.message)}</div>`;
  }
}

