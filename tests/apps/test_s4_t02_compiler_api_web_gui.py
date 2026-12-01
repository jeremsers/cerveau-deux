"""
Tests hermétiques du ticket S4_T02 — Endpoints FastAPI `/api/v2/compiler/*`, étanchéité
confidentialité `exclude_topics`, états vides `200 OK` sur base neuve, sécurité locale
(`401` sans jeton, `403` `Sec-Fetch-Site: cross-site`, `422` statut inconnu), latence CPU
`GET /api/v2/compiler/frame` `< 60 ms` p95 (`0 Mo VRAM`), contrat strict API <-> `app.js`
(motif `v0.5.4`), zéro XSS et dépréciation documentée de Streamlit.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    BranchMacroDelta,
    IsomorphismAlert,
    MacroParallaxReport,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.memory_topology import DeterministicMockBridge
from packages.memory_topology.sqlite_graph import (
    insert_seam_event_conn,
    upsert_cognitive_axis_conn,
)
from packages.schemas import (
    AxisProjectionState,
    CompiledCognitiveFrame,
    SeamEventRecord,
    SnapshotRunRecord,
    SnapshotSummary,
)
from scripts.check_boundaries import verify_import_boundaries
from src.utils.local_auth import TOKEN_HEADER, get_local_token

_REPO_ROOT = Path(__file__).resolve().parents[2]
_WEB_DIR = _REPO_ROOT / "src" / "web_gui"
_APP_JS = (_WEB_DIR / "app.js").read_text(encoding="utf-8")
_INDEX_HTML = (_WEB_DIR / "index.html").read_text(encoding="utf-8")
_STREAMLIT = (_REPO_ROOT / "src" / "dashboard" / "app.py").read_text(encoding="utf-8")


def _seed_compiler_state(db):
    bridge = DeterministicMockBridge(seed=101)
    with db.get_connection() as conn:
        for spec in DEFAULT_EXOCORTEX_AXES:
            upsert_cognitive_axis_conn(
                conn,
                spec,
                bridge.embed_one(spec.label_pole_neg),
                bridge.embed_one(spec.label_pole_pos),
            )

    t1 = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=30)

    def _insert_beliefs(rows):
        with db.get_connection() as conn:
            conn.execute("DELETE FROM beliefs;")
            for stmt, macro, sub in rows:
                conn.execute(
                    """
                    INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status)
                    VALUES (?, 'pour', ?, ?, '2025-09-01 10:00:00', '2026-10-01 10:00:00', 'active');
                    """,
                    (stmt, macro, sub),
                )

    sm = SnapshotManager(db=db, embedder=bridge, kappa=3.0)
    _insert_beliefs(
        [
            ("architecture agents orchestrateur contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "Agents"),
            ("système factions écologie jeu contrôle déterministe rigide strict règles vérifiables", "Gaming_et_GameDesign", "Simulation"),
            ("protocole santé sertraline contrôle déterministe rigide strict règles vérifiables", "Sante_et_Pharmacologie", "Sommeil"),
        ]
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="api_t1", now=t1)

    _insert_beliefs(
        [
            ("architecture agents orchestrateur émergence exploratoire libre dynamique heuristique adaptatif", "IA_et_LLM_Local", "Agents"),
            ("système factions écologie jeu émergence exploratoire libre dynamique heuristique adaptatif", "Gaming_et_GameDesign", "Simulation"),
            ("protocole santé sertraline émergence exploratoire libre dynamique heuristique adaptatif", "Sante_et_Pharmacologie", "Sommeil"),
        ]
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="api_t2", now=t2)

    with db.get_connection() as conn:
        insert_seam_event_conn(
            conn,
            SeamEventRecord(
                seam_id="seam_pub_1",
                detected_at=t2,
                seam_type="hot_dissonance",
                source_branch="IA_et_LLM_Local/Agents",
                axis_id="meta_controle_emergence",
                delta_theta=0.72,
                evidence_ids=["b_1"],
                status="open",
            ),
        )
        insert_seam_event_conn(
            conn,
            SeamEventRecord(
                seam_id="seam_priv_1",
                detected_at=t2,
                seam_type="hot_dissonance",
                source_branch="Sante_et_Pharmacologie/Sommeil",
                axis_id="meta_controle_emergence",
                delta_theta=0.88,
                evidence_ids=["b_priv"],
                status="open",
            ),
        )


def test_empty_db_returns_clean_200_ok_on_all_compiler_get_routes(exo_env):
    from src.api.server import app

    client = TestClient(app, base_url="http://127.0.0.1")

    r_frame = client.get("/api/v2/compiler/frame")
    assert r_frame.status_code == 200
    frame = CompiledCognitiveFrame.model_validate(r_frame.json())
    assert frame.budget_k in (1, 2, 3)

    r_snaps = client.get("/api/v2/compiler/snapshots")
    assert r_snaps.status_code == 200
    assert r_snaps.json() == []

    r_delta = client.get("/api/v2/compiler/delta")
    assert r_delta.status_code == 200
    rep = MacroParallaxReport.model_validate(r_delta.json())
    assert rep.drifted_branches == []

    r_iso = client.get("/api/v2/compiler/isomorphisms")
    assert r_iso.status_code == 200
    assert r_iso.json() == []

    r_seams = client.get("/api/v2/compiler/seams?status=open")
    assert r_seams.status_code == 200
    assert r_seams.json() == []


def test_compiler_endpoints_privacy_security_validation_and_latency(exo_env):
    from src.api.server import app

    _seed_compiler_state(exo_env.db)
    client = TestClient(app, base_url="http://127.0.0.1")
    headers = {TOKEN_HEADER: get_local_token("api")}

    # 1. Sécurité : 401 sans jeton sur écritures + 403 Sec-Fetch-Site: cross-site
    assert client.post("/api/v2/compiler/snapshots", json={"trigger_type": "manual"}).status_code == 401
    assert client.patch("/api/v2/compiler/seams/seam_pub_1", json={"status": "acknowledged"}).status_code == 401
    assert client.get(
        "/api/v2/compiler/frame",
        headers={"Sec-Fetch-Site": "cross-site"},
    ).status_code == 403
    assert client.post(
        "/api/v2/compiler/snapshots",
        json={"trigger_type": "manual"},
        headers={**headers, "Sec-Fetch-Site": "cross-site"},
    ).status_code == 403

    # 2. Validation stricte Enum (422 sur statut inconnu)
    assert client.get("/api/v2/compiler/seams?status=unknown_status").status_code == 422
    assert client.patch("/api/v2/compiler/seams/seam_pub_1", json={"status": "unknown_status"}, headers=headers).status_code == 422

    # 3. Étanchéité confidentialité en amont sur toutes les routes GET
    r_frame = client.get("/api/v2/compiler/frame?branch=Sante_et_Pharmacologie/Sommeil&query=sertraline")
    assert r_frame.status_code == 200
    assert "Sante_et_Pharmacologie" not in r_frame.text
    frame = CompiledCognitiveFrame.model_validate(r_frame.json())
    assert frame.active_branch != "Sante_et_Pharmacologie/Sommeil"

    r_snaps = client.get("/api/v2/compiler/snapshots")
    assert r_snaps.status_code == 200
    snaps = [SnapshotRunRecord.model_validate(x) for x in r_snaps.json()]
    assert len(snaps) == 2

    r_delta = client.get("/api/v2/compiler/delta?t1=api_t1&t2=api_t2")
    assert r_delta.status_code == 200
    assert "Sante_et_Pharmacologie" not in r_delta.text
    delta_rep = MacroParallaxReport.model_validate(r_delta.json())
    assert any(b.node_path == "IA_et_LLM_Local/Agents" for b in delta_rep.drifted_branches)

    r_iso = client.get("/api/v2/compiler/isomorphisms?t1=api_t1&t2=api_t2")
    assert r_iso.status_code == 200
    assert "Sante_et_Pharmacologie" not in r_iso.text
    iso_list = [IsomorphismAlert.model_validate(x) for x in r_iso.json()]
    assert 1 <= len(iso_list) <= 3

    r_seams = client.get("/api/v2/compiler/seams?status=open")
    assert r_seams.status_code == 200
    seams = [SeamEventRecord.model_validate(x) for x in r_seams.json()]
    assert [s.seam_id for s in seams] == ["seam_pub_1"]

    # 4. PATCH couture privée -> 404 ; PATCH couture publique -> 200 OK
    assert client.patch("/api/v2/compiler/seams/seam_priv_1", json={"status": "acknowledged"}, headers=headers).status_code == 404
    r_patch = client.patch("/api/v2/compiler/seams/seam_pub_1", json={"status": "acknowledged"}, headers=headers)
    assert r_patch.status_code == 200
    patched = SeamEventRecord.model_validate(r_patch.json())
    assert patched.status == "acknowledged"

    # 5. POST /snapshots avec jeton valide (0 Mo VRAM)
    r_post_snap = client.post("/api/v2/compiler/snapshots", json={"trigger_type": "manual", "notes": "test s4"}, headers=headers)
    assert r_post_snap.status_code == 200
    summary = SnapshotSummary.model_validate(r_post_snap.json())
    assert summary.node_count >= 1

    # 6. Latence CPU /api/v2/compiler/frame < 60 ms (p95 sur 25 requêtes)
    client.get("/api/v2/compiler/frame?branch=IA_et_LLM_Local/Agents&query=architecture")  # warmup
    lat_ms = []
    for _ in range(25):
        t0 = time.perf_counter()
        resp = client.get("/api/v2/compiler/frame?branch=IA_et_LLM_Local/Agents&query=architecture")
        assert resp.status_code == 200
        lat_ms.append((time.perf_counter() - t0) * 1000.0)
    assert float(np.percentile(lat_ms, 95)) < 60.0


def test_frontend_api_v2_compiler_contracts_xss_and_streamlit_deprecation():
    from src.api.server import app

    # 1. Toutes les routes /api/v2/compiler/* appelées par app.js existent dans FastAPI (OpenAPI)
    registered = set(app.openapi()["paths"].keys())
    js_block = _APP_JS[_APP_JS.index("// VUE 10 : COMPILATEUR TOPOLOGIQUE") :]
    called_paths = set(re.findall(r"/api/v2/compiler/[a-zA-Z0-9_/-]+", js_block))
    assert called_paths, "Aucune route /api/v2/compiler/* trouvée dans app.js"
    for p in called_paths:
        if p.endswith("/seams/"):
            assert "/api/v2/compiler/seams/{seam_id}" in registered
        else:
            assert p in registered, f"Route manquante dans FastAPI : {p}"

    # 2. Tous les éléments DOM référencés dans Vue 10 existent dans index.html
    assert 'data-view="compiler"' in _INDEX_HTML
    assert 'id="view-compiler"' in _INDEX_HTML
    for el_id in re.findall(r'getElementById\("((?:btn-)?compiler-[a-z0-9-]+)"\)', _APP_JS):
        assert f'id="{el_id}"' in _INDEX_HTML, f"ID DOM manquant dans index.html : {el_id}"

    # 3. Contrats clés JSON lus dans app.js <-> modèles Pydantic
    assert set(re.findall(r"\bframe\.([a-z0-9_]+)", js_block)) <= set(CompiledCognitiveFrame.model_fields)
    assert set(re.findall(r"\bax\.([a-z0-9_]+)", js_block)) <= set(AxisProjectionState.model_fields)
    assert set(re.findall(r"\bch\.([a-z0-9_]+)", js_block)) <= set(AxisProjectionState.model_fields)
    assert set(re.findall(r"\bs\.([a-z0-9_]+)", js_block)) <= set(SnapshotRunRecord.model_fields)
    assert set(re.findall(r"\breport\.([a-z0-9_]+)", js_block)) <= set(MacroParallaxReport.model_fields)
    assert set(re.findall(r"\bb\.([a-z0-9_]+)", js_block)) <= set(BranchMacroDelta.model_fields)
    assert set(re.findall(r"\ba\.([a-z0-9_]+)", js_block)) <= set(IsomorphismAlert.model_fields)
    assert set(re.findall(r"\bseam\.([a-z0-9_]+)", js_block)) <= set(SeamEventRecord.model_fields)

    # 4. Zéro XSS : aucun handler inline onclick= et toutes les interpolations clés échappées par esc(...)
    assert "onclick=" not in js_block.lower()
    html_section = _INDEX_HTML[_INDEX_HTML.index('id="view-compiler"') : _INDEX_HTML.index("</main>")]
    assert "onclick=" not in html_section.lower()
    for expr in ("esc(ax.axis_id)", "esc(b.node_path)", "esc(a.source_branch)", "esc(a.target_branch)", "esc(seam.seam_type)", "esc(seam.source_branch)"):
        assert expr in js_block, f"Échappement XSS manquant : {expr}"

    # 5. Dépréciation explicite de Streamlit documentée dans src/dashboard/app.py
    assert "DÉPRÉCIÉ" in _STREAMLIT and "src/web_gui/" in _STREAMLIT
    assert verify_import_boundaries(_REPO_ROOT) == []
