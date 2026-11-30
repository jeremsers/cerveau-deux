---
ticket_id: "S1_T01"
sprint: "sprint_01_socle_snapshots"
epic: "Socle CPU & Contrats Partagés"
title: "Préparation socle CPU (0 Mo VRAM) & contrats Pydantic partagés"
status: "planned"
priority: "P0"
complexity: "M"
depends_on: []
target_modules:
  - "packages/schemas/"
  - "packages/memory_topology/embedding_bridge.py"
  - "scripts/check_boundaries.py"
vram_budget: "0 Mo VRAM"
---

# S1_T01 — Préparation socle CPU (`0 Mo VRAM`) & contrats partagés

## 1. Objectif
Établir le socle logiciel isolé de l'Étape 2 garantissant l'invariant `0 Mo VRAM` et l'unicité des structures de données échangées entre stockage, compilateur topologique, API FastAPI et harnais d'audit. Fournir un pont d'embeddings `bge-m3` pur CPU (1024 dimensions normalisées L2) couplé à un mode mock déterministe pour les tests rapides et reproductibles.

## 2. Contrats & Signatures

### 2.1 Contrats Pydantic v2 (`packages/schemas/contracts.py`)
```python
class CompilerHyperparams(BaseModel):
    budget_k_max: int = Field(default=3, ge=1, le=3)
    kappa: float = Field(default=3.0, gt=0.0)
    unfold_variance_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    seam_margin_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    satiety_impulse: float = Field(default=0.30, ge=0.0, le=1.0)
    satiety_decay: float = Field(default=0.80, gt=0.0, lt=1.0)
    isomorphism_min_sim: float = Field(default=0.72, ge=0.0, le=1.0)
    hot_dissonance_delta: float = Field(default=0.35, ge=0.0, le=2.0)
    time_decay_lambda: float = Field(default=0.015, ge=0.0)
    weight_alpha: float = 0.55
    weight_beta: float = 0.25
    weight_gamma: float = 0.20

class BipolarAxisSpec(BaseModel):
    axis_id: str
    parent_axis_id: Optional[str] = None
    short_label: str  # 3 à 5 mots, sans guillemets littéraux
    label_pole_neg: str
    label_pole_pos: str
    linked_node: Optional[str] = None
    is_active: bool = True

class AxisProjectionState(BaseModel):
    axis_id: str
    level: Literal[1, 2]
    mu: float  # [-1, +1]
    variance: float  # >= 0
    delta_theta: float
    unfolded: bool = False
    children: List["AxisProjectionState"] = Field(default_factory=list)

class CompiledCognitiveFrame(BaseModel):
    schema_version: str = "2.0.0"
    frame_id: str
    timestamp: datetime
    active_branch: str
    budget_k: Literal[1, 2, 3]
    i_eff: float
    active_axes: List[AxisProjectionState]  # len <= 3 strictement validé
    hot_dissonance: bool = False
    is_seam: bool = False
    differential: Dict[str, Any] = Field(default_factory=dict)
    evidence_belief_ids: List[str] = Field(default_factory=list)
```

### 2.2 Interface Embedding CPU (`packages/memory_topology/embedding_bridge.py`)
```python
class EmbeddingBridge(Protocol):
    dim: int  # 1024
    def embed_one(self, text: str) -> np.ndarray: ...  # shape (1024,), float32, L2-norm == 1
    def embed_batch(self, texts: Sequence[str]) -> np.ndarray: ...  # shape (N, 1024)

class OnnxBgeM3Bridge: ...          # Runtime onnxruntime CPUExecutionProvider uniquement
class DeterministicMockBridge: ...  # Vecteurs déterministes seedés pour tests & calibration CPU
```

### 2.3 Vérificateur de frontières (`scripts/check_boundaries.py`)
```python
def verify_import_boundaries(repo_root: Path) -> List[str]: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** `OnnxBgeM3Bridge` force explicitement `providers=["CPUExecutionProvider"]` ; aucun import de `pynvml`, `torch.cuda` ou appel Ollama/GPU.
- **Confidentialité :** les contrats de sortie prévoient explicitement le champ `excluded_topics_applied: bool` ; aucune donnée sensible n'est sérialisée par défaut dans les logs de debug.
- **Herméticité tests :** zéro lecture/écriture sur `Vault_Data/` réel ; exécution de `check_boundaries.py` intégrée à `pytest`.
- **Frontières Monorepo :** `packages/schemas` n'a aucune dépendance vers `apps/*` ni vers `src/`.

## 4. Critères d'Acceptation
- [ ] Tous les modèles Pydantic v2 valident les bornes (`len(active_axes) <= 3`, `budget_k ∈ {1, 2, 3}`, `short_label` sans guillemets littéraux) et supportent l'aller-retour JSON exact.
- [ ] `DeterministicMockBridge` produit des vecteurs `float32` (1024 dims, norme L2 = `1.0 ± 1e-5`) strictement reproductibles à graine fixe.
- [ ] `OnnxBgeM3Bridge` charge le modèle sur CPU seul sans allocation VRAM et échoue proprement avec un message explicite si le fichier ONNX local est absent.
- [ ] `scripts/check_boundaries.py` rejette tout import `packages/* → apps/*` ou croisé entre verticales.
- [ ] Suite unitaire dédiée verte en `< 3 s` CPU sans modifier `Vault_Data/`.

## 5. Critères de Sortie pour l'Audit
- Preuve de `0 Mo VRAM` consignée dans `sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md`.
- `verify_import_boundaries` renvoie `[]` (0 violation).
- Contrat `CompiledCognitiveFrame` conforme au schéma JSON de la Bible §5.1.
