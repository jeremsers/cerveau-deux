---
ticket_id: "S2_T02"
sprint: "sprint_02_compression_recursive_k3"
epic: "Compression Récursive & Plafond K<=3"
title: "Méta-axes (mu, sigma²), résolution située I_eff et dépliage conditionnel sous K <= 3"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S2_T01"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage3_budget.py"
vram_budget: "0 Mo VRAM"
---

# S2_T02 — Méta-axes $(\mu_Z, \sigma_Z^2)$, résolution $I_{\text{eff}}$ & dépliage conditionnel sous $K \le 3$

## 1. Objectif
Garantir la gouvernance stricte de la complexité cognitive sans jamais lisser les tensions internes :
1. Replier chaque famille de sous-axes $\{Y, A, \dots\}$ dans son méta-axe parent $Z$ sous forme du couple $\Phi(Z) = (\mu_Z, \sigma_Z^2)$ où $\sigma_Z^2$ matérialise la variance interne (« couleur d'alerte »).
2. Calculer la résolution effective $I_{\text{eff}} \in [0, 1]$ à partir de la résonance Top-3 (limite de Halford) et des signaux de charge cognitive pour fixer le régime $K \in \{1, 2, 3\}$ et les budgets associés (`rag_top_k`, `graph_hops`, `thinking_budget`).
3. Appliquer le **dépliage conditionnel** : un méta-axe $Z$ n'est déplié vers ses enfants que si $\sigma_Z^2 > \tau_\sigma$ (`unfold_variance_threshold`) ou si $|\Delta\theta_Z| > \tau_\theta$, tout en conservant récursivement l'invariant $K \le 3$ à chaque niveau.

## 2. Contrats & Signatures

```python
class CognitiveLoadSignals(BaseModel):
    concurrent_projects: int = Field(default=1, ge=0)
    context_switches_per_hour: float = Field(default=0.0, ge=0.0)
    query_ambiguity: float = Field(default=0.0, ge=0.0, le=1.0)
    decision_stakes: float = Field(default=0.5, ge=0.0, le=1.0)

class RegimeAllocation(BaseModel):
    i_eff: float                     # [0, 1]
    regime_k: Literal[1, 2, 3]       # K=1 direct, K=2 croisé, K=3 arbitrage profond
    rag_top_k: int
    graph_hops: Literal[0, 1, 2]
    thinking_budget: int             # 0 en régime K=1

def aggregate_meta_axes(
    child_scores: Dict[str, float],
    hierarchy: Dict[str, List[str]],
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Tuple[float, float]]: ...  # axis_id -> (mu_Z, sigma2_Z)

def compute_situated_resolution(
    meta_scores: Dict[str, Tuple[float, float]],
    load: CognitiveLoadSignals,
    params: CompilerHyperparams,
) -> RegimeAllocation: ...

def select_and_unfold_axes(
    meta_states: Sequence[AxisProjectionState],
    child_states_by_parent: Dict[str, Sequence[AxisProjectionState]],
    regime_k: Literal[1, 2, 3],
    params: CompilerHyperparams,
) -> List[AxisProjectionState]: ...
```

## 3. Invariants Stricts
- **Budget strict $K \le 3$ :** `len(result) <= regime_k <= 3` au niveau racine ET `len(axis.children) <= 3` pour tout méta-axe déplié (zéro exception).
- **Non-lissage :** un méta-axe dont deux enfants valent `-0.8` et `+0.8` donne $\mu_Z \approx 0.0$ et $\sigma_Z^2 = 0.64$ → obligatoirement détecté et éligible au dépliage.
- **`0 Mo VRAM` :** 100 % CPU déterministe.
- **Herméticité tests :** aucune écriture dans `Vault_Data/`.

## 4. Critères d'Acceptation
- [ ] Un méta-axe neutre homogène (`0.0, 0.0`) reste replié ($\sigma_Z^2 = 0$), tandis qu'un méta-axe en tension symétrique (`-0.8, +0.8`) se déplie automatiquement dès que $\sigma_Z^2 > \tau_\sigma$.
- [ ] $I_{\text{eff}}$ varie de façon monotone et prévisible entre les 3 régimes : $K=1$ produit toujours `thinking_budget == 0` et `graph_hops == 0` ; $K=3$ active `graph_hops == 2`.
- [ ] Même avec 20 méta-axes et 80 sous-axes en entrée, la sortie n'expose jamais plus de 3 axes par niveau.
- [ ] Le dépliage réduit effectivement l'entropie/variance résiduelle exposée sur les axes actifs.

## 5. Critères de Sortie pour l'Audit
- **Sonde 2 :** `0` violation de `K_BUDGET_EXCEEDED` sur 100 % du corpus, et réduction de variance interne $\ge 25\%$ sur les méta-axes dépliés.
- Sensibilité OFAT sur `unfold_variance_threshold ∈ [0.10, 0.45]` documentée dans `audit/RESULTS_TEMPLATE.md`.
