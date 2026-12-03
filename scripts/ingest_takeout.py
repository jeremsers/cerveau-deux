"""
CLI d'ingestion Google Takeout multi-parties, streaming et idempotente (v0.9.7).

Exemples :
  # Passe 0 (dry-run sans écriture en base) :
  python scripts/ingest_takeout.py --input takeout_raw --dry-run

  # Passe 1 (ingestion réelle du delta uniquement) :
  python scripts/ingest_takeout.py --input takeout_raw

  # Liste explicite d'archives découpées :
  python scripts/ingest_takeout.py --input takeout_raw/part1.zip takeout_raw/part2.zip

  # Protocole complet multipasse (Passe 0 -> Passe 1 -> Passe 2 + rapport Markdown) :
  python scripts/ingest_takeout.py --input takeout_raw --multipass-audit audits/TAKEOUT_INGEST_AUDIT_v097.md
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import List, Optional, Sequence

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.ingestors.takeout_multipart import (
    PRODUCT_BUCKETS,
    PRODUCT_LABELS,
    TakeoutRunSummary,
    distill_pending_takeout_sessions,
    ingest_takeout_multipart,
    render_takeout_audit_markdown,
)


def _print_summary(title: str, summary: TakeoutRunSummary) -> None:
    print(f"\n=== {title} ({'DRY-RUN' if summary.dry_run else 'WRITE'}) ===")
    print(f"Archives ({len(summary.zip_files)}) : {', '.join(summary.zip_files)}")
    print(f"Fichiers virtuels : {summary.virtual_file_count} | Durée : {summary.duration_sec:.2f}s")
    print(f"Base SQLite : {summary.db_path}")
    print(
        f"{'Produit':<32} {'Scannés':>9} {'Nouveaux':>9} {'Doublons':>9} {'Privés':>8} {'Bruit':>8}"
    )
    print("-" * 82)
    for bucket in PRODUCT_BUCKETS:
        st = summary.by_product[bucket]
        label = f"{PRODUCT_LABELS.get(bucket, bucket)} ({bucket})"
        print(
            f"{label[:32]:<32} {st.total_scanned:>9,} {st.inserted_new:>9,} "
            f"{st.skipped_duplicate:>9,} {st.skipped_private:>8,} {st.ignored_noise:>8,}"
        )
    print("-" * 82)
    print(
        f"{'TOTAL':<32} {summary.total_scanned:>9,} {summary.inserted_new:>9,} "
        f"{summary.skipped_duplicate:>9,} {summary.skipped_private:>8,} {summary.ignored_noise:>8,}"
    )
    if summary.new_min_ts or summary.new_max_ts:
        print(f"Plage du delta : {summary.new_min_ts} -> {summary.new_max_ts}")
    print(
        f"Qualité : empty={summary.quality.empty_or_truncated_count}, "
        f"collisions={summary.quality.duplicate_insert_collisions}, "
        f"privacy_leaks={summary.quality.privacy_leaks_in_new}, "
        f"mojibake={summary.quality.mojibake_or_html_leak_count}, "
        f"ignored_technical_noise={summary.ignored_technical_noise:,}"
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingestion Google Takeout multi-parties en streaming (idempotente, 0 Mo VRAM)."
    )
    parser.add_argument(
        "--input",
        nargs="+",
        required=False,
        default=None,
        help="Dossier contenant les archives .zip ou liste explicite de chemins .zip.",
    )
    parser.add_argument(
        "--distill-llm",
        action="store_true",
        help="Lance la passe LLM (3 vagues VRAM) sur les nouvelles sessions `pending` + synchro LanceDB/Drive.",
    )
    parser.add_argument(
        "--max-distill-sessions",
        type=int,
        default=None,
        help="Limite optionnelle du nombre de sessions `pending` distillées par le LLM (défaut : toutes).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Passe 0 lecture seule : compte les nouvelles entrées sans écrire en base.",
    )
    parser.add_argument(
        "--include-access-log",
        action="store_true",
        help="Inclut 'Activité du journal des accès' (ignoré par défaut comme bruit technique).",
    )
    parser.add_argument(
        "--db-path",
        type=str,
        default=None,
        help="Chemin explicite de la base SQLite (par défaut : settings.DB_PATH).",
    )
    parser.add_argument(
        "--exclude-topics",
        type=str,
        default=None,
        help="Liste séparée par virgules de macro-catégories à exclure en amont (défaut : DRIVE/MCP_EXCLUDED_TOPICS).",
    )
    parser.add_argument(
        "--multipass-audit",
        type=str,
        default=None,
        help="Exécute Passe 0 (dry-run) -> Passe 1 (réelle) -> Passe 2 (idempotence) et écrit le rapport Markdown.",
    )
    parser.add_argument(
        "--json-out",
        type=str,
        default=None,
        help="Optionnel : enregistre le résumé structuré en JSON.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Active les logs détaillés.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    exclude_topics: Optional[List[str]] = None
    if args.exclude_topics is not None:
        exclude_topics = [t.strip() for t in args.exclude_topics.split(",") if t.strip()]

    if not args.input and not args.distill_llm:
        parser.error("Spécifiez --input <dossier_ou_zips> et/ou --distill-llm.")

    if args.multipass_audit:
        if args.dry_run:
            parser.error("--multipass-audit ne peut pas être combiné avec --dry-run seul.")
        if not args.input:
            parser.error("--multipass-audit exige --input.")
        pass0 = ingest_takeout_multipart(
            inputs=args.input,
            db_path=args.db_path,
            dry_run=True,
            include_access_log=args.include_access_log,
            exclude_topics=exclude_topics,
        )
        _print_summary("PASSE 0 (DRY-RUN)", pass0)

        pass1 = ingest_takeout_multipart(
            inputs=args.input,
            db_path=args.db_path,
            dry_run=False,
            include_access_log=args.include_access_log,
            exclude_topics=exclude_topics,
        )
        _print_summary("PASSE 1 (INGESTION RÉELLE)", pass1)

        pass2 = ingest_takeout_multipart(
            inputs=args.input,
            db_path=args.db_path,
            dry_run=False,
            include_access_log=args.include_access_log,
            exclude_topics=exclude_topics,
        )
        _print_summary("PASSE 2 (VÉRIFICATION IDEMPOTENCE)", pass2)

        report_md = render_takeout_audit_markdown(pass0=pass0, pass1=pass1, pass2=pass2)
        audit_path = Path(args.multipass_audit)
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        audit_path.write_text(report_md, encoding="utf-8")
        print(f"\nRapport d'audit écrit : {audit_path.resolve()}")

        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(
                json.dumps(
                    {
                        "pass0": pass0.to_dict(),
                        "pass1": pass1.to_dict(),
                        "pass2": pass2.to_dict(),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        idempotent = pass2.inserted_new == 0 and pass2.skipped_duplicate == pass1.total_valid
        if not idempotent:
            print(
                f"[ERREUR IDEMPOTENCE] Passe 2 inserted_new={pass2.inserted_new}, "
                f"skipped_duplicate={pass2.skipped_duplicate} != total_valide_passe_1={pass1.total_valid}",
                file=sys.stderr,
            )
            return 2
        return 0

    summary: Optional[TakeoutRunSummary] = None
    if args.input:
        summary = ingest_takeout_multipart(
            inputs=args.input,
            db_path=args.db_path,
            dry_run=args.dry_run,
            include_access_log=args.include_access_log,
            exclude_topics=exclude_topics,
        )
        _print_summary("INGESTION TAKEOUT MULTI-PARTIES", summary)

    llm_report = None
    if args.distill_llm and not args.dry_run:
        print("\n=== PASSE LLM DELTA (3 VAGUES VRAM + LANCEDB + DRIVE) ===", flush=True)
        llm_report = distill_pending_takeout_sessions(
            db_path=args.db_path,
            max_sessions=args.max_distill_sessions,
        )
        print(
            f"Distillation achevée en {llm_report['duration_sec']}s : "
            f"pending={llm_report['pending_found']} | success={llm_report['distilled_success']} | "
            f"noise={llm_report['llm_noise']} | quarantined={llm_report['quarantined']} | "
            f"deferred={llm_report['deferred']} | linked_fp={llm_report['linked_footprints']} | "
            f"episodic_days={llm_report['episodic_days_updated']} | indexed_concepts={llm_report['indexed_concepts_count']}",
            flush=True,
        )

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        payload = {}
        if summary is not None:
            payload = summary.to_dict()
        if llm_report is not None:
            if summary is not None:
                payload["llm_distillation"] = llm_report
            else:
                payload = llm_report
        out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

