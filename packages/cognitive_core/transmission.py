"""
Projecteur de Transmission — Étage 5/7 pur CPU (0 Mo VRAM).

Traduit les sorties des Étages 1 à 6 en :
1. Un `CompiledCognitiveFrame` conforme au contrat JSON §5.1 de la Bible (plafond K <= 3,
   plafond `max_alerts <= 3` sur les isomorphismes, filtrage amont `exclude_topics`).
2. Un bloc d'en-tête compact (`render_header_block`) strictement <= `max_chars`, déterministe,
   sans aucun guillemet littéral (`QUOTE_LEAK = 0`) et sans aucune troncature en milieu de
   phrase (`TRUNCATED_SENTENCE = 0`).

Invariants de frontières :
- Dépend uniquement de `packages/schemas`, `packages/cognitive_core/pipeline_stages` et stdlib.
- Zéro import `src/`, `apps/*`, GPU ou `packages/llm_runtime`.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set

from pydantic import BaseModel, ConfigDict, Field

from packages.cognitive_core.pipeline_stages import (
    DualIntegralResult,
    MicroParallaxResult,
    RegimeAllocation,
)
from packages.schemas.contracts import (
    _FORBIDDEN_QUOTE_CHARS,
    AxisProjectionState,
    CompiledCognitiveFrame,
)

_WHITESPACE_RE = re.compile(r"\s+")


def _clean_text(text: str, strip_literal_quotes: bool = True) -> str:
    """Nettoie les espaces multiples et supprime tout guillemet littéral si demandé."""
    raw = str(text or "")
    if strip_literal_quotes:
        raw = "".join(" " if ch in _FORBIDDEN_QUOTE_CHARS else ch for ch in raw)
    return _WHITESPACE_RE.sub(" ", raw).strip()


def _is_path_excluded(path: Optional[str], excluded_set: Set[str]) -> bool:
    if not path or not excluded_set:
        return False
    clean = path.strip().strip("/")
    if not clean:
        return False
    macro = clean.split("/", 1)[0].strip()
    return macro in excluded_set or clean in excluded_set


def _extract_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


class TransmissionRenderOptions(BaseModel):
    """Options de rendu compact du Projecteur de Transmission (Étage 7)."""

    model_config = ConfigDict(extra="forbid")

    max_chars: int = Field(default=2400, ge=120)
    include_evidence_ids: bool = True
    include_isomorphisms: bool = True
    strip_literal_quotes: bool = True
    exclude_topics: List[str] = Field(default_factory=list)
    max_isomorphisms: int = Field(default=3, ge=0, le=3)


class ContextTransmissionProjector:
    """
    Assemble le `CompiledCognitiveFrame` canonique et le projette en bloc d'en-tête compact
    garantissant :
    - Plafonds de cardinalité respectés avant sérialisation (`K <= 3`, `max_alerts <= 3`).
    - Filtrage de confidentialité `exclude_topics` avant sérialisation et au rendu.
    - Zéro guillemet littéral (`QUOTE_LEAK = 0`) et zéro phrase tronquée (`TRUNCATED_SENTENCE = 0`).
    """

    def __init__(self, axis_labels: Optional[Dict[str, str]] = None) -> None:
        self._axis_labels: Dict[str, str] = {
            str(k): _clean_text(v, strip_literal_quotes=True)
            for k, v in (axis_labels or {}).items()
        }

    def _label_for_axis(self, axis_id: str, extra_labels: Optional[Dict[str, str]], strip_quotes: bool) -> str:
        raw = (extra_labels or {}).get(axis_id) or self._axis_labels.get(axis_id) or axis_id.replace("_", " ")
        return _clean_text(raw, strip_literal_quotes=strip_quotes)

    def build_frame(
        self,
        active_branch: str,
        regime: RegimeAllocation,
        active_axes: Sequence[AxisProjectionState],
        dual_results: Sequence[DualIntegralResult],
        micro_parallax: MicroParallaxResult,
        macro_delta: Optional[Any] = None,
        isomorphisms: Sequence[Any] = (),
        evidence_belief_ids: Sequence[str] = (),
        now: Optional[datetime] = None,
        exclude_topics: Optional[Sequence[str]] = None,
        max_isomorphisms: int = 3,
        belief_topics: Optional[Dict[str, str]] = None,
        axis_linked_nodes: Optional[Dict[str, Optional[str]]] = None,
    ) -> CompiledCognitiveFrame:
        """
        Construit un `CompiledCognitiveFrame` validé conforme à la Bible §5.1 :
        - Applique `exclude_topics` avant toute sérialisation (isomorphismes, macro-delta,
          angles morts, preuves).
        - Plafonne `active_axes` à `regime.budget_k <= 3` et `isomorphisms` à `max_alerts <= 3`.
        """
        now_dt = now or datetime.now(timezone.utc)
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)

        excluded_set: Set[str] = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
        branch_clean = _clean_text(active_branch, strip_literal_quotes=True) or "general"
        if _is_path_excluded(branch_clean, excluded_set):
            branch_clean = "general"

        # 1. Plafond dur K <= regime.regime_k <= 3 et filtrage confidentialité des axes
        k_cap = min(int(regime.regime_k), 3)
        filtered_axes: List[AxisProjectionState] = []
        for ax in active_axes:
            linked = (axis_linked_nodes or {}).get(ax.axis_id)
            if _is_path_excluded(linked, excluded_set):
                continue
            children = [
                ch
                for ch in ax.children
                if not _is_path_excluded((axis_linked_nodes or {}).get(ch.axis_id), excluded_set)
            ][:3]
            filtered_axes.append(
                AxisProjectionState(
                    axis_id=ax.axis_id,
                    level=ax.level,
                    mu=ax.mu,
                    variance=ax.variance,
                    delta_theta=ax.delta_theta,
                    unfolded=bool(ax.unfolded and children),
                    children=children,
                )
            )
            if len(filtered_axes) >= k_cap:
                break

        # 2. Agrégation des résultats dual integral / coutures
        hot_dissonance = any(bool(r.hot_dissonance) for r in dual_results)
        is_seam = any(bool(r.is_seam) for r in dual_results) or bool(micro_parallax.pivot_detected)
        seam_summaries: List[Dict[str, Any]] = []
        for r in dual_results:
            if _is_path_excluded((axis_linked_nodes or {}).get(r.axis_id), excluded_set):
                continue
            if r.is_seam or r.hot_dissonance or r.seam_qualification != "stable":
                seam_summaries.append(
                    {
                        "axis_id": r.axis_id,
                        "qualification": r.seam_qualification,
                        "j_total": round(float(r.j_total), 4),
                        "hot_dissonance": bool(r.hot_dissonance),
                        "is_seam": bool(r.is_seam),
                    }
                )

        # 3. Filtrage amont des angles morts, macro-delta, isomorphismes (<= 3) et preuves
        safe_blind_spots = [
            aid
            for aid in micro_parallax.blind_spots
            if not _is_path_excluded((axis_linked_nodes or {}).get(aid), excluded_set)
        ]

        macro_summary: Optional[Dict[str, Any]] = None
        if macro_delta is not None:
            m_path = str(_extract_attr(macro_delta, "node_path", "") or "")
            if m_path and not _is_path_excluded(m_path, excluded_set):
                macro_summary = {
                    "node_path": _clean_text(m_path, strip_literal_quotes=True),
                    "snapshot_t1": str(_extract_attr(macro_delta, "snapshot_t1", "")),
                    "snapshot_t2": str(_extract_attr(macro_delta, "snapshot_t2", "")),
                    "branch_drift_norm": round(float(_extract_attr(macro_delta, "branch_drift_norm", 0.0)), 4),
                    "cosine_stability": round(float(_extract_attr(macro_delta, "cosine_stability", 1.0)), 4),
                    "primary_shifted_axis": _extract_attr(macro_delta, "primary_shifted_axis", None),
                }

        iso_cap = max(0, min(int(max_isomorphisms), 3))
        iso_candidates: List[Dict[str, Any]] = []
        for alert in isomorphisms:
            src_b = str(_extract_attr(alert, "source_branch", "") or "")
            tgt_b = str(_extract_attr(alert, "target_branch", "") or "")
            if not tgt_b or _is_path_excluded(src_b, excluded_set) or _is_path_excluded(tgt_b, excluded_set):
                continue
            raw_eids = list(_extract_attr(alert, "supporting_evidence_ids", ()) or ())
            safe_eids = [
                _clean_text(str(e), strip_literal_quotes=True)
                for e in raw_eids
                if e and not _is_path_excluded((belief_topics or {}).get(str(e)), excluded_set)
            ][:3]
            iso_candidates.append(
                {
                    "source_branch": _clean_text(src_b, strip_literal_quotes=True),
                    "target_branch": _clean_text(tgt_b, strip_literal_quotes=True),
                    "cosine_similarity": round(float(_extract_attr(alert, "cosine_similarity", 0.0)), 4),
                    "confidence": str(_extract_attr(alert, "confidence", "medium")),
                    "shared_axis_id": _extract_attr(alert, "shared_axis_id", None),
                    "supporting_evidence_ids": safe_eids,
                }
            )
        iso_candidates.sort(key=lambda item: (-item["cosine_similarity"], item["target_branch"]))
        safe_isomorphisms = iso_candidates[:iso_cap]

        # Preuves filtrées et dédupliquées
        seen_ev: Set[str] = set()
        safe_evidence: List[str] = []
        for eid in evidence_belief_ids:
            clean_eid = _clean_text(str(eid), strip_literal_quotes=True)
            if not clean_eid or clean_eid in seen_ev:
                continue
            if _is_path_excluded((belief_topics or {}).get(clean_eid), excluded_set):
                continue
            seen_ev.add(clean_eid)
            safe_evidence.append(clean_eid)

        # Posture analytique lisible
        if hot_dissonance:
            posture = "confrontation_critique"
        elif is_seam:
            posture = "exploration_couture"
        elif regime.regime_k == 1:
            posture = "reponse_directe_sobre"
        else:
            posture = "synthese_nuancee"

        differential_payload: Dict[str, Any] = {
            "posture": posture,
            "thinking_budget": int(regime.thinking_budget),
            "graph_hops": int(regime.graph_hops),
            "seams": seam_summaries,
            "micro_parallax": {
                "shift_magnitude": round(float(micro_parallax.shift_magnitude), 4),
                "pivot_detected": bool(micro_parallax.pivot_detected),
                "polarity_reversals": list(micro_parallax.polarity_reversals),
                "blind_spots": safe_blind_spots,
            },
            "macro_delta": macro_summary,
            "isomorphisms": safe_isomorphisms,
        }

        sig_src = f"{branch_clean}|{now_dt.isoformat()}|{regime.regime_k}|{[a.axis_id for a in filtered_axes]}"
        frame_hash = hashlib.blake2b(sig_src.encode("utf-8"), digest_size=6).hexdigest()

        return CompiledCognitiveFrame(
            schema_version="2.0.0",
            frame_id=f"frm_{frame_hash}",
            timestamp=now_dt,
            active_branch=branch_clean,
            budget_k=regime.regime_k,
            i_eff=round(float(regime.i_eff), 4),
            active_axes=filtered_axes,
            hot_dissonance=hot_dissonance,
            is_seam=is_seam,
            excluded_topics_applied=True,
            differential=differential_payload,
            evidence_belief_ids=safe_evidence,
        )

    def render_header_block(
        self,
        frame: CompiledCognitiveFrame,
        options: Optional[TransmissionRenderOptions] = None,
        axis_labels: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Projette un `CompiledCognitiveFrame` en bloc d'en-tête compact (`<= max_chars`).
        Garantit :
        - Zéro coupure en milieu de phrase (`TRUNCATED_SENTENCE = 0`) : assemblage strict par
          lignes/phrases complètes, jamais de découpage brutal par index de caractère.
        - Zéro guillemet littéral (`QUOTE_LEAK = 0`) dans tous les labels et lignes rendues.
        - Plafonnement `isomorphisms <= 3` et filtrage de défense en profondeur `exclude_topics`.
        """
        opts = options or TransmissionRenderOptions()
        strip_q = bool(opts.strip_literal_quotes)
        excluded_set: Set[str] = {t.strip() for t in opts.exclude_topics if t and t.strip()}

        branch = _clean_text(frame.active_branch, strip_literal_quotes=strip_q)
        if _is_path_excluded(branch, excluded_set):
            branch = "general"

        diff = frame.differential or {}
        posture = _clean_text(str(diff.get("posture") or "synthese_nuancee"), strip_literal_quotes=strip_q)

        # Sections construites sous forme de (header_line, [content_lines...]), toutes terminées proprement
        sections: List[tuple[str, List[str]]] = []

        # Section 1 : Cadre cognitif (toujours prioritaire)
        cadre_lines = [
            f"- Branche active : {branch} | Regime K={frame.budget_k} | I_eff={frame.i_eff:.2f} | Posture : {posture}.",
        ]
        sections.append(("[CADRE COGNITIF]", cadre_lines))

        # Section 2 : Axes actifs (K <= 3)
        axes_lines: List[str] = []
        for ax in frame.active_axes[: min(int(frame.budget_k), 3)]:
            lbl = self._label_for_axis(ax.axis_id, axis_labels, strip_q)
            axes_lines.append(
                f"- Axe {lbl} ({ax.axis_id}) : mu={ax.mu:+.2f}, var={ax.variance:.2f}, d_theta={ax.delta_theta:+.2f}."
            )
            for child in ax.children[:3]:
                clbl = self._label_for_axis(child.axis_id, axis_labels, strip_q)
                axes_lines.append(
                    f"  * Sous-axe {clbl} ({child.axis_id}) : mu={child.mu:+.2f}, var={child.variance:.2f}."
                )
        if axes_lines:
            sections.append(("[AXES ACTIFS]", axes_lines))

        # Section 3 : Tensions et coutures
        tension_lines: List[str] = []
        if frame.hot_dissonance:
            tension_lines.append("- Alerte dissonance a chaud active : confronter explicitement le conflit interne.")
        elif frame.is_seam:
            tension_lines.append("- Zone de couture active : nuancer et exposer les arbitrages ouverts.")
        for seam in list(diff.get("seams") or [])[:3]:
            s_axis = self._label_for_axis(str(seam.get("axis_id") or ""), axis_labels, strip_q)
            s_qual = _clean_text(str(seam.get("qualification") or "dialectic_tension"), strip_literal_quotes=strip_q)
            s_j = float(seam.get("j_total", 0.0))
            tension_lines.append(f"- Couture sur {s_axis} : statut={s_qual}, J_total={s_j:+.2f}.")
        if tension_lines:
            sections.append(("[TENSIONS ET COUTURES]", tension_lines))

        # Section 4 : Différentiel (micro-parallaxe, macro-delta, isomorphismes <= 3)
        diff_lines: List[str] = []
        micro = diff.get("micro_parallax") or {}
        if micro.get("pivot_detected"):
            revs = ", ".join(_clean_text(r, strip_literal_quotes=strip_q) for r in (micro.get("polarity_reversals") or []))
            rev_txt = f" | inversions={revs}" if revs else ""
            diff_lines.append(
                f"- Pivot de session detecte : amplitude={float(micro.get('shift_magnitude', 0.0)):.2f}{rev_txt}."
            )
        blinds = [
            _clean_text(b, strip_literal_quotes=strip_q)
            for b in (micro.get("blind_spots") or [])
            if b and not _is_path_excluded(str(b), excluded_set)
        ][:3]
        if blinds:
            diff_lines.append(f"- Angles morts historiques : {', '.join(blinds)}.")

        macro = diff.get("macro_delta")
        if isinstance(macro, Mapping):
            m_path = _clean_text(str(macro.get("node_path") or ""), strip_literal_quotes=strip_q)
            if m_path and not _is_path_excluded(m_path, excluded_set):
                drift = float(macro.get("branch_drift_norm", 0.0))
                stab = float(macro.get("cosine_stability", 1.0))
                diff_lines.append(
                    f"- Macro-parallaxe sur {m_path} : derive={drift:.2f}, stabilite_cos={stab:.2f}."
                )

        if opts.include_isomorphisms:
            raw_isos = list(diff.get("isomorphisms") or [])
            iso_cap = min(int(opts.max_isomorphisms), 3)
            rendered_isos = 0
            for iso in raw_isos:
                if rendered_isos >= iso_cap:
                    break
                src_b = _clean_text(str(iso.get("source_branch") or ""), strip_literal_quotes=strip_q)
                tgt_b = _clean_text(str(iso.get("target_branch") or ""), strip_literal_quotes=strip_q)
                if not tgt_b or _is_path_excluded(src_b, excluded_set) or _is_path_excluded(tgt_b, excluded_set):
                    continue
                sim = float(iso.get("cosine_similarity", 0.0))
                conf = _clean_text(str(iso.get("confidence") or "medium"), strip_literal_quotes=strip_q)
                diff_lines.append(
                    f"- Isomorphisme vers {tgt_b} : cos={sim:.2f}, confiance={conf}."
                )
                rendered_isos += 1

        if diff_lines:
            sections.append(("[DIFFERENTIEL]", diff_lines))

        # Section 5 : Preuves
        if opts.include_evidence_ids and frame.evidence_belief_ids:
            safe_ids = [
                _clean_text(e, strip_literal_quotes=strip_q)
                for e in frame.evidence_belief_ids
                if e and not _is_path_excluded(e, excluded_set)
            ][:8]
            if safe_ids:
                sections.append(("[PREUVES]", [f"- Identifiants de preuves : {', '.join(safe_ids)}."]))

        # Assemblage strictement borné par `max_chars` sur frontières de lignes/blocs complètes
        budget = int(opts.max_chars)
        emitted: List[str] = []
        current_len = 0

        for header, body_lines in sections:
            valid_lines = [_clean_text(ln, strip_literal_quotes=strip_q) for ln in body_lines if ln.strip()]
            if not valid_lines:
                continue

            # Vérifier qu'au moins le header + la première ligne complète tiennent dans le budget
            first_line = valid_lines[0]
            sep = 1 if emitted else 0
            min_block_len = sep + len(header) + 1 + len(first_line)
            if current_len + min_block_len > budget:
                continue

            emitted.append(header)
            current_len += sep + len(header)
            for line in valid_lines:
                add_len = 1 + len(line)
                if current_len + add_len > budget:
                    break
                emitted.append(line)
                current_len += add_len

        return "\n".join(emitted)
