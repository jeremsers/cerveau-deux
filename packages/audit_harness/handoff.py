"""
Compilateur `LATEST_HANDOFF.md` strictement plafonné à `<= 150 Ko` (`<= 153 600` octets)
— `packages/audit_harness/handoff.py` (0 Mo VRAM).

Garanties :
- Compression structurelle par blocs/lignes complètes : ne coupe JAMAIS une phrase ni un
  tableau Markdown en plein milieu, même avec 500+ traces synthétiques en entrée.
- Vérification mécanique `PRIVACY_TOPIC_LEAK = 0` avant écriture disque.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from packages.audit_harness.runner import CampaignReport, PairedDuelCase
from packages.audit_harness.sweeps import Grid2DReport, OFATReport
from packages.audit_harness.triage import DEFAULT_PRIVATE_TOPICS

MAX_HANDOFF_BYTES_DEFAULT = 153_600  # 150 Ko strict


def _byte_len(text: str) -> int:
    return len(text.encode("utf-8"))


def compile_latest_handoff(
    campaign: CampaignReport,
    ofat: Optional[OFATReport],
    grid_2d: Optional[Grid2DReport],
    paired_duels: Sequence[PairedDuelCase],
    output_path: Path,
    max_bytes: int = MAX_HANDOFF_BYTES_DEFAULT,
    extra_grids: Sequence[Grid2DReport] = (),
    metadata: Optional[Dict[str, Any]] = None,
    extra_traces: Sequence[Dict[str, Any]] = (),
    private_topics: Sequence[str] = DEFAULT_PRIVATE_TOPICS,
) -> Path:
    """
    Compile le rapport de passation externe `LATEST_HANDOFF.md` sous plafond dur `<= max_bytes`
    (150 Ko par défaut) sans jamais tronquer au milieu d'une phrase ou d'un tableau Markdown.
    """
    meta = metadata or {}
    verdict = "GO PRODUCTION" if (campaign.all_passed and campaign.triage.total_defects() == 0) else "NO-GO"

    # Construction de sections autonomes, classées par ordre de priorité décroissante
    sections: List[str] = []

    # 1. En-tête exécutif
    header_lines = [
        "# LATEST_HANDOFF — Audit Final & Calibration Étape 2 (`cerveau-deux`)",
        "",
        f"- **Verdict Gate Finale :** **`{verdict}`**",
        f"- **Date d'exécution (UTC) :** `{campaign.executed_at_utc}`",
        f"- **Dataset SHA-256 :** `{campaign.dataset_sha256[:16]}`",
        f"- **Graines CRN :** `{campaign.seeds}`",
        f"- **Score global agrégé :** `{campaign.overall_score:.4f}`",
        "- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)",
    ]
    for k, v in sorted(meta.items()):
        header_lines.append(f"- **{k} :** `{v}`")
    sections.append("\n".join(header_lines))

    # 2. Synthèse des 5 Sondes Obligatoires
    probe_lines = [
        "## 1. Synthèse des 5 Sondes Obligatoires (CRN)",
        "",
        "| Sonde | Score moyen | Score min | Écart-type | Latence p95 (ms) | Fuites privées | Statut |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for pid, summary in campaign.probe_summaries.items():
        st = "PASS" if summary.passed else "FAIL"
        probe_lines.append(
            f"| `{pid}` | `{summary.mean_score:.4f}` | `{summary.min_score:.4f}` | "
            f"`{summary.std_score:.4f}` | `{summary.p95_latency_ms:.2f}` | `{summary.privacy_leaks}` | **{st}** |"
        )
    sections.append("\n".join(probe_lines))

    # 3. Drapeaux de triage mécanique (7 drapeaux obligatoires)
    triage_lines = [
        "## 2. Drapeaux de Triage Mécanique",
        "",
        "| Drapeau | Occurrences | Statut |",
        "| :--- | :---: | :---: |",
    ]
    for flag_name, count in campaign.triage.as_dict().items():
        triage_lines.append(f"| `{flag_name}` | `{count}` | {'OK' if count == 0 else 'ALERTE'} |")
    sections.append("\n".join(triage_lines))

    # 4. Balayage OFAT sur les 7 hyperparamètres
    if ofat is not None and ofat.curves:
        ofat_lines = [
            "## 3. Calibration OFAT (7 Hyperparamètres)",
            "",
            "| Hyperparamètre | Nominal | Retenu | Plateau stable | Amplitude score |",
            "| :--- | :---: | :---: | :---: | :---: |",
        ]
        for pname, curve in ofat.curves.items():
            ofat_lines.append(
                f"| `{pname}` | `{curve.nominal_value}` | `{curve.recommended_value}` | "
                f"`[{curve.plateau_min}, {curve.plateau_max}]` | `{curve.score_spread:.4f}` |"
            )
        sections.append("\n".join(ofat_lines))

    # 5. Grilles 2D de Pareto
    all_grids: List[Grid2DReport] = []
    if grid_2d is not None:
        all_grids.append(grid_2d)
    all_grids.extend(extra_grids)
    if all_grids:
        g_lines = [
            "## 4. Grilles 2D & Optimums de Pareto",
            "",
            "| Couple 2D | Optimum (x, y) | Score Pareto | Cellules évaluées |",
            "| :--- | :---: | :---: | :---: |",
        ]
        for g in all_grids:
            g_lines.append(
                f"| `{g.param_x} × {g.param_y}` | `({g.best_x}, {g.best_y})` | "
                f"`{g.best_score:.4f}` | `{len(g.cells)}` |"
            )
        sections.append("\n".join(g_lines))

    # 6. Duels qualitatifs appariés (RAG plat v0.9.6 vs Compilateur Étape 2)
    if paired_duels:
        duel_lines = ["## 5. Duels Qualitatifs Appariés (RAG plat v0.9.6 vs Compilateur Étape 2)", ""]
        for d in paired_duels:
            duel_lines.extend(
                [
                    f"### {d.duel_id} — {d.title}",
                    f"- **Scénario :** {d.scenario}",
                    f"- **Baseline RAG plat v0.9.6 :** {d.baseline_rag_summary}",
                    f"- **Compilateur Étape 2 :** {d.compiler_v2_summary}",
                    f"- **Verdict :** `{d.winner}`",
                    "",
                ]
            )
        sections.append("\n".join(duel_lines).rstrip())

    # Assemblage prioritaire sous budget strict (jamais de coupe au milieu d'un bloc)
    footer = "\n---\n_Généré automatiquement par `packages/audit_harness` (0 Mo VRAM, plafond strict <= 150 Ko)._\n"
    budget = int(max_bytes) - _byte_len(footer)
    if budget < 256:
        raise ValueError(f"max_bytes trop petit pour générer un LATEST_HANDOFF intègre ({max_bytes}).")

    assembled_parts: List[str] = []
    used = 0
    for sec in sections:
        sep = "\n\n" if assembled_parts else ""
        cost = _byte_len(sep + sec)
        if used + cost <= budget:
            assembled_parts.append(sec)
            used += cost

    # 7. Annexe traces synthétiques (compressée structurellement ligne par ligne si extra_traces fourni)
    if extra_traces:
        trace_header = (
            "\n\n## 6. Annexe Traces Synthétiques (Compression Structurelle)\n\n"
            "| # | Trace ID | Statut | Score |\n"
            "| :-: | :--- | :---: | :---: |"
        )
        summary_note_reserve = 140
        if used + _byte_len(trace_header) + summary_note_reserve <= budget:
            rows_emitted: List[str] = [trace_header]
            cur_used = used + _byte_len(trace_header)
            included = 0
            for idx, tr in enumerate(extra_traces, start=1):
                tid = str(tr.get("id", f"tr_{idx:03d}")).replace("|", "/")
                st = str(tr.get("status", "ok")).replace("|", "/")
                sc = f"{float(tr.get('score', 1.0)):.3f}"
                row = f"\n| {idx} | `{tid}` | `{st}` | `{sc}` |"
                row_bytes = _byte_len(row)
                if cur_used + row_bytes + summary_note_reserve > budget:
                    break
                rows_emitted.append(row)
                cur_used += row_bytes
                included += 1

            omitted = len(extra_traces) - included
            if omitted > 0:
                rows_emitted.append(
                    f"\n\n_Compression structurelle appliquée : {included}/{len(extra_traces)} traces affichées "
                    f"({omitted} traces agrégées pour respecter le plafond strict de {max_bytes} octets)._"
                )
            assembled_parts.append("".join(rows_emitted).lstrip("\n"))

    final_text = "\n\n".join(assembled_parts).rstrip() + "\n" + footer

    # Contrôle mécanique de confidentialité avant écriture disque
    for priv in private_topics:
        if priv and priv in final_text:
            raise ValueError(f"Fuite de confidentialité détectée dans LATEST_HANDOFF.md : '{priv}'.")

    if _byte_len(final_text) > int(max_bytes):
        raise ValueError(
            f"Dépassement du plafond {max_bytes} octets : {_byte_len(final_text)} octets."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(final_text, encoding="utf-8")
    return output_path
