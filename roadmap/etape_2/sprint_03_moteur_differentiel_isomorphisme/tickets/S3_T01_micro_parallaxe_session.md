---
ticket_id: "S3_T01"
sprint: "sprint_03_moteur_differentiel_isomorphisme"
epic: "Moteur Différentiel — Micro-Parallaxe"
title: "Micro-parallaxe de session (Delta P_session entre S(T) et S(T-1), pivots et angles morts)"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T03"
  - "S2_T04"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage6_differential.py"
vram_budget: "0 Mo VRAM"
---

# S3_T01 — Micro-parallaxe de session ($\Delta P_{\text{session}}$)

## 1. Objectif
Mesurer le déplacement du sous-espace actif entre deux tours ou deux sessions consécutives ($S(T)$ vs $S(T-1)$) sur un même projet ou sujet. Détecter immédiatement les rotations d'angle, les revirements de polarité en cours de réflexion et les **angles morts** (axes situés sous le seuil représentationnel `projection_threshold` alors qu'ils sont historiquement saillants sur la branche active).

## 2. Contrats & Signatures

```python
class MicroParallaxResult(BaseModel):
    shift_magnitude: float                  # norme L2 normalisée du déplacement S(T) - S(T-1)
    pivot_detected: bool
    polarity_reversals: List[str]           # axis_ids ayant inversé leur signe
    entered_axes: List[str]                 # nouveaux axes entrés dans S(T)
    exited_axes: List[str]                  # axes sortis depuis S(T-1)
    blind_spots: List[str]                  # axes sous projection_threshold jamais mobilisés

def compute_micro_parallax(
    current_state: CompiledCognitiveFrame,
    previous_state: Optional[CompiledCognitiveFrame],
    branch_historical_axes: Dict[str, float],
    projection_threshold: float = 0.15,
    pivot_threshold: float = 0.35,
) -> MicroParallaxResult: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** comparaison purement algébrique sur CPU (`< 1 ms`).
- **Premier tour sans historique (`previous_state is None`) :** retourne proprement `shift_magnitude = 0.0`, `pivot_detected = False`, tout en calculant déjà les `blind_spots` par rapport à `branch_historical_axes`.
- **Confidentialité :** aucun axe ou preuve issu de `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` ne figure dans `blind_spots` lorsqu'un filtre d'export est actif.
- **Herméticité tests :** zéro accès disque à `Vault_Data/` réel.

## 4. Critères d'Acceptation
- [ ] Deux tours identiques produisent `shift_magnitude == 0.0` et `pivot_detected is False`.
- [ ] Un revirement de signe sur un axe actif (ex. `+0.6 → -0.5`) est capturé dans `polarity_reversals` et lève `pivot_detected is True`.
- [ ] Un axe historiquement fort sur la branche (`>= 0.50`) mais absent ou `< projection_threshold` sur les $N$ derniers tours apparaît dans `blind_spots`.
- [ ] Journalisation optionnelle d'un événement `seam_type = 'micro_parallax'` dans `seams_log` si `pivot_detected is True`.

## 5. Critères de Sortie pour l'Audit
- Cas de non-régression (stabilité, rotation d'angle, inversion de polarité, angle mort persistant) validés et reportés dans `sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`.
