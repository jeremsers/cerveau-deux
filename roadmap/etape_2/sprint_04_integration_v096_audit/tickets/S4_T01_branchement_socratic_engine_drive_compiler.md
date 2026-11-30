---
ticket_id: "S4_T01"
sprint: "sprint_04_integration_v096_audit"
epic: "Intégration Socrate & Drive Anti-Hystérésis"
title: "Branchement socratic_engine.py (challenge_idea v2) et drive_compiler.py (bloc dynamique anti-hystérésis)"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S3_T02"
  - "S3_T03"
  - "S3_T04"
target_modules:
  - "src/consolidators/socratic_engine.py"
  - "src/consolidators/drive_compiler.py"
  - "src/mcp/exocortex_mcp_server.py"
vram_budget: "0 Mo VRAM (compilation) ; LLM aval uniquement sur invocation explicite"
---

# S4_T01 — Branchement `socratic_engine.py` & `drive_compiler.py`

## 1. Objectif
Connecter les sorties du Compilateur de Contexte Topologique et du Moteur Différentiel aux deux consommateurs clés de `cerveau-deux v0.9.6` :
1. **`socratic_engine.py` (`challenge_idea` v2) :** remplacer le retrieval plat par la consommation directe du `CompiledCognitiveFrame` (axes $K \le 3$, couture $|\Delta\theta|$, croyance historique `belief_id` à $t_1$ vs position à $t_2$, alertes d'isomorphisme) pour formuler des contre-arguments chirurgicaux.
2. **`drive_compiler.py` (anti-hystérésis) :** annexer dans `Profil_Cognitif.md` (et l'export `00_CORE_IDENTITE_ET_STYLE.md`) un bloc balisé dynamique **`## [Dérives & Coutures Actives (Top-3)]`** reflétant le dernier delta $t_1 \to t_2$ sans jamais écraser les sections manuelles de l'utilisateur.

## 2. Contrats & Signatures

```python
# src/consolidators/socratic_engine.py
def build_socratic_differential_context(
    idea_text: str,
    compiler: ExocortexContextCompiler,
    snapshot_manager: SnapshotManager,
    exclude_topics: Optional[Sequence[str]] = None,
) -> Tuple[CompiledCognitiveFrame, str]: ...  # (frame, en-tête compilé pur CPU)

# src/consolidators/drive_compiler.py
DYNAMIC_SEAMS_START = "<!-- exo:section:derives_coutures:start -->"
DYNAMIC_SEAMS_END = "<!-- exo:section:derives_coutures:end -->"

def render_active_seams_block(
    macro_report: MacroParallaxReport,
    isomorphisms: Sequence[IsomorphismAlert],
    top_axes: Sequence[AxisProjectionState],
    exclude_topics: Sequence[str],
    max_items: int = 3,
) -> str: ...

def update_cognitive_profile_seams_section(
    profile_path: Path,
    seams_block: str,
) -> bool: ...  # écriture atomique, préserve 100% du contenu hors balises
```

## 3. Invariants Stricts
- **`0 Mo VRAM` en compilation et export Drive :** `build_socratic_differential_context` et `render_active_seams_block` n'appellent jamais le LLM ni le GPU ; seul le rendu dialectique final de `challenge_idea` (optionnel en mode CPU) peut invoquer le LLM en aval sous `vram.lock`.
- **Confidentialité absolue :**
  - `drive_compiler.py` applique strictement `DRIVE_EXCLUDED_TOPICS` sur toutes les branches, croyances et isomorphismes du bloc `[Dérives & Coutures Actives (Top-3)]`.
  - `exocortex_mcp_server.py` (`challenge_idea` / `start_socratic_session`) applique strictement `MCP_EXCLUDED_TOPICS`.
- **Préservation des notes manuelles (invariant `I2`) :** toute ligne écrite manuellement dans `Profil_Cognitif.md` hors des balises `exo:section:derives_coutures` est préservée à l'octet près ; écriture atomique via `atomic_io`.
- **Herméticité tests :** tests exécutés exclusivement sur `tmp_path` (`Vault_Data/` réel strictement intact).

## 4. Critères d'Acceptation
- [ ] `challenge_idea` v2 cite explicitement l'axe en tension, la valeur $|\Delta\theta|$, le `belief_id` historique à $t_1$ et les éventuels isomorphismes détectés.
- [ ] En cas d'absence de `tree_snapshots` (premier démarrage), repli propre sur la micro-parallaxe + `CompiledCognitiveFrame` sans erreur.
- [ ] `update_cognitive_profile_seams_section` insère ou met à jour le bloc Top-3 de façon idempotente (2 passages = contenu identique) sans jamais altérer les sections manuelles.
- [ ] Un pivot sur une catégorie de `DRIVE_EXCLUDED_TOPICS` (ex. `Sante_et_Pharmacologie`) n'apparaît jamais dans le bloc exporté vers `00_CORE` ni dans les réponses MCP.
- [ ] Non-régression complète des suites `test_v083_dialectic_engine_verification.py`, `test_v091_socratic_launcher_kanban_verification.py` et `test_v094_privacy_verification.py`.

## 5. Critères de Sortie pour l'Audit
- **Sonde 5 (Effet anti-hystérésis sur `Profil_Cognitif.md`) :** `100%` détection du pivot récent dans le bloc dynamique, `0` altération des sections manuelles, `0` fuite `DRIVE_EXCLUDED_TOPICS` (`PRIVACY_TOPIC_LEAK = 0`).
