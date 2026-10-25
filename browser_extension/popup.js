/**
 * Exocortex - Fenêtre de l'extension (v0.7.0) : interrupteur de capture étendue et pause d'une heure.
 * L'état vit dans chrome.storage.local ; le service worker met le badge à jour.
 */

const PAUSE_MS = 60 * 60 * 1000;
const DEFAULTS = { captureEnabled: false, pausedUntil: 0 };

async function render() {
  const state = await chrome.storage.local.get(DEFAULTS);
  const paused = state.pausedUntil > Date.now();
  const status = document.getElementById("status");
  document.getElementById("capture-toggle").checked = !!state.captureEnabled;
  document.getElementById("resume-btn").disabled = !paused;
  if (paused) {
    const until = new Date(state.pausedUntil).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    status.textContent = `En pause jusqu'à ${until} : aucune télémétrie.`;
    status.className = "status paused";
  } else if (state.captureEnabled) {
    status.textContent = "Capture étendue active.";
    status.className = "status on";
  } else {
    status.textContent = "Onglets et échanges IA seulement.";
    status.className = "status";
  }
}

document.getElementById("capture-toggle").addEventListener("change", async (e) => {
  await chrome.storage.local.set({ captureEnabled: e.target.checked });
  render();
});

document.getElementById("pause-btn").addEventListener("click", async () => {
  await chrome.storage.local.set({ pausedUntil: Date.now() + PAUSE_MS });
  render();
});

document.getElementById("resume-btn").addEventListener("click", async () => {
  await chrome.storage.local.set({ pausedUntil: 0 });
  render();
});

render();
