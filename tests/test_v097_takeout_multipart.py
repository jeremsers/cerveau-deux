"""
Tests unitaires hermétiques (v0.9.7) pour l'ingestion Google Takeout multi-parties :
- Lecture multi-zip en streaming (dossier et liste explicite) sans mutation des archives source
- Reconstruction virtuelle unifiée des 6 produits (Gemini, Gemini Workspace, Mon activité,
  YouTube, Actualités, Journal des accès ignoré par défaut / opt-in)
- Déduplication inter-zip & déduplication stricte contre SQLite (incl. garde CET/CEST ±1h)
- Validation multipasse : Passe 0 (dry-run sans écriture) -> Passe 1 -> Passe 2 (idempotence 100%)
- Filtrage confidentialité v0.9.4 + `exclude_topics` en amont (0 fuite SQLite/audit)
- Non-mutation de `Vault_Data/` réel et intégrité schéma SQLite v15
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path

from scripts.ingest_takeout import main as cli_main
from src.config import settings
from src.database.db_manager import DBManager, HistoricalFootprintRecord
from src.ingestors.takeout_multipart import (
    compute_entry_hash,
    ingest_takeout_multipart,
    render_takeout_audit_markdown,
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_html_activity(blocks_html: list[str]) -> str:
    return "<html><body>" + "".join(blocks_html) + "</body></html>"


def _outer_cell(header: str, body: str) -> str:
    return (
        '<div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp">'
        f'<div class="header-cell"><p class="mdl-typography--title">{header}<br></p></div>'
        f'<div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">{body}</div>'
        "</div>"
    )


def _build_split_takeout_fixture(tmp_path: Path) -> tuple[Path, list[Path]]:
    """Construit 3 archives .zip découpées réalistes (rapport + partie 1 + partie 2) dans tmp_path."""
    takeout_dir = tmp_path / "takeout_fixture"
    takeout_dir.mkdir(parents=True, exist_ok=True)

    # Archive 0 : rapport récapitulatif archive_browser.html
    z0 = takeout_dir / "takeout-20261130T044613Z-001.zip"
    with zipfile.ZipFile(z0, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/archive_browser.html", "<html><body>Index Takeout</body></html>")

    # Archive 1 : YouTube et YouTube Music (watch + search + abonnements bruit)
    yt_watch_html = _make_html_activity(
        [
            _outer_cell(
                "YouTube",
                'Vous avez regardé\xa0<a href="https://www.youtube.com/watch?v=abc111">Architecture RAG &amp; SQLite WAL</a>'
                '<br><a href="https://www.youtube.com/channel/UC1">TechLab</a>'
                "<br>28 nov. 2026, 14:10:00 CET<br>",
            ),
            # Doublon volontaire présent aussi dans l'archive 2 (Mon activité/YouTube)
            _outer_cell(
                "YouTube",
                'Vous avez regardé\xa0<a href="https://www.youtube.com/watch?v=dup222">Optimiser Python &amp; NumPy CPU</a>'
                '<br><a href="https://www.youtube.com/channel/UC2">PyPerf</a>'
                "<br>29 nov. 2026, 18:30:00 CET<br>",
            ),
            # Vidéo déjà connue en base avec décalage historique CEST (+1h = 19:00:00 en DB)
            _outer_cell(
                "YouTube",
                'Vous avez regardé\xa0<a href="https://www.youtube.com/watch?v=old333">Cours Rust Avancé</a>'
                '<br><a href="https://www.youtube.com/channel/UC3">RustFR</a>'
                "<br>15 oct. 2026, 18:00:00 CET<br>",
            ),
            # Vidéo confidentielle (topic exclu Sante_et_Pharmacologie)
            _outer_cell(
                "YouTube",
                'Vous avez regardé\xa0<a href="https://www.youtube.com/watch?v=priv444">Mon ordonnance medicale sommeil</a>'
                '<br><a href="https://www.youtube.com/channel/UC4">SanteTV</a>'
                "<br>29 nov. 2026, 20:00:00 CET<br>",
            ),
        ]
    )
    yt_search_html = _make_html_activity(
        [
            _outer_cell(
                "YouTube",
                'Vous avez recherché\xa0<a href="https://www.youtube.com/results?search_query=lancedb">lancedb benchmark cpu</a>'
                "<br>29 nov. 2026, 21:05:10 CET<br>",
            ),
        ]
    )

    z1 = takeout_dir / "takeout-20261130T044613Z-1-001.zip"
    with zipfile.ZipFile(z1, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/YouTube et YouTube\xa0Music/historique/watch-history.html", yt_watch_html)
        zf.writestr("Takeout/YouTube et YouTube\xa0Music/historique/Historique des recherches.html", yt_search_html)
        zf.writestr("Takeout/YouTube et YouTube\xa0Music/abonnements/abonnements.csv", "ID,URL,Titre\n1,u,t\n")

    # Archive 2 : Gemini, Gemini Workspace, Mon activité (Recherche, Chrome, Discover, YouTube doublon), Actualités, Access Log
    gemini_html = _make_html_activity(
        [
            _outer_cell(
                "Applications Gemini",
                'Prompt\xa0: Explique l&#39;algorithme de déduplication SHA-256 en streaming.<br>'
                "1\xa0fichier joint.<br>29 nov. 2026, 10:15:00 CET<br>"
                "<p>On utilise <strong>hashlib.sha256</strong> sur des flux bornés.</p>"
                '<a href="https://gemini.google.com/app/sess_stream_01">Ouvrir</a>',
            ),
            # Divulgation de secret (doit être bloqué en amont)
            _outer_cell(
                "Applications Gemini",
                "Prompt\xa0: Voici mon mot de passe : SuperSecret999!<br>"
                "29 nov. 2026, 10:20:00 CET<br>Réponse neutre.",
            ),
            # Action UI technique sans prompt (doit être comptée en bruit)
            _outer_cell(
                "Applications Gemini",
                "Commentaires précédents effacés<br>29 nov. 2026, 10:21:00 CET<br>",
            ),
        ]
    )
    workspace_conv = json.dumps(
        {
            "conversation_turns": [
                {
                    "user_turn": {
                        "prompt": "Génère une feuille de route agile pour la v0.9.7.",
                        "turn_index": 0,
                        "turn_last_modified": "2026-11-28T09:00:00+00:00",
                    }
                },
                {
                    "system_turn": {
                        "text": [{"data": "Voici les 3 jalons recommandés pour la v0.9.7."}]
                    }
                },
            ]
        },
        ensure_ascii=False,
    )
    search_html = _make_html_activity(
        [
            _outer_cell(
                "Recherche",
                'Vous avez recherché\xa0<a href="https://www.google.com/search?q=pytest+tmp_path">pytest tmp_path fixture</a>'
                "<br>29 nov. 2026, 11:00:00 CET<br>",
            ),
            # Domaine sensible caché derrière une redirection Google (doit être bloqué)
            _outer_cell(
                "Recherche",
                'Vous avez recherché\xa0<a href="https://www.google.com/url?q=https://www.ameli.fr/assure">mon compte ameli</a>'
                "<br>29 nov. 2026, 11:05:00 CET<br>",
            ),
        ]
    )
    discover_html = _make_html_activity(
        [
            # Bruit pur de flux Discover sans lien
            _outer_cell("Discover", "616\xa0cartes dans votre flux<br>29 nov. 2026, 12:00:00 CET<br>"),
            # Vrai article cliqué
            _outer_cell(
                "Discover",
                'Vous avez consulté\xa0<a href="https://www.google.com/url?q=https://example.org/ia-locale">Architecture LLM locale sur CPU</a>'
                "<br>29 nov. 2026, 12:05:00 CET<br>",
            ),
        ]
    )
    news_html = _make_html_activity(
        [
            _outer_cell(
                "Google Actualités",
                'A lu\xa0<a href="https://example.com/news/open-source">L&#39;open source européen accélère en 2026</a>'
                "<br>28 nov. 2026, 08:45:00 CET<br>",
            ),
        ]
    )
    # Doublon inter-zip de YouTube dans Mon activité/YouTube
    mon_act_yt_html = _make_html_activity(
        [
            _outer_cell(
                "YouTube",
                'Vous avez regardé\xa0<a href="https://www.youtube.com/watch?v=dup222">Optimiser Python &amp; NumPy CPU</a>'
                '<br><a href="https://www.youtube.com/channel/UC2">PyPerf</a>'
                "<br>29 nov. 2026, 18:30:00 CET<br>",
            ),
        ]
    )
    access_log_csv = (
        "Gaia ID,Activity Timestamp,IP Address,Product Name,Activity Type\n"
        "123,2026-11-29 08:00:00 UTC,127.0.0.1,Gmail,Sync\n"
        "123,2026-11-29 08:05:00 UTC,127.0.0.1,Drive,Sync\n"
    )

    z2 = takeout_dir / "takeout-20261130T044613Z-2-001.zip"
    with zipfile.ZipFile(z2, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/Mon activité/Applications\xa0Gemini/MonActivité.html", gemini_html)
        zf.writestr("Takeout/Mon activité/Applications\xa0Gemini/crash-2026-01-01-deadbeef12345678.txt", "raw crash")
        zf.writestr("Takeout/Gemini dans Workspace/Conversation History/conversation_1774542163.txt", workspace_conv)
        zf.writestr("Takeout/Mon activité/Recherche/MonActivité.html", search_html)
        zf.writestr("Takeout/Mon activité/Discover/MonActivité.html", discover_html)
        zf.writestr("Takeout/Mon activité/Google\xa0Actualités/MonActivité.html", news_html)
        zf.writestr("Takeout/Mon activité/YouTube/MonActivité.html", mon_act_yt_html)
        zf.writestr("Takeout/Actualités/articles.txt", "")
        zf.writestr("Takeout/Activité du journal des accès/Activités.csv", access_log_csv)

    return takeout_dir, [z0, z1, z2]


def test_multipart_takeout_streaming_dedup_privacy_and_multipass_idempotence(tmp_path: Path):
    """
    Valide en base SQLite isolée (tmp_path) :
    - Lecture multi-zip sans mutation des archives source
    - Passe 0 (--dry-run) sans écriture
    - Passe 1 : déduplication inter-zip + garde DST ±1h contre existant + filtrage privé en amont
    - Passe 2 : idempotence exacte (inserted_new == 0, skipped_duplicate == total_valide_passe_1)
    - Schéma v15 intact et 0 mutation sur Vault_Data/ réel
    """
    takeout_dir, zip_paths = _build_split_takeout_fixture(tmp_path)
    zip_hashes_before = {p: _sha256_file(p) for p in zip_paths}

    # Empreinte du fichier DB réel s'il existe pour prouver la non-mutation de Vault_Data/
    real_db = settings.DB_PATH
    real_db_stat_before = (real_db.stat().st_size, real_db.stat().st_mtime_ns) if real_db.exists() else None

    iso_db_path = tmp_path / "telemetry_test.db"
    db = DBManager(db_path=iso_db_path)

    # Pré-insère une vidéo connue avec horodatage CEST (+1h) pour tester la garde DST legacy
    db.insert_historical_footprints_batch(
        [
            HistoricalFootprintRecord(
                source="youtube",
                timestamp=datetime(2026, 10, 15, 19, 0, 0),
                title_or_query="Cours Rust Avancé",
                url="https://www.youtube.com/watch?v=old333",
                channel_or_domain="RustFR",
            )
        ]
    )
    with db.get_ro_connection() as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == 15
        fp_count_initial = conn.execute("SELECT COUNT(*) FROM historical_footprints;").fetchone()[0]
        cm_count_initial = conn.execute("SELECT COUNT(*) FROM chat_messages;").fetchone()[0]
    assert fp_count_initial == 1
    assert cm_count_initial == 0

    # --- PASSE 0 (DRY-RUN) ---
    p0 = ingest_takeout_multipart(inputs=[takeout_dir], db_path=iso_db_path, dry_run=True)
    assert p0.dry_run is True
    assert p0.inserted_new == 8  # 1 gemini + 1 workspace + 2 my_activity (search+discover) + 3 youtube (2 watch + 1 search) + 1 news
    assert p0.by_product["access_log"].inserted_new == 0
    assert p0.by_product["access_log"].ignored_noise == 2
    assert p0.skipped_private == 3  # 1 secret gemini + 1 ameli search + 1 sante youtube
    assert p0.skipped_duplicate == 2  # 1 inter-zip dup222 + 1 legacy DST old333

    # Vérifier que Passe 0 n'a RIEN écrit en base
    with db.get_ro_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM historical_footprints;").fetchone()[0] == fp_count_initial
        assert conn.execute("SELECT COUNT(*) FROM chat_messages;").fetchone()[0] == cm_count_initial

    # --- PASSE 1 (RÉELLE) ---
    p1 = ingest_takeout_multipart(inputs=[takeout_dir], db_path=iso_db_path, dry_run=False)
    assert p1.inserted_new == p0.inserted_new == 8
    assert p1.skipped_duplicate == 2
    assert p1.skipped_private == 3
    assert p1.quality.empty_or_truncated_count == 0
    assert p1.quality.duplicate_insert_collisions == 0
    assert p1.quality.privacy_leaks_in_new == 0
    assert p1.quality.mojibake_or_html_leak_count == 0

    with db.get_ro_connection() as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == 15
        fp_rows = conn.execute("SELECT source, title_or_query, url FROM historical_footprints;").fetchall()
        cm_rows = conn.execute("SELECT session_id, user_prompt FROM chat_messages;").fetchall()

    # 1 initial + 6 nouveaux footprints (2 watch + 1 yt_search + 1 google_search + 1 discover + 1 news)
    assert len(fp_rows) == 7
    # 2 nouveaux messages chat (1 gemini + 1 gemini_workspace)
    assert len(cm_rows) == 2

    # Aucune fuite privée persistée
    all_persisted_text = " ".join(str(r[1]) for r in fp_rows) + " " + " ".join(str(r[1]) for r in cm_rows)
    assert "SuperSecret999" not in all_persisted_text
    assert "ameli" not in all_persisted_text.lower()
    assert "ordonnance" not in all_persisted_text.lower()
    # Vérifier le dépaquetage de redirection Google URL sur Discover
    discover_urls = [r[2] for r in fp_rows if r[0] == "google_discover"]
    assert discover_urls == ["https://example.org/ia-locale"]

    # --- PASSE 2 (RE-RUN IMMÉDIAT : IDEMPOTENCE 100 % EXACTE) ---
    p2 = ingest_takeout_multipart(inputs=zip_paths, db_path=iso_db_path, dry_run=False)
    assert p2.inserted_new == 0
    assert p2.skipped_duplicate == p1.total_valid == 10
    assert p2.skipped_private == p1.skipped_private == 3
    assert p2.ignored_noise == p1.ignored_noise

    # Rapport d'audit Markdown propre et sans fuite
    md = render_takeout_audit_markdown(pass0=p0, pass1=p1, pass2=p2)
    assert "PASS (100 % exacte)" in md
    assert "SuperSecret999" not in md
    assert "ameli" not in md.lower()

    # Non-mutation absolue des archives .zip source et de Vault_Data/ réel
    assert {p: _sha256_file(p) for p in zip_paths} == zip_hashes_before
    if real_db_stat_before is not None:
        assert (real_db.stat().st_size, real_db.stat().st_mtime_ns) == real_db_stat_before


def test_access_log_opt_in_and_cli_multipass(tmp_path: Path):
    """Vérifie le flag --include-access-log et le flux CLI --multipass-audit."""
    _, zip_paths = _build_split_takeout_fixture(tmp_path)
    iso_db = tmp_path / "cli_test.db"
    audit_md = tmp_path / "audit_out.md"
    json_out = tmp_path / "audit_out.json"

    # CLI multipasse avec liste explicite de chemins .zip + --include-access-log
    rc = cli_main(
        [
            "--input",
            *[str(p) for p in zip_paths],
            "--db-path",
            str(iso_db),
            "--include-access-log",
            "--multipass-audit",
            str(audit_md),
            "--json-out",
            str(json_out),
        ]
    )
    assert rc == 0
    assert audit_md.exists()
    assert json_out.exists()

    payload = json.loads(json_out.read_text(encoding="utf-8"))
    # Avec --include-access-log, les 2 lignes CSV sont ingérées en Passe 1 puis dédupliquées en Passe 2
    assert payload["pass1"]["by_product"]["access_log"]["inserted_new"] == 2
    assert payload["pass2"]["totals"]["inserted_new"] == 0
    assert payload["pass2"]["totals"]["skipped_duplicate"] == payload["pass1"]["totals"]["total_valid"]

    # Vérifier le déterminisme de compute_entry_hash
    ts = datetime(2026, 11, 29, 12, 0, 0)
    h1 = compute_entry_hash("youtube", ts, "  Python   &amp;  SQLite\xa0WAL ")
    h2 = compute_entry_hash("youtube", ts, "python & sqlite wal")
    assert h1 == h2 and len(h1) == 64

    # Vérifier SQLite integrity_check
    conn = sqlite3.connect(str(iso_db))
    assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
    conn.close()


def test_repaired_truncated_json_never_passes_as_success_and_falls_back(tmp_path: Path, monkeypatch):
    """
    Garde-fou anti-troncature silencieuse post-`repair_truncated_json` (v0.9.7) :
    - Un JSON réparé coupé en milieu de phrase (ou sans `sub_topic`) est rejeté par
      `validate_distilled_concept_completeness`.
    - En Vague 1, il bascule automatiquement en Vague 2 (`wave2_26b_nothink`).
    - Si toutes les vagues restent tronquées, la session tombe en quarantaine (`failed_fallback`)
      et ne passe jamais en `success` silencieux.
    """
    from contextlib import nullcontext
    from src.database.db_manager import ChatSessionRecord
    from src.ingestors.takeout_ingestor import (
        DistilledConceptSchema,
        validate_distilled_concept_completeness,
    )
    from src.ingestors.takeout_multipart import distill_pending_takeout_sessions
    from src.llm.ollama_client import llm_client, repair_truncated_json

    # 1a. JSON tronqué réparé par repair_truncated_json sans ponctuation précédente (étape 4 : garde la coupe mid-sentence)
    raw_mid_sentence_json = (
        '{"is_worth_indexing": true, '
        '"concept_title": "Optimisation Multimodale VRAM", '
        '"slug": "optimisation-multimodale-vram", '
        '"semantic_topic": "IA_et_LLM_Local", '
        '"tags": [], '
        '"summary_1_line": "Validation du jalon M4 et gestion VRAM sous Windows.", '
        '"synthesized_markdown_body": "### Arbitrages\\n* **Lifecycle :** Le statut de'
    )
    repaired_mid = repair_truncated_json(raw_mid_sentence_json)
    repaired_obj = DistilledConceptSchema.model_validate(json.loads(repaired_mid))
    defects_mid = validate_distilled_concept_completeness(repaired_obj)
    assert any(d.startswith("TRUNCATED_SENTENCE") for d in defects_mid), f"Défaut TRUNCATED_SENTENCE attendu : {defects_mid}"
    assert "MISSING_SUB_TOPIC" in defects_mid

    # 1b. JSON tronqué coupé par repair_truncated_json sur un point antérieur (étape 3 : perd sub_topic & champs finaux)
    raw_earlier_dot_json = (
        '{"is_worth_indexing": true, '
        '"concept_title": "Optimisation Multimodale VRAM", '
        '"slug": "optimisation-multimodale-vram", '
        '"semantic_topic": "IA_et_LLM_Local", '
        '"tags": [], '
        '"summary_1_line": "Validation du jalon M4 et gestion VRAM sous Windows.", '
        '"synthesized_markdown_body": "### Contexte\\nTest VRAM.\\n\\n### Arbitrages\\n* **Lifecycle :** Le statut de'
    )
    repaired_dot = repair_truncated_json(raw_earlier_dot_json)
    repaired_dot_obj = DistilledConceptSchema.model_validate(json.loads(repaired_dot))
    defects_dot = validate_distilled_concept_completeness(repaired_dot_obj)
    assert "MISSING_SUB_TOPIC" in defects_dot

    # Objet complet valide (doit passer avec 0 défaut)
    valid_obj = DistilledConceptSchema(
        is_worth_indexing=True,
        concept_title="Optimisation Multimodale VRAM",
        slug="optimisation-multimodale-vram",
        semantic_topic="IA_et_LLM_Local",
        tags=["vram", "onnx", "kokoro"],
        summary_1_line="Validation du jalon M4 et gestion VRAM sous Windows.",
        synthesized_markdown_body=(
            "### Contexte\nValidation du jalon M4.\n\n"
            "### Arbitrages & Architecture\n* **Lifecycle :** Le statut de pré-chargement est isolé sur CPU."
        ),
        related_concepts=["Architecture LLM Locale", "Orchestration VRAM"],
        sub_topic="Local_AI_Stack",
        entities=["Kokoro", "ComfyUI"],
    )
    assert validate_distilled_concept_completeness(valid_obj) == []

    # 2. Test end-to-end isolé sur tmp_path (zéro mutation de Vault_Data/ réel)
    monkeypatch.setattr(settings, "VAULT_ROOT", tmp_path / "vault_iso")
    settings.ensure_directories()
    iso_db = settings.DB_PATH
    db = DBManager(db_path=iso_db)

    def _seed_session(sid: str) -> None:
        ts0 = datetime(2026, 11, 15, 21, 43, 0)
        ts1 = datetime(2026, 11, 15, 21, 45, 0)
        ts2 = datetime(2026, 11, 15, 21, 48, 0)
        db.insert_chat_messages_batch(
            [
                (sid, 1, ts0, "A" * 120, "Réponse 1", 120),
                (sid, 2, ts1, "B" * 120, "Réponse 2", 120),
                (sid, 3, ts2, "C" * 120, "Réponse 3", 120),
            ]
        )
        db.insert_chat_sessions_batch(
            [
                ChatSessionRecord(
                    session_id=sid,
                    timestamp_start=ts0,
                    timestamp_end=ts2,
                    turn_count=3,
                    user_char_count=360,
                    summary="Test troncature",
                    distillation_status="pending",
                )
            ]
        )

    _seed_session("sess_recover_wave2")
    _seed_session("sess_always_truncated")

    monkeypatch.setattr(llm_client, "vram_session", lambda: nullcontext())
    monkeypatch.setattr(llm_client, "is_alive", lambda: True)
    monkeypatch.setattr(llm_client, "ensure_local_gguf_models", lambda: {})
    monkeypatch.setattr(llm_client, "force_clear_vram", lambda: 14.0)
    monkeypatch.setattr(llm_client, "unload_model", lambda *a, **kw: None)
    monkeypatch.setattr(llm_client, "unload_all_models", lambda: None)

    call_log = []

    def _fake_generate_structured(*, prompt, enable_thinking=True, model="", **kwargs):
        call_log.append((enable_thinking, model))
        # Cas 1 : sess_recover_wave2 échoue en Vague 1 (tronqué) puis réussit en Vague 2
        if enable_thinking:
            return repaired_obj
        if len(call_log) == 3:
            return valid_obj
        # Cas 2 : sess_always_truncated reste tronqué en Vague 2 et Vague 3 -> quarantaine
        return repaired_obj

    monkeypatch.setattr(llm_client, "generate_structured", _fake_generate_structured)

    report = distill_pending_takeout_sessions(
        db_path=iso_db,
        sync_vectors=False,
        compile_drive=False,
        session_ids=["sess_recover_wave2", "sess_always_truncated"],
        force_redistill=True,
    )
    by_sid = {d["session_id"]: d for d in report["processed_sessions"]}
    assert by_sid["sess_recover_wave2"]["status"] == "success"
    assert by_sid["sess_recover_wave2"]["wave"] == "wave2_26b_nothink"
    assert by_sid["sess_always_truncated"]["status"] == "failed_fallback"
    assert by_sid["sess_always_truncated"]["wave"] == "wave3_quarantine"

    # Vérifier en SQLite que sess_always_truncated n'est PAS passé en success
    s_quar = db.get_chat_session_by_id("sess_always_truncated")
    assert s_quar is not None and s_quar["distillation_status"] == "failed_fallback"


