---
ticket_id: "S4_T02"
sprint: "sprint_04_integration_v096_audit"
epic: "Command Center FastAPI & Vues Coutures"
title: "Endpoints FastAPI (/api/v2/compiler/*) et vues Coutures / Delta / Isomorphisme dans src/web_gui/"
status: "planned"
priority: "P1"
complexity: "L"
depends_on:
  - "S3_T04"
  - "S4_T01"
target_modules:
  - "src/api/server.py"
  - "src/api/compiler_routes.py"
  - "src/web_gui/index.html"
  - "src/web_gui/app.js"
  - "src/web_gui/styles.css"
vram_budget: "0 Mo VRAM"
---

# S4_T02 — Endpoints FastAPI & vue des coutures dans `src/web_gui/`

## 1. Objectif
Exposer les capacités du Compilateur de Contexte Topologique et du Moteur Différentiel dans le **Command Center Web FastAPI** (`src/api/` + `src/web_gui/`), interface principale unique (remplacement définitif de `ui_streamlit/`), à travers des endpoints versionnés `/api/v2/compiler/*` et 3 sous-vues interactives :
1. **Radar des Méta-Axes ($K \le 3$) :** polarité $\mu_Z$, code couleur piloté par la variance interne $\sigma_Z^2$, et dépliage interactif vers les sous-axes enfants.
2. **Timeline d'Actualisation ($\Delta P_{t_1 \to t_2}$) :** sélecteur de deux `tree_snapshots` affichant le classement des branches par norme de déformation $\|\vec{\Delta}_B\|_2$.
3. **Ponts d'Isomorphisme & Coutures Ouvertes :** liste des alertes $\text{Iso}(B \to B')$ et des coutures (`seams_log`) avec action de reconnaissance (`acknowledged` / `resolved`).

## 2. Contrats & Signatures

### Endpoints FastAPI (`APIRouter(prefix="/api/v2/compiler")`)
```text
GET  /api/v2/compiler/frame?branch=<path>&query=<q>   -> CompiledCognitiveFrame (0 Mo VRAM, lecture seule)
GET  /api/v2/compiler/snapshots                        -> List[SnapshotRunRecord]
POST /api/v2/compiler/snapshots                        -> SnapshotSummary (protégé par jeton local_auth)
GET  /api/v2/compiler/delta?t1=<id>&t2=<id>            -> MacroParallaxReport
GET  /api/v2/compiler/isomorphisms?t1=<id>&t2=<id>     -> List[IsomorphismAlert]
GET  /api/v2/compiler/seams?status=open                -> List[SeamEventRecord]
PATCH /api/v2/compiler/seams/{seam_id}                 -> SeamEventRecord (statut validé Enum + local_auth)
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** aucun endpoint `/api/v2/compiler/*` n'invoque Ollama, `llama-server` ni ne prend `vram.lock`.
- **Sécurité locale (`v0.5.2` / `v0.9.4`) :**
  - Écoute exclusive sur `127.0.0.1`, contrôle `Host`, rejet `Sec-Fetch-Site: cross-site` (`403`), CORS restreint.
  - Toutes les routes d'écriture (`POST /snapshots`, `PATCH /seams/{id}`) exigent le jeton `local_auth` (`TOKEN_HEADER`).
  - **Zéro XSS :** tout texte affiché dans `src/web_gui/app.js` est échappé (`textContent` / fonction d'échappement existante) sous la Content-Security-Policy existante (aucun script inline ni CDN non épinglé).
- **Confidentialité :** aucun chemin système interne ni contenu privé non sollicité exposé sur une origine tierce.
- **Herméticité tests :** tests via `TestClient(app)` sur base temporaire (`exo_env`), `Vault_Data/` intact.

## 4. Critères d'Acceptation
- [ ] Tous les endpoints `/api/v2/compiler/*` répondent avec des schémas Pydantic stricts et valident les statuts (`422` sur statut de couture inconnu).
- [ ] `POST /snapshots` et `PATCH /seams/{id}` renvoient `401`/`403` sans jeton local ou sur requête inter-site (`Sec-Fetch-Site: cross-site`).
- [ ] Les 3 sous-vues dans `src/web_gui/` (Radar $K \le 3$, Timeline $\Delta P_{t_1 \to t_2}$, Ponts d'isomorphisme) sont câblées sur l'API réelle avec gestion propre de l'état vide (« aucun snapshot encore créé »).
- [ ] Tests de contrat API ↔ `app.js` ajoutés (motif `test_v054`) vérifiant que chaque route appelée dans `app.js` existe dans FastAPI et que chaque clé JSON lue correspond au schéma Pydantic.
- [ ] Dépréciation de `src/dashboard/app.py` (Streamlit) documentée (aucune nouvelle vue ajoutée dans Streamlit).

## 5. Critères de Sortie pour l'Audit
- 100 % des tests de contrat API ↔ `app.js` et des tests de sécurité (`403` cross-site, `401` sans jeton, 0 interpolation `innerHTML` non échappée) passent sur CPU.
- Latence API `/api/v2/compiler/frame` `< 60 ms` (p95 CPU) reportée dans `audit/RESULTS_TEMPLATE.md`.
