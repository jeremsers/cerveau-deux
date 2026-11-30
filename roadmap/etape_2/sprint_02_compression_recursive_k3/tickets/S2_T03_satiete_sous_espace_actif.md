---
ticket_id: "S2_T03"
sprint: "sprint_02_compression_recursive_k3"
epic: "Satiété & Sous-Espace Actif S(T)"
title: "Mécanique de satiété, pondération contextuelle des croyances et sous-espace actif S(T)"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T01"
  - "S2_T02"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage2_weighting.py"
vram_budget: "0 Mo VRAM"
---

# S2_T03 — Mécanique de satiété, pondération contextuelle & sous-espace actif $S(T)$

## 1. Objectif
Éviter la répétition monotone des mêmes axes ou des mêmes notes au fil d'une session tout en ancrant la sélection dans la pertinence temporelle :
1. Pondérer dynamiquement chaque croyance $b_i$ à l'instant $T$ selon :
   $$w_i(T) = \alpha \cdot \cos(\vec{v}_{b_i}, \vec{v}_{S(T)}) + \beta \cdot e^{-\lambda(T - t_i)} + \gamma \cdot \text{freq}(b_i)$$
2. Maintenir un état de **satiété** (`satiety_impulse`, `satiety_decay`) par axe et par nœud de mémoire de sorte qu'après plusieurs tours consécutifs monopolisés par un même axe, les angles adjacents non encore explorés émergent naturellement dans $S(T)$.

## 2. Contrats & Signatures

```python
class SatietyState(BaseModel):
    axis_satiety: Dict[str, float] = Field(default_factory=dict)  # [0, 1]
    node_satiety: Dict[str, float] = Field(default_factory=dict)  # [0, 1]
    turn_index: int = 0

def weight_beliefs_contextual(
    query_vec: np.ndarray,
    belief_vecs: np.ndarray,
    ages_days: np.ndarray,
    frequencies: np.ndarray,
    params: CompilerHyperparams,
    noise_floor: float = 0.05,
) -> np.ndarray: ...

def update_satiety_state(
    state: SatietyState,
    activated_axis_ids: Sequence[str],
    activated_node_ids: Sequence[str],
    params: CompilerHyperparams,
) -> SatietyState: ...

def select_active_subspace(
    raw_salience: Dict[str, float],
    satiety: SatietyState,
    regime_k: Literal[1, 2, 3],
    working_memory_lambda: float = 0.5,
) -> List[str]: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** calculs purement vectoriels CPU (`numpy`), état `SatietyState` sérialisable JSON dans SQLite sans appel LLM.
- **Stabilité numérique :** la satiété reste strictement bornée dans `[0.0, 1.0]` ; `ages_days >= 0` ; les croyances sous `noise_floor` sont écartées proprement.
- **Confidentialité :** les croyances appartenant à une catégorie exclue sont filtrées avant pondération lorsqu'un profil d'exclusion (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`) est actif.
- **Herméticité tests :** aucune écriture dans `Vault_Data/` ; horloge injectable pour le calcul de $(T - t_i)$.

## 4. Critères d'Acceptation
- [ ] Une croyance ancienne mais fréquemment réactivée ($\text{freq}(b_i)$ élevé) conserve un poids plancher significatif malgré $e^{-\lambda(T - t_i)}$.
- [ ] Sur une simulation déterministe de 10 tours identiques, un axe saturé perd en priorité effective après `2–3` tours et fait émerger un axe adjacent dans $S(T)$ sans jamais dépasser $K \le 3$.
- [ ] Après `N` tours sans mobilisation, la satiété d'un axe décroît exponentiellement selon `satiety_decay` vers `0.0`.
- [ ] Le sous-espace $S(T)$ retourné est strictement déterministe (ordre de départage stable en cas d'égalité de score).

## 5. Critères de Sortie pour l'Audit
- Contribution validée à la **Sonde 2** (rotation d'angles et couverture d'angles morts sous satiété).
- Balayage OFAT sur `satiety_impulse ∈ [0.10, 0.60]` et `satiety_decay ∈ [0.50, 0.95]` documenté dans `audit/RESULTS_TEMPLATE.md`.
