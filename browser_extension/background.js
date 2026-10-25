/**
 * Exocortex Cognitive Telemetry - Background Service Worker (Manifest V3).
 * Surveille les transitions d'onglets actifs et transmet les échanges IA
 * vers le récepteur local 127.0.0.1:8502.
 *
 * v0.7.0 : interrupteur de capture étendue et pause (chrome.storage.local), badge d'état,
 * liste noire servie par le récepteur et appliquée AVANT tout envoi, jamais en navigation privée.
 */

const RECEIVER_BASE_URL = "http://127.0.0.1:8502";
const TOKEN_HEADER = "X-Exocortex-Token";
const STATE_DEFAULTS = { captureEnabled: false, pausedUntil: 0 };
const CONFIG_TTL_MS = 10 * 60 * 1000;

// Débounce pour éviter d'envoyer trop de requêtes lors d'un zapping rapide
let lastSentUrl = null;
let lastSentTime = 0;

// Jeton partagé avec le récepteur (v0.5.2) : le récepteur ne le remet qu'à une origine d'extension
let receiverToken = null;

// Configuration de capture servie par le récepteur (v0.7.0)
let extensionConfig = null;
let extensionConfigAt = 0;

async function fetchReceiverToken() {
  const res = await fetch(`${RECEIVER_BASE_URL}/auth/token`);
  if (!res.ok) throw new Error(`Jeton refusé (${res.status})`);
  receiverToken = (await res.json()).token;
  return receiverToken;
}

/**
 * Requête authentifiée vers le récepteur ; renouvelle le jeton une fois en cas de 401
 * (fichier de jeton recréé côté démon).
 */
async function receiverFetch(path, options = {}) {
  const send = async () =>
    fetch(`${RECEIVER_BASE_URL}${path}`, {
      ...options,
      headers: { ...(options.headers || {}), [TOKEN_HEADER]: receiverToken || (await fetchReceiverToken()) },
    });
  let res = await send();
  if (res.status === 401) {
    await fetchReceiverToken();
    res = await send();
  }
  return res;
}

async function postToReceiver(path, payload) {
  return receiverFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

// =============================================================================
// ÉTAT DE CAPTURE, BADGE ET LISTE NOIRE (v0.7.0)
// =============================================================================

async function getCaptureState() {
  const s = await chrome.storage.local.get(STATE_DEFAULTS);
  return { captureEnabled: !!s.captureEnabled, paused: s.pausedUntil > Date.now(), pausedUntil: s.pausedUntil };
}

async function refreshBadge() {
  const s = await getCaptureState();
  const text = s.paused ? "II" : s.captureEnabled ? "ON" : "";
  await chrome.action.setBadgeText({ text });
  await chrome.action.setBadgeBackgroundColor({ color: s.paused ? "#b45309" : "#0e7490" });
  if (s.paused) chrome.alarms.create("exocortex-resume", { when: s.pausedUntil + 500 });
}

chrome.storage.onChanged.addListener(() => refreshBadge());
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "exocortex-resume") refreshBadge();
});
chrome.runtime.onStartup.addListener(() => refreshBadge());
chrome.runtime.onInstalled.addListener(() => refreshBadge());

async function getExtensionConfig() {
  if (extensionConfig && Date.now() - extensionConfigAt < CONFIG_TTL_MS) return extensionConfig;
  const res = await receiverFetch("/config");
  if (!res.ok) throw new Error(`Configuration indisponible (${res.status})`);
  extensionConfig = await res.json();
  extensionConfigAt = Date.now();
  return extensionConfig;
}

function foldText(text) {
  return String(text || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Même règle que le récepteur : domaine sensible (ou sous-domaine), ou terme de la liste noire en mot entier. */
function isBlockedPage(url, title, config) {
  let host = "";
  try {
    host = new URL(url).hostname.toLowerCase();
  } catch (e) {
    return true;
  }
  const domains = (config && config.sensitive_domains) || [];
  if (domains.some((d) => host === d.toLowerCase() || host.endsWith(`.${d.toLowerCase()}`))) return true;
  const folded = foldText(title);
  return ((config && config.title_blacklist) || []).some((term) =>
    new RegExp(`(^|[^a-z0-9])${escapeRegExp(foldText(term))}([^a-z0-9]|$)`).test(folded)
  );
}

/**
 * Feu vert de la capture étendue pour un onglet : capture activée, pas de pause, pas de
 * navigation privée, configuration obtenue (récepteur joignable) et page hors liste noire.
 */
async function extendedCaptureVerdict(tab, url, title) {
  if (!tab || tab.incognito) return { active: false };
  const state = await getCaptureState();
  if (!state.captureEnabled || state.paused) return { active: false };
  try {
    const config = await getExtensionConfig();
    if (isBlockedPage(url || tab.url, title || tab.title, config)) return { active: false };
    return { active: true, config };
  } catch (e) {
    return { active: false };
  }
}

// =============================================================================
// TÉLÉMÉTRIE DES ONGLETS ET DES ÉCHANGES IA
// =============================================================================

/**
 * Transmet l'onglet actif au récepteur local.
 */
async function sendActiveTabTelemetry(tab) {
  if (!tab || !tab.url || tab.incognito) return;
  if ((await getCaptureState()).paused) return;

  const url = tab.url;
  // Ignorer les protocoles internes de navigation
  if (
    url.startsWith("chrome://") ||
    url.startsWith("chrome-extension://") ||
    url.startsWith("edge://") ||
    url.startsWith("about:") ||
    url.startsWith("brave://")
  ) {
    return;
  }

  const now = Date.now();
  if (url === lastSentUrl && now - lastSentTime < 3000) {
    return;
  }

  try {
    const domain = new URL(url).hostname;
    const payload = {
      url: url,
      title: tab.title || "",
      domain: domain,
      h1: "",
    };

    const res = await postToReceiver("/telemetry/tab", payload);

    if (res.ok || res.status === 204) {
      lastSentUrl = url;
      lastSentTime = now;
    }
  } catch (err) {
    // Le démon local n'est pas nécessairement démarré : silence radio
  }
}

/**
 * Transmet un tour de conversation IA (Gemini, Claude, ChatGPT) au récepteur local.
 */
async function sendChatTurnTelemetry(turnData) {
  try {
    if ((await getCaptureState()).paused) return;
    await postToReceiver("/telemetry/chat_turn", turnData);
  } catch (err) {
    // Silence radio si récepteur éteint
  }
}

/** Envoie une capture étendue (engagement, surlignage) après un nouveau contrôle du feu vert. */
async function sendExtendedCapture(path, tab, payload) {
  try {
    const verdict = await extendedCaptureVerdict(tab, payload.url, payload.title);
    if (verdict.active) await postToReceiver(path, payload);
  } catch (err) {
    // Silence radio si récepteur éteint
  }
}

// Événement 1 : Changement d'onglet actif
chrome.tabs.onActivated.addListener(async (activeInfo) => {
  try {
    const tab = await chrome.tabs.get(activeInfo.tabId);
    await sendActiveTabTelemetry(tab);
  } catch (e) {}
});

// Événement 2 : Navigation ou rafraîchissement d'onglet
chrome.tabs.onUpdated.addListener(async (tabId, changeInfo, tab) => {
  if (changeInfo.status === "complete" && tab.active) {
    await sendActiveTabTelemetry(tab);
  }
});

// Événement 3 : Messages reçus des Content Scripts
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || !message.action) return false;

  if (message.action === "NEW_CHAT_TURN") {
    if (!(sender.tab && sender.tab.incognito)) sendChatTurnTelemetry(message.payload);
    sendResponse({ status: "acknowledged" });
  } else if (message.action === "ACTIVE_TAB_HEADING") {
    if (sender.tab && sender.tab.active && !sender.tab.incognito) {
      const payload = {
        url: sender.tab.url,
        title: sender.tab.title || "",
        h1: message.h1 || "",
        domain: new URL(sender.tab.url).hostname,
      };
      getCaptureState().then((s) => {
        if (!s.paused) postToReceiver("/telemetry/tab", payload).catch(() => {});
      });
    }
    sendResponse({ status: "acknowledged" });
  } else if (message.action === "GET_CAPTURE_STATE") {
    // Réponse asynchrone : le script de capture reste inerte tant qu'il n'a pas reçu active=true
    extendedCaptureVerdict(sender.tab, message.url, message.title).then(sendResponse);
    return true;
  } else if (message.action === "ENGAGEMENT") {
    sendExtendedCapture("/telemetry/engagement", sender.tab, message.payload || {});
    sendResponse({ status: "acknowledged" });
  } else if (message.action === "HIGHLIGHT") {
    sendExtendedCapture("/telemetry/highlight", sender.tab, message.payload || {});
    sendResponse({ status: "acknowledged" });
  } else if (message.action === "PAGE_CONTENT") {
    sendExtendedCapture("/telemetry/page_content", sender.tab, message.payload || {});
    sendResponse({ status: "acknowledged" });
  } else if (message.action === "VIDEO_WATCH") {
    sendExtendedCapture("/telemetry/video_watch", sender.tab, message.payload || {});
    sendResponse({ status: "acknowledged" });
  } else if (message.action === "TRANSCRIPT") {
    sendExtendedCapture("/telemetry/transcript", sender.tab, message.payload || {});
    sendResponse({ status: "acknowledged" });
  }
  return false;
});
