"""
Tests hermétiques du ticket S1_T01 — Socle CPU (0 Mo VRAM), contrats Pydantic v2 partagés,
bridge bge-m3 CPU / mock déterministe et garde-fous de frontières Monorepo.
"""

from __future__ import annotations

import ast
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import numpy as np
import pytest
from pydantic import ValidationError

from packages.memory_topology import (
    BGE_M3_DIM,
    DeterministicMockBridge,
    EmbeddingBridge,
    OnnxBgeM3Bridge,
    l2_normalize,
)
from packages.schemas import (
    AxisProjectionState,
    BipolarAxisSpec,
    CompiledCognitiveFrame,
    CompilerHyperparams,
    KnowledgeEdgeRecord,
    SeamEventRecord,
    SnapshotRunRecord,
    SnapshotSummary,
    TreeNodeSnapshot,
)
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Contrats Pydantic v2 (packages/schemas)
# ==============================================================================

def test_hyperparams_defaults_and_bounds():
    hp = CompilerHyperparams()
    assert hp.budget_k_max == 3
    assert hp.kappa == 3.0
    assert hp.unfold_variance_threshold == 0.25
    assert hp.seam_margin_threshold == 0.15
    assert hp.satiety_impulse == 0.30
    assert hp.satiety_decay == 0.80
    assert hp.isomorphism_min_sim == 0.72
    assert hp.hot_dissonance_delta == 0.35

    # Aller-retour JSON exact
    restored = CompilerHyperparams.model_validate_json(hp.model_dump_json())
    assert restored == hp

    # Bornes invalides rejetées
    with pytest.raises(ValidationError):
        CompilerHyperparams(budget_k_max=4)
    with pytest.raises(ValidationError):
        CompilerHyperparams(kappa=0.0)
    with pytest.raises(ValidationError):
        CompilerHyperparams(satiety_decay=1.0)
    with pytest.raises(ValidationError):
        CompilerHyperparams(weight_alpha=0.0, weight_beta=0.0, weight_gamma=0.0)


def test_bipolar_axis_short_label_rules():
    axis = BipolarAxisSpec(
        axis_id="meta_det_emerge",
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="Contrôle / Déterminisme",
        label_pole_pos="Émergence / Exploration",
        linked_node="IA_et_LLM_Local",
    )
    assert axis.short_label == "Contrôle déterministe vs émergence"
    assert BipolarAxisSpec.model_validate_json(axis.model_dump_json()) == axis

    # Rejet guillemets littéraux
    for bad_label in (
        'Axe "contrôle" interne',
        "Axe d'arbitrage rapide",
        "Axe « tension » directe",
        "Axe `code` rapide",
    ):
        with pytest.raises(ValidationError):
            BipolarAxisSpec(
                axis_id="a1",
                short_label=bad_label,
                label_pole_neg="neg",
                label_pole_pos="pos",
            )

    # Rejet nombre de mots hors [3, 5]
    with pytest.raises(ValidationError):
        BipolarAxisSpec(axis_id="a2", short_label="Trop court", label_pole_neg="n", label_pole_pos="p")
    with pytest.raises(ValidationError):
        BipolarAxisSpec(
            axis_id="a3",
            short_label="Beaucoup trop de mots pour un label",
            label_pole_neg="n",
            label_pole_pos="p",
        )


def test_compiled_cognitive_frame_budget_k_and_json_roundtrip():
    children = [
        AxisProjectionState(axis_id="sub_1", level=2, mu=-0.78, variance=0.05, delta_theta=0.10),
        AxisProjectionState(axis_id="sub_2", level=2, mu=0.62, variance=0.11, delta_theta=0.48),
    ]
    meta = AxisProjectionState(
        axis_id="meta_1",
        level=1,
        mu=0.12,
        variance=0.34,
        delta_theta=0.41,
        unfolded=True,
        children=children,
    )
    frame = CompiledCognitiveFrame(
        frame_id="frm_20261130_041500",
        timestamp=datetime(2026, 11, 30, 4, 15, tzinfo=timezone.utc),
        active_branch="IA_et_LLM_Local/RAG_et_VectorDB",
        budget_k=3,
        i_eff=0.82,
        active_axes=[meta],
        hot_dissonance=True,
        is_seam=True,
        excluded_topics_applied=True,
        differential={
            "micro_parallax": {"shift_magnitude": 0.22, "pivot_detected": False},
            "macro_delta": {"reference_snapshot": "snap_2026_W44", "branch_drift_norm": 0.39},
            "isomorphisms": [{"target_branch": "Chefferie_Projet_et_Produit", "cosine_similarity": 0.78}],
        },
        evidence_belief_ids=["b_0412", "b_0891"],
    )
    restored = CompiledCognitiveFrame.model_validate_json(frame.model_dump_json())
    assert restored == frame
    assert restored.excluded_topics_applied is True

    # Dépassement budget_k rejeté (ex: 2 axes pour budget_k=1)
    with pytest.raises(ValidationError):
        CompiledCognitiveFrame(
            frame_id="frm_bad",
            timestamp=datetime(2026, 11, 30, 4, 15, tzinfo=timezone.utc),
            active_branch="IA_et_LLM_Local",
            budget_k=1,
            i_eff=0.2,
            active_axes=[
                AxisProjectionState(axis_id="m1", level=1, mu=0.1, variance=0.0, delta_theta=0.0),
                AxisProjectionState(axis_id="m2", level=1, mu=0.2, variance=0.0, delta_theta=0.0),
            ],
        )

    # Dépassement K <= 3 sur enfants rejeté
    with pytest.raises(ValidationError):
        AxisProjectionState(
            axis_id="meta_too_many",
            level=1,
            mu=0.0,
            variance=0.5,
            delta_theta=0.4,
            unfolded=True,
            children=[
                AxisProjectionState(axis_id=f"c{i}", level=2, mu=0.1, variance=0.0, delta_theta=0.0)
                for i in range(4)
            ],
        )

    # Enfants avec unfolded=False rejeté
    with pytest.raises(ValidationError):
        AxisProjectionState(
            axis_id="meta_folded",
            level=1,
            mu=0.0,
            variance=0.1,
            delta_theta=0.1,
            unfolded=False,
            children=[AxisProjectionState(axis_id="c1", level=2, mu=0.1, variance=0.0, delta_theta=0.0)],
        )


def test_supporting_records_roundtrip():
    now = datetime(2026, 11, 30, 4, 30, tzinfo=timezone.utc)
    run = SnapshotRunRecord(snapshot_id="snap_2026_W48", created_at=now, trigger_type="weekly", total_beliefs=42)
    node = TreeNodeSnapshot(
        snapshot_id="snap_2026_W48",
        node_level=2,
        node_path="IA_et_LLM_Local/RAG_et_VectorDB",
        polarity_map={"ax1": {"mu": 0.42, "var": 0.18}},
        belief_count=10,
        entity_count=5,
        cohesion_score=0.81,
    )
    summary = SnapshotSummary(
        snapshot_id="snap_2026_W48",
        created_at=now,
        trigger_type="weekly",
        node_count=12,
        total_beliefs=42,
        duration_ms=120.5,
        approx_bytes=64000,
    )
    seam = SeamEventRecord(
        seam_id="seam_001",
        detected_at=now,
        seam_type="hot_dissonance",
        source_branch="IA_et_LLM_Local/RAG_et_VectorDB",
        axis_id="ax1",
        delta_theta=0.44,
        evidence_ids=["b_1", "b_2"],
    )
    edge = KnowledgeEdgeRecord(source_id="note_a", target_id="note_b", edge_type="contredit", weight=0.9)

    assert SnapshotRunRecord.model_validate_json(run.model_dump_json()) == run
    assert TreeNodeSnapshot.model_validate_json(node.model_dump_json()) == node
    assert SnapshotSummary.model_validate_json(summary.model_dump_json()) == summary
    assert SeamEventRecord.model_validate_json(seam.model_dump_json()) == seam
    assert KnowledgeEdgeRecord.model_validate_json(edge.model_dump_json()) == edge


def test_schemas_has_zero_forbidden_imports():
    """packages/schemas ne doit importer ni src, ni apps, ni GPU, ni autre package interne."""
    contracts_src = (_REPO_ROOT / "packages" / "schemas" / "contracts.py").read_text(encoding="utf-8")
    tree = ast.parse(contracts_src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"src", "apps", "packages", "pynvml", "torch", "onnxruntime", "ollama", "requests"})


# ==============================================================================
# 2. Embedding Bridge CPU (0 Mo VRAM) & Mock Déterministe
# ==============================================================================

def test_deterministic_mock_bridge_contract_and_reproducibility():
    bridge_a = DeterministicMockBridge(seed=101)
    bridge_b = DeterministicMockBridge(seed=101)
    bridge_c = DeterministicMockBridge(seed=202)

    assert isinstance(bridge_a, EmbeddingBridge)
    assert bridge_a.dim == BGE_M3_DIM == 1024

    v1 = bridge_a.embed_one("Compilateur topologique sur CPU")
    v2 = bridge_b.embed_one("Compilateur topologique sur CPU")
    v3 = bridge_c.embed_one("Compilateur topologique sur CPU")

    assert v1.shape == (1024,)
    assert v1.dtype == np.float32
    assert abs(float(np.linalg.norm(v1)) - 1.0) < 1e-5
    np.testing.assert_allclose(v1, v2, atol=1e-7)
    assert not np.allclose(v1, v3)

    # Batch vide & non vide
    empty = bridge_a.embed_batch([])
    assert empty.shape == (0, 1024) and empty.dtype == np.float32

    batch = bridge_a.embed_batch(["texte un", "texte deux", "texte un"])
    assert batch.shape == (3, 1024) and batch.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(batch, axis=1), np.ones(3), atol=1e-5)
    np.testing.assert_allclose(batch[0], batch[2], atol=1e-7)

    # Override géométrique exact
    e0 = np.zeros(1024, dtype=np.float32)
    e0[0] = 5.0
    bridge_a.register_override("axe_pos", e0)
    out = bridge_a.embed_one("axe_pos")
    assert abs(float(out[0]) - 1.0) < 1e-6
    assert abs(float(np.linalg.norm(out)) - 1.0) < 1e-6


def test_l2_normalize_handles_zero_vector():
    z = np.zeros(16, dtype=np.float32)
    normed = l2_normalize(z)
    assert abs(float(np.linalg.norm(normed)) - 1.0) < 1e-6


def test_onnx_bridge_missing_file_fails_explicitly(tmp_path):
    missing = tmp_path / "bge-m3-missing.onnx"
    bridge = OnnxBgeM3Bridge(model_path=missing)
    assert bridge.get_execution_providers() == ("CPUExecutionProvider",)
    with pytest.raises(FileNotFoundError, match="introuvable"):
        bridge.embed_one("bonjour")


def test_onnx_bridge_forces_cpu_execution_provider_only(tmp_path, monkeypatch):
    fake_model = tmp_path / "bge-m3.onnx"
    fake_model.write_bytes(b"fake-onnx")

    recorded_providers = []

    class FakeInput:
        def __init__(self, name: str):
            self.name = name

    class FakeSession:
        def __init__(self, path, sess_options=None, providers=None):
            recorded_providers.append(list(providers or []))

        def get_inputs(self):
            return [FakeInput("input_ids"), FakeInput("attention_mask")]

        def run(self, _outputs, feed):
            batch_size = feed["input_ids"].shape[0]
            seq_len = feed["input_ids"].shape[1]
            rng = np.random.default_rng(7)
            return [rng.standard_normal((batch_size, seq_len, BGE_M3_DIM)).astype(np.float32)]

    fake_ort = types.ModuleType("onnxruntime")
    fake_ort.SessionOptions = mock.MagicMock
    fake_ort.InferenceSession = FakeSession
    monkeypatch.setitem(sys.modules, "onnxruntime", fake_ort)

    def fake_tokenizer(texts):
        n = len(texts)
        return {
            "input_ids": np.ones((n, 4), dtype=np.int64),
            "attention_mask": np.ones((n, 4), dtype=np.int64),
        }

    bridge = OnnxBgeM3Bridge(model_path=fake_model, tokenizer_fn=fake_tokenizer)
    vec = bridge.embed_one("projection bipolaire")

    assert recorded_providers == [["CPUExecutionProvider"]]
    assert vec.shape == (1024,)
    assert vec.dtype == np.float32
    assert abs(float(np.linalg.norm(vec)) - 1.0) < 1e-5


def test_embedding_bridge_has_zero_gpu_imports():
    src_text = (_REPO_ROOT / "packages" / "memory_topology" / "embedding_bridge.py").read_text(encoding="utf-8")
    tree = ast.parse(src_text)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"pynvml", "torch", "cuda", "ollama", "src", "apps"})


# ==============================================================================
# 3. Garde-fous de frontières Monorepo (scripts/check_boundaries.py)
# ==============================================================================

def test_repo_boundaries_are_clean():
    assert verify_import_boundaries(_REPO_ROOT) == []


def test_boundaries_transition_rules_and_forbidden_imports(tmp_path):
    # Autorisé pendant la transition : src -> packages et src -> apps.exocortex
    (tmp_path / "packages" / "schemas").mkdir(parents=True)
    (tmp_path / "packages" / "memory_topology").mkdir(parents=True)
    (tmp_path / "packages" / "cognitive_core").mkdir(parents=True)
    (tmp_path / "apps" / "exocortex").mkdir(parents=True)
    (tmp_path / "apps" / "rpg_engine").mkdir(parents=True)
    (tmp_path / "src").mkdir(parents=True)

    (tmp_path / "src" / "bridge.py").write_text(
        "from packages.schemas import contracts\nimport apps.exocortex.compiler\n",
        encoding="utf-8",
    )
    (tmp_path / "packages" / "memory_topology" / "store.py").write_text(
        "from packages.schemas import contracts\n",
        encoding="utf-8",
    )
    assert verify_import_boundaries(tmp_path) == []

    # Interdit 1 : packages -> src
    (tmp_path / "packages" / "cognitive_core" / "bad_src.py").write_text(
        "from src.config import settings\n",
        encoding="utf-8",
    )
    # Interdit 2 : packages -> apps
    (tmp_path / "packages" / "memory_topology" / "bad_app.py").write_text(
        "import apps.exocortex.storage\n",
        encoding="utf-8",
    )
    # Interdit 3 : packages/schemas -> packages/memory_topology
    (tmp_path / "packages" / "schemas" / "bad_dep.py").write_text(
        "from packages.memory_topology import embedding_bridge\n",
        encoding="utf-8",
    )
    # Interdit 4 : apps/exocortex -> apps/rpg_engine
    (tmp_path / "apps" / "exocortex" / "bad_cross.py").write_text(
        "from apps.rpg_engine import taxonomy\n",
        encoding="utf-8",
    )
    # Interdit 5 : src -> apps/rpg_engine
    (tmp_path / "src" / "bad_rpg.py").write_text(
        "import apps.rpg_engine.simulation\n",
        encoding="utf-8",
    )
    # Interdit 6 : packages/cognitive_core -> packages/audit_harness
    (tmp_path / "packages" / "cognitive_core" / "bad_up.py").write_text(
        "from packages.audit_harness import runner\n",
        encoding="utf-8",
    )

    violations = verify_import_boundaries(tmp_path)
    assert len(violations) == 6
    joined = "\n".join(violations)
    assert "bad_src.py" in joined
    assert "bad_app.py" in joined
    assert "bad_dep.py" in joined
    assert "bad_cross.py" in joined
    assert "bad_rpg.py" in joined
    assert "bad_up.py" in joined
