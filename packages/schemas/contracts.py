"""
Contrats Pydantic v2 partagés pour le Compilateur de Contexte Topologique (Étape 2).

Invariants :
- Aucune dépendance vers `src/`, `apps/*` ou d'autres sous-packages de `packages/`.
- Validation stricte des bornes topologiques (K <= 3 récursif, mu in [-1, 1], labels propres).
- Aller-retour JSON déterministe et traçabilité explicite du filtrage de confidentialité.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EdgeType = Literal["contredit", "depend_de", "prolonge", "bloque"]
TriggerType = Literal["weekly", "consolidation", "manual"]
SeamType = Literal["micro_parallax", "macro_delta", "isomorphism", "hot_dissonance"]
SeamStatus = Literal["open", "acknowledged", "resolved"]
SeamQualification = Literal["stable", "dialectic_tension", "hot_dissonance", "blind_spot"]

_FORBIDDEN_QUOTE_CHARS = frozenset({'"', "'", "`", "«", "»", "“", "”", "‘", "’"})


class CompilerHyperparams(BaseModel):
    """Hyperparamètres calibrables du Compilateur de Contexte Topologique (CPU, 0 Mo VRAM)."""

    model_config = ConfigDict(extra="forbid")

    budget_k_max: int = Field(default=3, ge=1, le=3)
    kappa: float = Field(default=3.0, gt=0.0)
    unfold_variance_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    seam_margin_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    satiety_impulse: float = Field(default=0.30, ge=0.0, le=1.0)
    satiety_decay: float = Field(default=0.80, gt=0.0, lt=1.0)
    isomorphism_min_sim: float = Field(default=0.72, ge=0.0, le=1.0)
    hot_dissonance_delta: float = Field(default=0.35, ge=0.0, le=2.0)
    time_decay_lambda: float = Field(default=0.015, ge=0.0)
    weight_alpha: float = Field(default=0.55, ge=0.0, le=1.0)
    weight_beta: float = Field(default=0.25, ge=0.0, le=1.0)
    weight_gamma: float = Field(default=0.20, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_weights_sum(self) -> "CompilerHyperparams":
        total = self.weight_alpha + self.weight_beta + self.weight_gamma
        if total <= 0.0:
            raise ValueError("La somme des poids (alpha + beta + gamma) doit être strictement positive.")
        return self


class BipolarAxisSpec(BaseModel):
    """Spécification d'un axe bipolaire hiérarchique avec ancres et label court propre."""

    model_config = ConfigDict(extra="forbid")

    axis_id: str = Field(..., min_length=1)
    parent_axis_id: Optional[str] = None
    short_label: str = Field(..., min_length=3)
    label_pole_neg: str = Field(..., min_length=1)
    label_pole_pos: str = Field(..., min_length=1)
    linked_node: Optional[str] = None
    is_active: bool = True

    @field_validator("axis_id", "label_pole_neg", "label_pole_pos")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Le champ ne peut pas être vide.")
        return cleaned

    @field_validator("short_label")
    @classmethod
    def _validate_short_label(cls, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value).strip()
        if any(ch in _FORBIDDEN_QUOTE_CHARS for ch in cleaned):
            raise ValueError("short_label ne doit contenir aucun guillemet littéral.")
        words = [w for w in cleaned.split(" ") if w]
        if not (3 <= len(words) <= 5):
            raise ValueError(
                f"short_label doit contenir entre 3 et 5 mots (obtenu : {len(words)} dans '{cleaned}')."
            )
        return cleaned


class AxisProjectionState(BaseModel):
    """État projeté d'un axe ou d'un méta-axe (couple polarité/variance + enfants éventuels)."""

    model_config = ConfigDict(extra="forbid")

    axis_id: str = Field(..., min_length=1)
    level: Literal[1, 2]
    mu: float = Field(..., ge=-1.0, le=1.0)
    variance: float = Field(..., ge=0.0)
    delta_theta: float
    unfolded: bool = False
    children: List["AxisProjectionState"] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_budget_and_unfolding(self) -> "AxisProjectionState":
        if len(self.children) > 3:
            raise ValueError(
                f"Invariant K <= 3 violé sur '{self.axis_id}' : {len(self.children)} sous-axes enfants (> 3)."
            )
        if self.children and not self.unfolded:
            raise ValueError(
                f"L'axe '{self.axis_id}' contient des enfants mais unfolded=False."
            )
        if self.level == 2 and self.children:
            raise ValueError(
                f"Un sous-axe de niveau 2 ('{self.axis_id}') ne peut pas contenir d'enfants."
            )
        return self


AxisProjectionState.model_rebuild()


class CompiledCognitiveFrame(BaseModel):
    """Contrat de sortie canonique du Compilateur de Contexte Topologique (Étage 5/7)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="2.0.0", min_length=1)
    frame_id: str = Field(..., min_length=1)
    timestamp: datetime
    active_branch: str = Field(..., min_length=1)
    budget_k: Literal[1, 2, 3]
    i_eff: float = Field(..., ge=0.0, le=1.0)
    active_axes: List[AxisProjectionState] = Field(default_factory=list)
    hot_dissonance: bool = False
    is_seam: bool = False
    excluded_topics_applied: bool = True
    differential: Dict[str, Any] = Field(default_factory=dict)
    evidence_belief_ids: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_active_axes_budget(self) -> "CompiledCognitiveFrame":
        if len(self.active_axes) > 3:
            raise ValueError(
                f"Invariant K <= 3 violé : {len(self.active_axes)} axes actifs exposés (> 3)."
            )
        if len(self.active_axes) > self.budget_k:
            raise ValueError(
                f"Budget courant dépassé : {len(self.active_axes)} axes actifs pour budget_k={self.budget_k}."
            )
        return self


class SnapshotRunRecord(BaseModel):
    """Métadonnées d'en-tête d'un snapshot d'actualisation de l'arbre taxonomique."""

    model_config = ConfigDict(extra="forbid")

    snapshot_id: str = Field(..., min_length=1)
    created_at: datetime
    trigger_type: TriggerType
    total_beliefs: int = Field(..., ge=0)
    notes: str = ""


class TreeNodeSnapshot(BaseModel):
    """État figé d'un nœud taxonomique (macro_topic ou sub_topic) à l'instant t."""

    model_config = ConfigDict(extra="forbid")

    snapshot_id: str = Field(..., min_length=1)
    node_level: Literal[1, 2]
    node_path: str = Field(..., min_length=1)
    polarity_map: Dict[str, Dict[str, float]] = Field(default_factory=dict)
    belief_count: int = Field(..., ge=0)
    entity_count: int = Field(default=0, ge=0)
    cohesion_score: float = Field(..., ge=-1.0, le=1.0)


class SnapshotSummary(BaseModel):
    """Résumé retourné à l'issue d'une capture de snapshot taxonomique."""

    model_config = ConfigDict(extra="forbid")

    snapshot_id: str = Field(..., min_length=1)
    created_at: datetime
    trigger_type: TriggerType
    node_count: int = Field(..., ge=0)
    total_beliefs: int = Field(..., ge=0)
    duration_ms: float = Field(..., ge=0.0)
    approx_bytes: int = Field(..., ge=0)


class SeamEventRecord(BaseModel):
    """Événement de couture, dissonance ou transfert isomorphe persisté dans seams_log."""

    model_config = ConfigDict(extra="forbid")

    seam_id: str = Field(..., min_length=1)
    detected_at: datetime
    seam_type: SeamType
    source_branch: str = Field(..., min_length=1)
    target_branch: Optional[str] = None
    axis_id: Optional[str] = None
    delta_theta: float
    evidence_ids: List[str] = Field(default_factory=list)
    status: SeamStatus = "open"
    excluded_topics_applied: bool = True


class KnowledgeEdgeRecord(BaseModel):
    """Arête orientée typée du graphe d'adjacence SQLite."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(..., min_length=1)
    target_id: str = Field(..., min_length=1)
    edge_type: EdgeType
    weight: float = Field(default=1.0, gt=0.0)
    created_at: Optional[datetime] = None
