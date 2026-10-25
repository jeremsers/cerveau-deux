/**
 * Exocortex Cognitive Telemetry - Capture étendue (v0.7.0, lecteur DOM v0.7.1, YouTube v0.7.2).
 * Injecté sur toutes les pages http(s), mais INERTE tant que l'utilisateur n'a pas activé la
 * capture étendue dans la fenêtre de l'extension : le script demande d'abord l'état au service
 * worker et s'arrête là si la capture est désactivée, en pause, la fenêtre privée, ou la page sur
 * la liste noire (domaines sensibles, termes du titre). Aucun écouteur n'est posé avant ce feu vert.
 *
 * Une fois actif : engagement réel (temps au premier plan avec activité, défilement maximal,
 * vitesse de défilement), surlignages (sélection tenue plus de 2 s, ou copiée) et, après une
 * minute de lecture active, contenu principal de la page extrait localement par Readability.js
 * (Mozilla, Apache 2.0, embarqué dans l'extension : aucune requête externe).
 * Sur YouTube : intervalles de la vidéo réellement vus, vitesse, pauses et, une fois la vidéo
 * vraiment regardée (70 % ou 10 min continues), transcription lue depuis la piste de sous-titres
 * que le lecteur a chargée (requête vers youtube.com, comme le lecteur), sinon les sous-titres affichés.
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
    // ------------------------------------------------------------------
    // YouTube « Deep Watch » (v0.7.2) : intervalles réellement vus et transcription
    // ------------------------------------------------------------------
    if (/(^|\.)youtube\.com$/.test(location.hostname)) startYouTubeWatch(config);
  }

  function youTubeVideoId() {
    const fromQuery = new URLSearchParams(location.search).get("v");
    if (fromQuery && /^[A-Za-z0-9_-]{11}$/.test(fromQuery)) return fromQuery;
    const shorts = location.pathname.match(/^\/shorts\/([A-Za-z0-9_-]{11})/);
    return shorts ? shorts[1] : null;
  }

  function mergeIntervals(intervals) {
    const sorted = intervals.slice().sort((a, b) => a[0] - b[0]);
    const out = [];
    for (const [s, e] of sorted) {
      if (out.length && s <= out[out.length - 1][1] + 0.5) out[out.length - 1][1] = Math.max(out[out.length - 1][1], e);
      else out.push([s, e]);
    }
    return out;
  }

  function startYouTubeWatch(config) {
    const deepPct = config.youtube_deep_watch_pct || 70;
    const deepSec = config.youtube_deep_watch_min_sec || 600;
    const maxChars = config.youtube_transcript_max_chars || 150000;
    const languages = config.youtube_transcript_languages || ["fr", "en"];
    const flushMs = (config.engagement_flush_sec || 60) * 1000;
    let watch = null;

    function newWatch(videoId) {
      return {
        id: newPageSessionId(),
        videoId,
        url: location.href,
        intervals: [],
        lastTime: null,
        wasPlaying: false,
        pauses: 0,
        seeks: 0,
        runSec: 0,
        maxRunSec: 0,
        rate: 1,
        duration: 0,
        captions: [],
        lastCaption: "",
        transcriptSent: false,
        lastFlushedWatched: -1,
      };
    }

    function watchedSec() {
      return mergeIntervals(watch.intervals).reduce((acc, [s, e]) => acc + (e - s), 0);
    }

    function videoMeta() {
      const title = (document.querySelector("h1.ytd-watch-metadata, h1.title") || {}).innerText || document.title.replace(/ - YouTube$/, "");
      const channel = (document.querySelector("ytd-channel-name a, #owner #channel-name a") || {}).innerText || "";
      return { title: (title || "").trim().slice(0, 300), channel: channel.trim().slice(0, 200) };
    }

    function flushWatch() {
      if (!watch || watch.duration <= 0) return;
      const watched = watchedSec();
      if (watched < 5 || Math.round(watched) === watch.lastFlushedWatched) return;
      watch.lastFlushedWatched = Math.round(watched);
      const meta = videoMeta();
      chrome.runtime.sendMessage({
        action: "VIDEO_WATCH",
        payload: {
          watch_session_id: watch.id,
          video_id: watch.videoId,
          url: watch.url,
          title: meta.title,
          channel: meta.channel,
          duration_sec: Math.round(watch.duration),
          watched_sec: Math.round(watched),
          watched_pct: Math.min(100, Math.round((watched / watch.duration) * 1000) / 10),
          max_continuous_sec: Math.round(watch.maxRunSec),
          playback_rate: watch.rate,
          pauses: watch.pauses,
          seeks: watch.seeks,
        },
      });
    }

    function requestCaptionTracks() {
      return new Promise((resolve) => {
        const nonce = newPageSessionId();
        const onMessage = (event) => {
          if (event.source !== window || !event.data || event.data.type !== "EXO_CAPTIONS" || event.data.nonce !== nonce) return;
          window.removeEventListener("message", onMessage);
          resolve(event.data);
        };
        window.addEventListener("message", onMessage);
        window.postMessage({ type: "EXO_GET_CAPTIONS", nonce }, location.origin);
        setTimeout(() => {
          window.removeEventListener("message", onMessage);
          resolve(null);
        }, 3000);
      });
    }

    async function fetchTimedText(videoId) {
      const answer = await requestCaptionTracks();
      if (!answer || answer.videoId !== videoId || !Array.isArray(answer.tracks)) return null;
      // Seules les pistes timedtext de youtube.com sont acceptées (la page pourrait forger la réponse)
      const tracks = answer.tracks.filter((t) => typeof t.baseUrl === "string" && t.baseUrl.startsWith("https://www.youtube.com/api/timedtext"));
      const rank = (t) => {
        const lang = languages.findIndex((l) => (t.languageCode || "").toLowerCase().startsWith(l));
        return (lang === -1 ? 99 : lang) * 2 + (t.kind === "asr" ? 1 : 0);
      };
      tracks.sort((a, b) => rank(a) - rank(b));
      for (const track of tracks.slice(0, 2)) {
        try {
          const res = await fetch(`${track.baseUrl}&fmt=json3`, { credentials: "include" });
          if (!res.ok) continue;
          const data = await res.json();
          const text = (data.events || [])
            .map((ev) => (ev.segs || []).map((s) => s.utf8 || "").join(""))
            .join(" ")
            .replace(/\s+/g, " ")
            .trim();
          if (text.length >= 200) return { text, language: track.languageCode || "", source: "timedtext" };
        } catch (e) {}
      }
      return null;
    }

    async function sendTranscript() {
      watch.transcriptSent = true;
      flushWatch();
      let transcript = await fetchTimedText(watch.videoId);
      if (!transcript && watch.captions.join(" ").length >= 200) {
        transcript = { text: watch.captions.join(" "), language: "", source: "dom_captions" };
      }
      if (!transcript) return;
      const meta = videoMeta();
      chrome.runtime.sendMessage({
        action: "TRANSCRIPT",
        payload: {
          video_id: watch.videoId,
          url: watch.url,
          title: meta.title,
          channel: meta.channel,
          language: transcript.language,
          source: transcript.source,
          text: transcript.text.slice(0, maxChars),
        },
      });
    }

    setInterval(() => {
      const videoId = youTubeVideoId();
      if (!watch || watch.videoId !== videoId) {
        flushWatch();
        watch = videoId ? newWatch(videoId) : null;
      }
      if (!watch) return;
      const video = document.querySelector("video.html5-main-video") || document.querySelector("video");
      if (!video) return;
      if (isFinite(video.duration) && video.duration > 0) watch.duration = video.duration;
      watch.rate = video.playbackRate || 1;
      const playing = !video.paused && !video.ended;
      const t = video.currentTime;
      if (playing) {
        const expected = 1.0 * watch.rate;
        if (watch.lastTime !== null && t > watch.lastTime && t - watch.lastTime <= expected + 1.5) {
          watch.intervals.push([watch.lastTime, t]);
          if (watch.intervals.length > 400) watch.intervals = mergeIntervals(watch.intervals);
          watch.runSec += 1;
          watch.maxRunSec = Math.max(watch.maxRunSec, watch.runSec);
        } else if (watch.lastTime !== null) {
          watch.seeks += 1;
          watch.runSec = 0;
        }
        // Sous-titres affichés : repli si la piste timedtext n'est pas lisible
        const caption = Array.from(document.querySelectorAll(".ytp-caption-segment")).map((n) => n.textContent).join(" ").trim();
        if (caption && caption !== watch.lastCaption && watch.captions.length < 5000) {
          watch.captions.push(caption);
          watch.lastCaption = caption;
        }
      } else if (watch.wasPlaying) {
        watch.pauses += 1;
        watch.runSec = 0;
      }
      watch.wasPlaying = playing;
      watch.lastTime = t;

      if (!watch.transcriptSent && watch.duration > 0) {
        const pct = (watchedSec() / watch.duration) * 100;
        if (pct >= deepPct || watch.maxRunSec >= deepSec) sendTranscript();
      }
    }, 1000);

    setInterval(flushWatch, flushMs);
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") flushWatch();
    });
    window.addEventListener("pagehide", flushWatch);
  }
})();
