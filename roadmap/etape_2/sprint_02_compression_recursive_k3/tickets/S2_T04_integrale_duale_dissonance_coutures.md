---
ticket_id: "S2_T04"
sprint: "sprint_02_compression_recursive_k3"
epic: "Intégrale Duale, Dissonance & Coutures"
title: "Intégrale duale J_total, dissonance à chaud et portes de décision / zones de couture"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T02"
  - "S2_T03"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage4_seams.py"
vram_budget: "0 Mo VRAM"
---

# S2_T04 — Intégrale duale, dissonance à chaud & portes de décision / coutures

## 1. Objectif
Implémenter les Étages 4 et 5 du Compilateur de Contexte Topologique :
1. Confronter la tendance historique consolidée ($J_{\text{global}}$, filtrée par domaine) à la lecture focalisée du tour courant ($J_{\text{active}}$) :
   $$J_{\text{total}} = (1 - \lambda_{\text{eff}}) \cdot J_{\text{global}} + \lambda_{\text{eff}} \cdot J_{\text{active}}$$
2. Lever un drapeau explicite **`hot_dissonance`** lorsqu'une opposition de signe franche entre $J_{\text{global}}$ et $J_{\text{active}}$ franchit `hot_dissonance_delta` face à une croyance fortement ancrée.
3. Évaluer la **porte de décision** contre le seuil effectif $\theta_{\text{eff}}$ (intégrant le coût d'enjeu) et qualifier les **zones de couture** ($|\Delta\theta| = |J_{\text{total}} - \theta_{\text{eff}}| \le \tau_{\text{seam}}$) ainsi que les **angles morts** (axe fort historiquement mais absent du contexte courant).

## 2. Contrats & Signatures

```python
class DualIntegralResult(BaseModel):
    axis_id: str
    j_global: float
    j_active: float
    j_total: float
    lambda_eff: float
    hot_dissonance: bool
    dissonance_magnitude: float
    theta_eff: float
    delta_theta: float
    is_seam: bool
    seam_qualification: Literal["stable", "dialectic_tension", "hot_dissonance", "blind_spot"]
    triggering_belief_ids: List[str] = Field(default_factory=list)

def evaluate_dual_integral_and_gate(
    axis_id: str,
    j_global: float,
    j_active: float,
    internal_variance: float,
    belief_anchor_strength: float,
    decision_stakes: float,
    params: CompilerHyperparams,
    lambda_eff: float = 0.5,
    base_theta: float = 0.0,
) -> DualIntegralResult: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** évaluation algébrique pure sur CPU (`< 1 ms` pour 3 axes + enfants).
- **Non-lissage des contradictions :** une opposition franche (`j_global = +0.75`, `j_active = -0.65`) ne doit jamais sortir comme `stable` même si `j_total ≈ 0.05` : elle lève `hot_dissonance = True` et expose les `triggering_belief_ids`.
- **Confidentialité :** les `triggering_belief_ids` référencés dans un export externe sont filtrés contre `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`.
- **Herméticité tests :** aucune interaction disque avec `Vault_Data/` réel.

## 4. Critères d'Acceptation
- [ ] Vérification exacte de $J_{\text{total}} = (1 - \lambda_{\text{eff}}) J_{\text{global}} + \lambda_{\text{eff}} J_{\text{active}}$ sur les cas limites ($\lambda_{\text{eff}} \in \{0, 0.5, 1\}$).
- [ ] Détection de `hot_dissonance = True` uniquement quand $\text{sign}(J_{\text{global}}) \neq \text{sign}(J_{\text{active}})$ et $|J_{\text{active}} - J_{\text{global}}| \ge \text{hot\_dissonance\_delta}$.
- [ ] Détection de `is_seam = True` lorsque $|\Delta\theta| \le \text{seam\_margin\_threshold}$, avec sensibilité explicite au paramètre `decision_stakes`.
- [ ] Qualification distincte et testable des 4 statuts : `stable`, `dialectic_tension`, `hot_dissonance`, `blind_spot`.
- [ ] Enregistrement optionnel dans `seams_log` (table v15) sans bloquer le chemin lecture-seule.

## 5. Critères de Sortie pour l'Audit
- Balayage OFAT sur `hot_dissonance_delta ∈ [0.20, 0.65]` et `seam_margin_threshold ∈ [0.05, 0.35]`.
- Grille 2D préliminaire `kappa × seam_margin_threshold` consignée dans `sprint_02_compression_recursive_k3/audit/RESULTS_TEMPLATE.md`.
