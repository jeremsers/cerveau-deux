/**
 * Exocortex - Pont YouTube en monde MAIN (v0.7.2).
 * Le script de capture (monde isolé) ne voit pas les objets JavaScript de la page. Ce pont ne fait
 * qu'une chose : sur demande (message de la même fenêtre), il renvoie la liste des pistes de
 * sous-titres que le lecteur YouTube a déjà chargée (URL timedtext, langue, type). Il ne lit ni
 * n'envoie rien d'autre, et ne contacte aucun serveur.
 */

(function () {
  "use strict";

  function captionTracks() {
    let response = null;
    try {
      const player = document.getElementById("movie_player");
      response = player && typeof player.getPlayerResponse === "function" ? player.getPlayerResponse() : null;
    } catch (e) {}
    if (!response) response = window.ytInitialPlayerResponse || null;
    const tracks =
      (response && response.captions && response.captions.playerCaptionsTracklistRenderer &&
        response.captions.playerCaptionsTracklistRenderer.captionTracks) || [];
    const videoId = response && response.videoDetails ? response.videoDetails.videoId : null;
    return {
      videoId,
      tracks: tracks.map((t) => ({
        baseUrl: t.baseUrl,
        languageCode: t.languageCode,
        kind: t.kind || "",
      })),
    };
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window || !event.data || event.data.type !== "EXO_GET_CAPTIONS") return;
    window.postMessage({ type: "EXO_CAPTIONS", nonce: event.data.nonce, ...captionTracks() }, window.location.origin);
  });
})();
