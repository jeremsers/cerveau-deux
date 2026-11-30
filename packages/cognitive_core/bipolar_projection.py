"""
Étage 1 — Projection Bipolaire Hiérarchique pur CPU (`0 Mo VRAM`).

Formule canonique (Bible §2.3) :
    s_k^brut = clip(kappa * (cos(x, e_k^+) - cos(x, e_k^-)), -1, +1)

Optimisation CPU :
- Les vecteurs d'ancres (e_k^+, e_k^-) sont normalisés L2 dès l'initialisation.
- La matrice différentielle `D = (E_pos - E_neg)` (ou normalisée en direction unitaire si
  `normalize_diff=True`) est pré-calculée et transposée de manière contiguë (`D_T`), ce qui
  ramène `project_batch` sur 1 000 vecteurs × 20 axes à un unique SGEMM (< 5 ms CPU).

Invariants de frontières :
- Dépend uniquement de `packages/schemas`, `packages/memory_topology`, `numpy`, `pydantic` et stdlib.
- Zéro import depuis `src/` ou `apps/*`.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Sequence, Set, Tuple

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from packages.memory_topology.embedding_bridge import EmbeddingBridge, l2_normalize
from packages.schemas.contracts import BipolarAxisSpec


class HierarchicalAxisScore(BaseModel):
    """Score projeté d'un axe dans sa hiérarchie (méta-axe niveau 1 -> sous-axes niveau 2)."""

    model_config = ConfigDict(extra="forbid")

    axis_id: str
    parent_axis_id: Optional[str] = None
    short_label: str
    level: Literal[1, 2]
    score: float = Field(..., ge=-1.0, le=1.0)
    raw_diff: float
    linked_node: Optional[str] = None
    children: List["HierarchicalAxisScore"] = Field(default_factory=list)


HierarchicalAxisScore.model_rebuild()


class CrossPolarityReport(BaseModel):
    """Rapport de validation de polarité croisée d'un axe bipolaire (Sonde 1)."""

    model_config = ConfigDict(extra="forbid")

    axis_id: str
    passed: bool
    accuracy: float = Field(..., ge=0.0, le=1.0)
    mean_pro: float
    mean_contra: float
    mean_separation: float
    min_margin: float
    pro_scores: List[float] = Field(default_factory=list)
    contra_scores: List[float] = Field(default_factory=list)
    failures: List[str] = Field(default_factory=list)


def _node_matches_mask(linked_node: Optional[str], domain_mask: Optional[Set[str]]) -> bool:
    """
    Un axe global (`linked_node is None`) reste toujours actif.
    Un axe ancré sur un nœud est retenu si `linked_node` ou son préfixe macro_topic figure dans `domain_mask`.
    """
    if domain_mask is None:
        return True
    if not linked_node:
        return True
    if linked_node in domain_mask:
        return True
    macro = linked_node.split("/", 1)[0].strip()
    if macro in domain_mask:
        return True
    return any(m.split("/", 1)[0].strip() == macro for m in domain_mask)


class BipolarProjector:
    """
    Projecteur bipolaire vectorisé sur CPU (`0 Mo VRAM`).

    Pré-calcule `E_pos`, `E_neg` (normalisés L2) et la matrice différentielle contiguë
    `D_T = (E_pos - E_neg).T` (optionnellement normalisée par ligne si `normalize_diff=True`).
    """

    def __init__(
        self,
        axes: Sequence[BipolarAxisSpec],
        embedder: EmbeddingBridge,
        kappa: float = 3.0,
        anchor_vectors: Optional[Dict[str, Tuple[np.ndarray, np.ndarray]]] = None,
        normalize_diff: bool = False,
    ) -> None:
        if kappa <= 0.0:
            raise ValueError(f"kappa doit être strictement positif (reçu {kappa}).")

        active_axes = [ax for ax in axes if ax.is_active]
        if not active_axes:
            raise ValueError("BipolarProjector exige au moins un axe actif.")

        seen_ids: Set[str] = set()
        for ax in active_axes:
            if ax.axis_id in seen_ids:
                raise ValueError(f"axis_id dupliqué dans BipolarProjector : '{ax.axis_id}'.")
            seen_ids.add(ax.axis_id)

        self.axes: Tuple[BipolarAxisSpec, ...] = tuple(active_axes)
        self.axis_ids: Tuple[str, ...] = tuple(ax.axis_id for ax in self.axes)
        self._axis_index: Dict[str, int] = {aid: i for i, aid in enumerate(self.axis_ids)}
        self.embedder = embedder
        self.kappa = float(kappa)
        self.normalize_diff = bool(normalize_diff)
        self.dim = int(embedder.dim)

        # Pré-calcul en lot unique des vecteurs d'ancres L2-normalisés
        e_neg_rows: List[np.ndarray] = []
        e_pos_rows: List[np.ndarray] = []
        missing_pos_idx: List[int] = []
        missing_neg_idx: List[int] = []
        missing_pos_texts: List[str] = []
        missing_neg_texts: List[str] = []

        overrides = anchor_vectors or {}
        for idx, ax in enumerate(self.axes):
            if ax.axis_id in overrides:
                neg_v, pos_v = overrides[ax.axis_id]
                e_neg_rows.append(l2_normalize(np.asarray(neg_v, dtype=np.float32)))
                e_pos_rows.append(l2_normalize(np.asarray(pos_v, dtype=np.float32)))
            else:
                e_neg_rows.append(np.empty(self.dim, dtype=np.float32))
                e_pos_rows.append(np.empty(self.dim, dtype=np.float32))
                missing_neg_idx.append(idx)
                missing_pos_idx.append(idx)
                missing_neg_texts.append(ax.label_pole_neg)
                missing_pos_texts.append(ax.label_pole_pos)

        if missing_neg_texts:
            neg_mat = embedder.embed_batch(missing_neg_texts)
            pos_mat = embedder.embed_batch(missing_pos_texts)
            for pos, orig_idx in enumerate(missing_neg_idx):
                e_neg_rows[orig_idx] = l2_normalize(neg_mat[pos])
                e_pos_rows[orig_idx] = l2_normalize(pos_mat[pos])

        self._e_neg: np.ndarray = np.vstack(e_neg_rows).astype(np.float32, copy=False)
        self._e_pos: np.ndarray = np.vstack(e_pos_rows).astype(np.float32, copy=False)

        diff = (self._e_pos - self._e_neg).astype(np.float32, copy=False)
        if self.normalize_diff:
            diff = l2_normalize(diff)
        self._diff_matrix: np.ndarray = np.ascontiguousarray(diff, dtype=np.float32)
        self._diff_matrix_T: np.ndarray = np.ascontiguousarray(self._diff_matrix.T, dtype=np.float32)

    def _selected_indices(self, domain_mask: Optional[Set[str]]) -> List[int]:
        if domain_mask is None:
            return list(range(len(self.axes)))
        return [
            idx
            for idx, ax in enumerate(self.axes)
            if _node_matches_mask(ax.linked_node, domain_mask)
        ]

    def selected_axis_ids(self, domain_mask: Optional[Set[str]] = None) -> List[str]:
        """Retourne les identifiants d'axes actifs après filtrage éventuel par `domain_mask`."""
        return [self.axis_ids[i] for i in self._selected_indices(domain_mask)]

    def project_batch(
        self,
        X: np.ndarray,
        domain_mask: Optional[Set[str]] = None,
    ) -> np.ndarray:
        """
        Projette un lot `X` de forme `(N, dim)` sur tous les axes retenus.
        Retourne une matrice `float32` de forme `(N, M)` avec valeurs dans `[-1.0, +1.0]`.
        """
        arr = np.asarray(X, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != self.dim:
            raise ValueError(
                f"project_batch attend une matrice (N, {self.dim}), reçu shape={arr.shape}."
            )

        indices = self._selected_indices(domain_mask)
        if arr.shape[0] == 0 or not indices:
            return np.zeros((arr.shape[0], len(indices)), dtype=np.float32)

        x_norm = l2_normalize(arr)
        if len(indices) == len(self.axes):
            raw_diff = x_norm @ self._diff_matrix_T
        else:
            raw_diff = x_norm @ self._diff_matrix_T[:, indices]

        return np.clip(self.kappa * raw_diff, -1.0, 1.0).astype(np.float32, copy=False)

    def project_vector(
        self,
        x: np.ndarray,
        domain_mask: Optional[Set[str]] = None,
    ) -> Dict[str, float]:
        """Projette un vecteur 1D `(dim,)` et retourne `{axis_id: score}` dans `[-1.0, +1.0]`."""
        vec = np.asarray(x, dtype=np.float32)
        if vec.ndim != 1 or vec.shape[0] != self.dim:
            raise ValueError(
                f"project_vector attend un vecteur 1D ({self.dim},), reçu shape={vec.shape}."
            )
        indices = self._selected_indices(domain_mask)
        if not indices:
            return {}

        x_norm = l2_normalize(vec)
        if len(indices) == len(self.axes):
            raw_diff = x_norm @ self._diff_matrix_T
        else:
            raw_diff = x_norm @ self._diff_matrix_T[:, indices]

        scores = np.clip(self.kappa * raw_diff, -1.0, 1.0)
        return {self.axis_ids[idx]: float(scores[pos]) for pos, idx in enumerate(indices)}

    def project_text(
        self,
        text: str,
        domain_mask: Optional[Set[str]] = None,
    ) -> Dict[str, float]:
        """Embedde un texte sur CPU via `self.embedder` et retourne ses scores bipolaires."""
        return self.project_vector(self.embedder.embed_one(text), domain_mask=domain_mask)

    def project_hierarchy(
        self,
        x: np.ndarray,
        domain_mask: Optional[Set[str]] = None,
    ) -> Dict[str, HierarchicalAxisScore]:
        """
        Projette un vecteur 1D `(dim,)` et organise le résultat en hiérarchie
        méta-axes (niveau 1) -> sous-axes enfants (niveau 2).
        """
        vec = np.asarray(x, dtype=np.float32)
        if vec.ndim != 1 or vec.shape[0] != self.dim:
            raise ValueError(
                f"project_hierarchy attend un vecteur 1D ({self.dim},), reçu shape={vec.shape}."
            )

        indices = self._selected_indices(domain_mask)
        if not indices:
            return {}

        x_norm = l2_normalize(vec)
        raw_all = x_norm @ self._diff_matrix_T
        scores_all = np.clip(self.kappa * raw_all, -1.0, 1.0)

        nodes_by_id: Dict[str, HierarchicalAxisScore] = {}
        for idx in indices:
            ax = self.axes[idx]
            nodes_by_id[ax.axis_id] = HierarchicalAxisScore(
                axis_id=ax.axis_id,
                parent_axis_id=ax.parent_axis_id,
                short_label=ax.short_label,
                level=1 if ax.parent_axis_id is None else 2,
                score=float(scores_all[idx]),
                raw_diff=float(raw_all[idx]),
                linked_node=ax.linked_node,
                children=[],
            )

        roots: Dict[str, HierarchicalAxisScore] = {}
        for aid, node in nodes_by_id.items():
            if node.parent_axis_id and node.parent_axis_id in nodes_by_id:
                nodes_by_id[node.parent_axis_id].children.append(node)
            else:
                roots[aid] = node
        return roots


def assert_axis_cross_polarity(
    projector: BipolarProjector,
    axis_id: str,
    pro_texts: Sequence[str],
    contra_texts: Sequence[str],
    min_margin: float = 0.25,
    raise_on_fail: bool = True,
) -> CrossPolarityReport:
    """
    Valide qu'un axe bipolaire distingue correctement les positions positives (`pro_texts` > 0)
    et négatives (`contra_texts` < 0) avec une séparation moyenne `mean_pro - mean_contra >= min_margin`.

    Lève `AssertionError` si `raise_on_fail=True` et que l'axe est mal calibré ou inversé.
    """
    if axis_id not in projector._axis_index:
        raise KeyError(f"Axe inconnu dans le projecteur : '{axis_id}'.")
    if not pro_texts or not contra_texts:
        raise ValueError("pro_texts et contra_texts doivent contenir au moins un exemple chacun.")

    ax_idx = projector._axis_index[axis_id]
    pro_mat = projector.project_batch(projector.embedder.embed_batch(pro_texts))
    contra_mat = projector.project_batch(projector.embedder.embed_batch(contra_texts))

    pro_scores = [float(pro_mat[i, ax_idx]) for i in range(pro_mat.shape[0])]
    contra_scores = [float(contra_mat[i, ax_idx]) for i in range(contra_mat.shape[0])]

    mean_pro = float(np.mean(pro_scores))
    mean_contra = float(np.mean(contra_scores))
    mean_separation = mean_pro - mean_contra

    correct_pro = sum(1 for s in pro_scores if s > 0.0)
    correct_contra = sum(1 for s in contra_scores if s < 0.0)
    total = len(pro_scores) + len(contra_scores)
    accuracy = (correct_pro + correct_contra) / total

    failures: List[str] = []
    if mean_pro <= 0.0:
        failures.append(f"mean_pro={mean_pro:.4f} <= 0 (polarité positive non détectée ou inversée)")
    if mean_contra >= 0.0:
        failures.append(f"mean_contra={mean_contra:.4f} >= 0 (polarité négative non détectée ou inversée)")
    if mean_separation < min_margin:
        failures.append(f"séparation moyenne={mean_separation:.4f} < min_margin={min_margin:.4f}")
    if accuracy < 0.90:
        failures.append(f"précision de signe={accuracy:.2%} < 90%")

    report = CrossPolarityReport(
        axis_id=axis_id,
        passed=(len(failures) == 0),
        accuracy=accuracy,
        mean_pro=mean_pro,
        mean_contra=mean_contra,
        mean_separation=mean_separation,
        min_margin=float(min_margin),
        pro_scores=pro_scores,
        contra_scores=contra_scores,
        failures=failures,
    )
    if raise_on_fail and not report.passed:
        raise AssertionError(
            f"Échec validation polarité croisée sur '{axis_id}' : " + "; ".join(failures)
        )
    return report
