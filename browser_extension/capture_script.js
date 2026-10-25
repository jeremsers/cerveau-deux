/**
 * Exocortex Cognitive Telemetry - Capture étendue (v0.7.0, lecteur DOM v0.7.1).
 * Injecté sur toutes les pages http(s), mais INERTE tant que l'utilisateur n'a pas activé la
 * capture étendue dans la fenêtre de l'extension : le script demande d'abord l'état au service
 * worker et s'arrête là si la capture est désactivée, en pause, la fenêtre privée, ou la page sur
 * la liste noire (domaines sensibles, termes du titre). Aucun écouteur n'est posé avant ce feu vert.
 *
 * Une fois actif : engagement réel (temps au premier plan avec activité, défilement maximal,
 * vitesse de défilement), surlignages (sélection tenue plus de 2 s, ou copiée) et, après une
 * minute de lecture active, contenu principal de la page extrait localement par Readability.js
 * (Mozilla, Apache 2.0, embarqué dans l'extension : aucune requête externe).
 */

(function () {
  "use strict";

  if (window.top !== window) return;

  chrome.runtime.sendMessage({ action: "GET_CAPTURE_STATE", url: location.href, title: document.title }, (resp) => {
    if (chrome.runtime.lastError || !resp || !resp.active) return; // inerte
    startCapture(resp.config || {});
  });

  function newPageSessionId() {
    return (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}${Math.random()}`).replace(/[^A-Za-z0-9]/g, "").slice(0, 32);
  }

  function startCapture(config) {
    const idleMs = (config.engagement_idle_sec || 90) * 1000;
    const flushMs = (config.engagement_flush_sec || 60) * 1000;
    const holdMs = config.highlight_hold_ms || 2000;
    const maxChars = config.highlight_max_chars || 2000;
    const contentMinActiveMs = (config.page_content_min_active_sec || 60) * 1000;
    const contentMinChars = config.page_content_min_chars || 500;
    const contentMaxChars = config.page_content_max_chars || 100000;

    // ------------------------------------------------------------------
    // Engagement réel
    // ------------------------------------------------------------------
    let page = null;
    let lastInput = Date.now();
    let lastFlushedMs = 0;

    function resetPage() {
      page = {
        id: newPageSessionId(),
        url: location.href,
        activeMs: 0,
        maxScrollPct: 0,
        scrollDist: 0,
        scrollTimeMs: 0,
        lastScrollY: window.scrollY,
        lastScrollAt: 0,
        contentSent: false,
      };
      lastFlushedMs = 0;
      updateScroll();
    }

    function mediaPlaying() {
      return Array.from(document.querySelectorAll("video, audio")).some((m) => !m.paused && !m.ended);
    }

    function updateScroll() {
      const doc = document.documentElement;
      const height = Math.max(doc.scrollHeight, document.body ? document.body.scrollHeight : 0);
      if (height > 0) {
        const pct = Math.min(100, ((window.scrollY + window.innerHeight) / height) * 100);
        page.maxScrollPct = Math.max(page.maxScrollPct, pct);
      }
    }

    function flushEngagement() {
      if (!page || page.activeMs < 5000 || page.activeMs === lastFlushedMs) return;
      lastFlushedMs = page.activeMs;
      const speed = page.scrollTimeMs > 0 ? page.scrollDist / (page.scrollTimeMs / 1000) : 0;
      chrome.runtime.sendMessage({
        action: "ENGAGEMENT",
        payload: {
          page_session_id: page.id,
          url: page.url,
          title: document.title,
          active_sec: Math.round(page.activeMs / 1000),
          max_scroll_pct: Math.round(page.maxScrollPct * 10) / 10,
          scroll_speed_px_s: Math.round(speed),
        },
      });
    }

    ["mousemove", "keydown", "wheel", "touchstart", "pointerdown"].forEach((evt) =>
      window.addEventListener(evt, () => (lastInput = Date.now()), { passive: true })
    );

    window.addEventListener("scroll", () => {
      const now = Date.now();
      lastInput = now;
      const delta = Math.abs(window.scrollY - page.lastScrollY);
      // Seuls les défilements continus (< 1 s entre deux événements) entrent dans la vitesse
      if (page.lastScrollAt && now - page.lastScrollAt < 1000) {
        page.scrollDist += delta;
        page.scrollTimeMs += now - page.lastScrollAt;
      }
      page.lastScrollY = window.scrollY;
      page.lastScrollAt = now;
      updateScroll();
    }, { passive: true });

    setInterval(() => {
      // Navigation interne d'une application monopage : nouvelle visite
      if (location.href !== page.url) {
        flushEngagement();
        resetPage();
      }
      const foreground = document.visibilityState === "visible" && document.hasFocus();
      if (foreground && (Date.now() - lastInput < idleMs || mediaPlaying())) {
        page.activeMs += 1000;
      }
      if (!page.contentSent && page.activeMs >= contentMinActiveMs) {
        page.contentSent = true;
        sendPageContent();
      }
    }, 1000);

    // ------------------------------------------------------------------
    // Lecteur DOM (v0.7.1) : une seule extraction par visite, sur une copie du document
    // ------------------------------------------------------------------
    function sendPageContent() {
      if (typeof Readability !== "function") return;
      let article = null;
      try {
        article = new Readability(document.cloneNode(true), { charThreshold: contentMinChars }).parse();
      } catch (e) {
        return;
      }
      const text = article && article.textContent ? article.textContent.replace(/[ \t]+/g, " ").replace(/\n\s*\n+/g, "\n\n").trim() : "";
      if (text.length < contentMinChars) return;
      chrome.runtime.sendMessage({
        action: "PAGE_CONTENT",
        payload: {
          url: page.url,
          title: (article.title || document.title || "").slice(0, 300),
          byline: (article.byline || "").slice(0, 200),
          site_name: (article.siteName || "").slice(0, 200),
          excerpt: (article.excerpt || "").slice(0, 500),
          text: text.slice(0, contentMaxChars),
        },
      });
    }

    setInterval(flushEngagement, flushMs);
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") flushEngagement();
    });
    window.addEventListener("pagehide", flushEngagement);

    resetPage();

    // ------------------------------------------------------------------
    // Surlignages
    // ------------------------------------------------------------------
    const sentHighlights = new Set();
    let holdTimer = null;

    function selectionInEditable(sel) {
      const node = sel && sel.anchorNode;
      const el = node && (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement);
      if (el && el.closest("input, textarea, select, [contenteditable=''], [contenteditable='true']")) return true;
      const active = document.activeElement;
      return !!active && /^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName);
    }

    function contextOf(sel) {
      const node = sel && sel.anchorNode;
      const el = node && (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement);
      const block = el && el.closest("p, li, blockquote, pre, td, dd, h1, h2, h3, h4, figcaption, article, section, div");
      return block ? (block.innerText || "").trim().slice(0, maxChars) : "";
    }

    function sendHighlight(text, trigger, sel) {
      const key = text.toLowerCase();
      if (sentHighlights.has(key)) return;
      sentHighlights.add(key);
      chrome.runtime.sendMessage({
        action: "HIGHLIGHT",
        payload: {
          url: location.href,
          title: document.title,
          text: text.slice(0, maxChars),
          context: contextOf(sel),
          trigger,
          page_session_id: page.id,
        },
      });
    }

    document.addEventListener("selectionchange", () => {
      clearTimeout(holdTimer);
      const sel = window.getSelection();
      const text = sel ? sel.toString().trim() : "";
      if (text.length < 20 || selectionInEditable(sel)) return;
      holdTimer = setTimeout(() => {
        const now = window.getSelection();
        if (now && now.toString().trim() === text) sendHighlight(text, "hold", now);
      }, holdMs);
    });

    document.addEventListener("copy", () => {
      const sel = window.getSelection();
      const text = sel ? sel.toString().trim() : "";
      if (text.length >= 3 && !selectionInEditable(sel)) sendHighlight(text, "copy", sel);
    });
  }
})();
