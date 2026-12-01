"""
Tests hermétiques du ticket S2_T01 — Projection bipolaire hiérarchique (`bge-m3` CPU, 0 Mo VRAM),
exactitude de la formule, benchmark vectorisé (< 5 ms pour 1 000 × 20), `domain_mask`,
`assert_axis_cross_polarity`, Sonde 1 sur `polarity_pairs.jsonl` (>= 40 paires) et frontières.
"""

from __future__ import annotations

import ast
import time
from pathlib import Path

import numpy as np
import pytest

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    build_exocortex_stage1_projector,
    evaluate_polarity_dataset,
    load_polarity_pairs,
)
from packages.cognitive_core import (
    BipolarProjector,
    assert_axis_cross_polarity,
)
from packages.memory_topology import BGE_M3_DIM, DeterministicMockBridge, l2_normalize
from packages.schemas import BipolarAxisSpec
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Exactitude mathématique de s_k^brut = clip(kappa * (cos(x, e+) - cos(x, e-)), -1, +1)
# ==============================================================================

def test_bipolar_formula_exactness_scalar_and_batch():
    bridge = DeterministicMockBridge(seed=101)
    axes = [
        BipolarAxisSpec(
            axis_id="ax_a",
            short_label="Axe alpha de référence",
            label_pole_neg="contrôle strict rigide",
            label_pole_pos="émergence libre souple",
        ),
        BipolarAxisSpec(
            axis_id="ax_b",
            short_label="Axe beta de référence",
            label_pole_neg="sobriété simple locale",
            label_pole_pos="complexité lourde distante",
        ),
    ]
    kappa = 3.25
    projector = BipolarProjector(axes=axes, embedder=bridge, kappa=kappa)

    texts = ["contrôle strict sur architecture", "émergence libre et complexité lourde", "texte neutre quelconque"]
    X = bridge.embed_batch(texts)

    # Calcul manuel de référence par cosinus exact
    e_pos = np.vstack([l2_normalize(bridge.embed_one(ax.label_pole_pos)) for ax in axes])
    e_neg = np.vstack([l2_normalize(bridge.embed_one(ax.label_pole_neg)) for ax in axes])

    expected = np.zeros((len(texts), len(axes)), dtype=np.float32)
    for i in range(len(texts)):
        xi = l2_normalize(X[i])
        for k in range(len(axes)):
            cos_pos = float(np.dot(xi, e_pos[k]))
            cos_neg = float(np.dot(xi, e_neg[k]))
            expected[i, k] = float(np.clip(kappa * (cos_pos - cos_neg), -1.0, 1.0))

    batch_out = projector.project_batch(X)
    assert batch_out.shape == (3, 2) and batch_out.dtype == np.float32
    np.testing.assert_allclose(batch_out, expected, atol=1e-6)

    # Cohérence scalaire == batch à 1e-6 près
    for i in range(len(texts)):
        scalar_out = projector.project_vector(X[i])
        assert abs(scalar_out["ax_a"] - float(expected[i, 0])) < 1e-6
        assert abs(scalar_out["ax_b"] - float(expected[i, 1])) < 1e-6


# ==============================================================================
# 2. Performance vectorisée CPU : 1 000 vecteurs × 20 axes < 5 ms
# ==============================================================================

def test_project_batch_1000_x_20_under_5ms_cpu():
    bridge = DeterministicMockBridge(seed=101)
    axes = [
        BipolarAxisSpec(
            axis_id=f"axis_{i:02d}",
            short_label=f"Axe performance numero {i:02d}",
            label_pole_neg=f"pôle négatif {i}",
            label_pole_pos=f"pôle positif {i}",
        )
        for i in range(20)
    ]
    projector = BipolarProjector(axes=axes, embedder=bridge, kappa=3.0)

    rng = np.random.default_rng(101)
    X = l2_normalize(rng.standard_normal((1000, BGE_M3_DIM)).astype(np.float32))

    # Warm-up BLAS sur la taille réelle puis médiane sur 5 exécutions (évite le bruit OS ponctuel)
    _ = projector.project_batch(X)

    timings_ms = []
    out = None
    for _ in range(5):
        t0 = time.perf_counter()
        out = projector.project_batch(X)
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
    elapsed_ms = float(np.median(timings_ms))

    assert out is not None and out.shape == (1000, 20)
    assert float(out.min()) >= -1.0 and float(out.max()) <= 1.0
    assert elapsed_ms < 5.0, f"project_batch(1000x20) trop lent : {elapsed_ms:.2f} ms (>= 5 ms)"


# ==============================================================================
# 3. Lexique partagé / polarité opposée, domain_mask et hiérarchie
# ==============================================================================

def test_shared_vocabulary_opposite_polarity_and_domain_mask():
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=101)

    shared_ctx = "architecture pipeline mémoire contexte vecteurs bge-m3"
    s_pos = projector.project_text(
        f"{shared_ctx} génération LLM probabiliste lourde GPU inférence coûteuse VRAM"
    )
    s_neg = projector.project_text(
        f"{shared_ctx} calcul CPU déterministe algèbre locale zéro VRAM rapide sobre"
    )
    assert s_pos["sub_cpu_vs_llm"] > 0.0
    assert s_neg["sub_cpu_vs_llm"] < 0.0

    # domain_mask : garde les axes globaux (linked_node=None) + IA_et_LLM_Local, exclut HomeLab / Philo
    x = projector.embedder.embed_one(shared_ctx)
    full_scores = projector.project_vector(x)
    masked_scores = projector.project_vector(x, domain_mask={"IA_et_LLM_Local"})

    assert "sub_cpu_vs_llm" in masked_scores
    assert "meta_controle_emergence" in masked_scores
    assert "sub_local_vs_cloud" not in masked_scores
    assert "sub_contradiction_vs_validation" not in masked_scores
    # Les scores des axes conservés sont strictement identiques
    for aid, val in masked_scores.items():
        assert abs(val - full_scores[aid]) < 1e-6

    # Hiérarchie méta-axes -> enfants
    hierarchy = projector.project_hierarchy(x)
    assert set(hierarchy.keys()) == {
        "meta_controle_emergence",
        "meta_sobriete_complexite",
        "meta_cristallisation_exploration",
    }
    assert {c.axis_id for c in hierarchy["meta_controle_emergence"].children} == {
        "sub_cpu_vs_llm",
        "sub_regles_vs_heuristiques",
    }


# ==============================================================================
# 4. assert_axis_cross_polarity (PASS sur axe sain, FAIL explicite sur axe inversé)
# ==============================================================================

def test_assert_axis_cross_polarity_pass_and_fail_on_inverted_axis():
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=101)
    pairs = [p for p in load_polarity_pairs() if p["axis_id"] == "sub_cpu_vs_llm"]
    pro_texts = [p["text_pos"] for p in pairs]
    contra_texts = [p["text_neg"] for p in pairs]

    report = assert_axis_cross_polarity(
        projector,
        axis_id="sub_cpu_vs_llm",
        pro_texts=pro_texts,
        contra_texts=contra_texts,
        min_margin=0.60,
    )
    assert report.passed is True
    assert report.accuracy >= 0.90
    assert report.mean_separation >= 0.60

    # Axe volontairement inversé -> AssertionError explicite
    inverted_axis = BipolarAxisSpec(
        axis_id="sub_cpu_vs_llm_inverted",
        short_label="Axe inverse volontairement casse",
        label_pole_neg=DEFAULT_EXOCORTEX_AXES[1].label_pole_pos,
        label_pole_pos=DEFAULT_EXOCORTEX_AXES[1].label_pole_neg,
    )
    bad_projector = BipolarProjector(axes=[inverted_axis], embedder=projector.embedder, kappa=3.0)
    with pytest.raises(AssertionError, match="polarité croisée"):
        assert_axis_cross_polarity(
            bad_projector,
            axis_id="sub_cpu_vs_llm_inverted",
            pro_texts=pro_texts,
            contra_texts=contra_texts,
            min_margin=0.25,
        )


# ==============================================================================
# 5. Sonde 1 complète sur dataset figé polarity_pairs.jsonl (>= 40 paires) & Frontières
# ==============================================================================

def test_sonde_1_frozen_polarity_pairs_dataset_passes_gate():
    pairs = load_polarity_pairs()
    assert len(pairs) >= 40

    # Vérifie la stabilité sur les 5 graines CRN [101..105]
    for seed in (101, 202, 303, 404, 505):
        projector = build_exocortex_stage1_projector(kappa=3.0, seed=seed)
        res = evaluate_polarity_dataset(projector, min_accuracy=0.90, min_separation=0.60)
        assert res["passed"] is True, f"Sonde 1 échouée sur seed={seed} : {res}"
        assert res["accuracy"] >= 0.90
        assert res["mean_separation"] >= 0.60
        assert res["privacy_leaks"] == 0


def test_cognitive_core_boundaries_and_zero_gpu_imports():
    src_text = (_REPO_ROOT / "packages" / "cognitive_core" / "bipolar_projection.py").read_text(encoding="utf-8")
    tree = ast.parse(src_text)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"src", "apps", "pynvml", "torch", "cuda", "ollama", "requests"})
    assert verify_import_boundaries(_REPO_ROOT) == []
