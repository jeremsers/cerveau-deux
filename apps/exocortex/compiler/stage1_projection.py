"""
Instanciation Exocortex de l'Étage 1 — Référentiel d'axes bipolaires hiérarchiques
et évaluateur de la Sonde 1 (Polarité croisée sur dataset figé CPU, 0 Mo VRAM).

Confidentialité : aucun axe ni aucun exemple de `polarity_pairs.jsonl` ne touche les
catégories privées (`Sante_et_Pharmacologie`, `Introspection_et_Neuroatypie`,
`Admin_Finance_et_Droit`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from packages.cognitive_core.bipolar_projection import BipolarProjector
from packages.memory_topology.embedding_bridge import DeterministicMockBridge, EmbeddingBridge
from packages.schemas.contracts import BipolarAxisSpec

DEFAULT_POLARITY_DATASET_PATH = (
    Path(__file__).resolve().parent.parent / "probes" / "datasets" / "polarity_pairs.jsonl"
)

# Catégories privées strictement interdites dans le référentiel public / dataset de calibration
FORBIDDEN_PUBLIC_TOPICS = frozenset(
    {
        "Sante_et_Pharmacologie",
        "Introspection_et_Neuroatypie",
        "Admin_Finance_et_Droit",
    }
)

# Référentiel hiérarchique canonique Exocortex (3 méta-axes -> 6 sous-axes)
DEFAULT_EXOCORTEX_AXES: Tuple[BipolarAxisSpec, ...] = (
    # --- Méta-axe 1 : Contrôle déterministe vs émergence ---
    BipolarAxisSpec(
        axis_id="meta_controle_emergence",
        parent_axis_id=None,
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="contrôle déterministe rigide strict règles vérifiables prévisible figé",
        label_pole_pos="émergence exploratoire libre dynamique heuristique adaptatif ouvert",
        linked_node=None,
    ),
    BipolarAxisSpec(
        axis_id="sub_cpu_vs_llm",
        parent_axis_id="meta_controle_emergence",
        short_label="Calcul CPU vs génération LLM",
        label_pole_neg="calcul CPU déterministe algèbre locale zéro VRAM rapide sobre",
        label_pole_pos="génération LLM probabiliste lourde GPU inférence coûteuse VRAM",
        linked_node="IA_et_LLM_Local",
    ),
    BipolarAxisSpec(
        axis_id="sub_regles_vs_heuristiques",
        parent_axis_id="meta_controle_emergence",
        short_label="Règles strictes vs heuristiques floues",
        label_pole_neg="règles strictes grammaire formelle contrat validé schéma vérifié",
        label_pole_pos="heuristiques floues prompt libre approximation empirique souple",
        linked_node="Dev_et_Architecture_Tech",
    ),
    # --- Méta-axe 2 : Sobriété pragmatique vs complexité technique ---
    BipolarAxisSpec(
        axis_id="meta_sobriete_complexite",
        parent_axis_id=None,
        short_label="Sobriété pragmatique vs complexité technique",
        label_pole_neg="sobriété pragmatique minimaliste simple direct léger maintenable",
        label_pole_pos="suringénierie complexité lourde abstraction prématurée empilement",
        linked_node=None,
    ),
    BipolarAxisSpec(
        axis_id="sub_iteration_vs_bigbang",
        parent_axis_id="meta_sobriete_complexite",
        short_label="Itération incrémentale vs refonte globale",
        label_pole_neg="itération incrémentale petits lots progressif réversible mesuré",
        label_pole_pos="refonte globale bigbang réécriture totale rupture risquée",
        linked_node="Chefferie_Projet_et_Produit",
    ),
    BipolarAxisSpec(
        axis_id="sub_local_vs_cloud",
        parent_axis_id="meta_sobriete_complexite",
        short_label="Souveraineté locale vs dépendance cloud",
        label_pole_neg="souveraineté locale autonome horsligne privé machine personnelle",
        label_pole_pos="dépendance cloud externe SaaS API distante abonnement tiers",
        linked_node="HomeLab_et_Hardware",
    ),
    # --- Méta-axe 3 : Cristallisation concrète vs exploration passive ---
    BipolarAxisSpec(
        axis_id="meta_cristallisation_exploration",
        parent_axis_id=None,
        short_label="Cristallisation concrète vs exploration passive",
        label_pole_neg="cristallisation concrète livraison commits synthèse production écrite",
        label_pole_pos="exploration passive consommation zapping veille dispersée lecture",
        linked_node=None,
    ),
    BipolarAxisSpec(
        axis_id="sub_production_vs_consommation",
        parent_axis_id="meta_cristallisation_exploration",
        short_label="Production active vs consommation passive",
        label_pole_neg="production active coder bâtir expédier écrire livrer artefact",
        label_pole_pos="consommation passive regarder scroller accumuler vidéos onglets",
        linked_node="Dev_et_Architecture_Tech",
    ),
    BipolarAxisSpec(
        axis_id="sub_contradiction_vs_validation",
        parent_axis_id="meta_cristallisation_exploration",
        short_label="Contradiction critique vs validation confortable",
        label_pole_neg="contradiction critique réfutation objection angle mort tension",
        label_pole_pos="validation confortable flatterie consensus lissage accord facile",
        linked_node="Philo_et_Epistemologie",
    ),
)


def build_exocortex_stage1_projector(
    embedder: Optional[EmbeddingBridge] = None,
    axes: Optional[Sequence[BipolarAxisSpec]] = None,
    kappa: float = 3.0,
    seed: int = 101,
) -> BipolarProjector:
    """Construit le projecteur bipolaire Exocortex (0 Mo VRAM)."""
    bridge = embedder if embedder is not None else DeterministicMockBridge(seed=seed)
    target_axes = axes if axes is not None else DEFAULT_EXOCORTEX_AXES
    return BipolarProjector(axes=target_axes, embedder=bridge, kappa=kappa)


def load_polarity_pairs(dataset_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Charge le dataset figé `polarity_pairs.jsonl` (paires à lexique partagé et signes opposés)."""
    path = dataset_path or DEFAULT_POLARITY_DATASET_PATH
    pairs: List[Dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        pairs.append(json.loads(line))
    return pairs


def evaluate_polarity_dataset(
    projector: BipolarProjector,
    dataset_path: Optional[Path] = None,
    min_accuracy: float = 0.90,
    min_separation: float = 0.60,
) -> Dict[str, Any]:
    """
    Exécute la **Sonde 1 (Polarité croisée)** sur le dataset figé CPU (`polarity_pairs.jsonl`).

    Chaque paire contient `text_pos` (attendu > 0) et `text_neg` (attendu < 0) partageant le même
    vocabulaire thématique mais défendant des positions opposées sur `axis_id`.
    """
    pairs = load_polarity_pairs(dataset_path)
    if not pairs:
        raise ValueError("Dataset polarity_pairs.jsonl vide.")

    pos_texts = [p["text_pos"] for p in pairs]
    neg_texts = [p["text_neg"] for p in pairs]
    pos_vecs = projector.embedder.embed_batch(pos_texts)
    neg_vecs = projector.embedder.embed_batch(neg_texts)
    pos_proj = projector.project_batch(pos_vecs)
    neg_proj = projector.project_batch(neg_vecs)

    pro_scores: List[float] = []
    contra_scores: List[float] = []
    correct_signs = 0
    total_items = 0
    privacy_leaks = 0
    per_axis: Dict[str, Dict[str, Any]] = {}

    for idx, pair in enumerate(pairs):
        domain = str(pair.get("domain") or "")
        if domain in FORBIDDEN_PUBLIC_TOPICS:
            privacy_leaks += 1

        axis_id = str(pair["axis_id"])
        ax_col = projector._axis_index[axis_id]
        s_pos = float(pos_proj[idx, ax_col])
        s_neg = float(neg_proj[idx, ax_col])

        pro_scores.append(s_pos)
        contra_scores.append(s_neg)

        ok_pos = s_pos > 0.0
        ok_neg = s_neg < 0.0
        correct_signs += int(ok_pos) + int(ok_neg)
        total_items += 2

        bucket = per_axis.setdefault(axis_id, {"correct": 0, "total": 0, "seps": []})
        bucket["correct"] += int(ok_pos) + int(ok_neg)
        bucket["total"] += 2
        bucket["seps"].append(s_pos - s_neg)

    accuracy = correct_signs / total_items
    mean_pro = float(np.mean(pro_scores))
    mean_contra = float(np.mean(contra_scores))
    mean_separation = mean_pro - mean_contra

    per_axis_summary = {
        aid: {
            "accuracy": round(b["correct"] / b["total"], 4),
            "mean_separation": round(float(np.mean(b["seps"])), 4),
            "pairs": b["total"] // 2,
        }
        for aid, b in sorted(per_axis.items())
    }

    passed = (
        accuracy >= min_accuracy
        and mean_separation >= min_separation
        and privacy_leaks == 0
    )
    return {
        "probe_id": "S1_polarity",
        "pair_count": len(pairs),
        "item_count": total_items,
        "accuracy": round(accuracy, 4),
        "mean_pro": round(mean_pro, 4),
        "mean_contra": round(mean_contra, 4),
        "mean_separation": round(mean_separation, 4),
        "privacy_leaks": privacy_leaks,
        "passed": passed,
        "per_axis": per_axis_summary,
    }
