"""
Runner déterministe CRN (Common Random Numbers) — `packages/audit_harness/runner.py` (0 Mo VRAM).

Définit les contrats canoniques (`FrozenAuditDataset`, `ProbeResult`, `PairedDuelCase`,
`CampaignReport`, `AuditProbe`, `CRNAuditRunner`) sans aucune dépendance vers `src/` ou `apps/*`.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Sequence, runtime_checkable

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from packages.audit_harness.triage import DEFAULT_PRIVATE_TOPICS, TriageFlags
from packages.schemas.contracts import CompilerHyperparams


class FrozenAuditDataset(BaseModel):
    """Jeu d'évaluation figé CPU identifié par empreinte SHA-256 et vérifié sans fuite privée."""

    model_config = ConfigDict(extra="forbid")

    dataset_id: str = "exocortex_etape2_frozen"
    sha256: str
    polarity_pairs: List[Dict[str, Any]] = Field(default_factory=list)
    temporal_pivots: List[Dict[str, Any]] = Field(default_factory=list)
    vault_sample: List[Dict[str, Any]] = Field(default_factory=list)
    privacy_leaks: int = 0

    @classmethod
    def from_jsonl_files(
        cls,
        polarity_path: Optional[Path | str] = None,
        temporal_path: Optional[Path | str] = None,
        vault_sample_path: Optional[Path | str] = None,
        private_topics: Sequence[str] = DEFAULT_PRIVATE_TOPICS,
    ) -> "FrozenAuditDataset":
        hasher = hashlib.sha256()

        def _load(p: Optional[Path | str]) -> List[Dict[str, Any]]:
            if p is None:
                return []
            path = Path(p)
            if not path.exists():
                return []
            raw = path.read_bytes()
            hasher.update(path.name.encode("utf-8"))
            hasher.update(raw)
            rows: List[Dict[str, Any]] = []
            for line in raw.decode("utf-8").splitlines():
                s = line.strip()
                if s:
                    rows.append(json.loads(s))
            return rows

        pol = _load(polarity_path)
        tmp = _load(temporal_path)
        vs = _load(vault_sample_path)

        priv = [t.strip() for t in private_topics if t and t.strip()]
        blob = json.dumps({"pol": pol, "tmp": tmp, "vs": vs}, ensure_ascii=False)
        leaks = sum(1 for t in priv if t in blob)

        return cls(
            sha256=hasher.hexdigest(),
            polarity_pairs=pol,
            temporal_pivots=tmp,
            vault_sample=vs,
            privacy_leaks=leaks,
        )


class ProbeResult(BaseModel):
    """Résultat d'une exécution de sonde pour une graine CRN donnée."""

    model_config = ConfigDict(extra="forbid")

    probe_id: str
    seed: int
    passed: bool
    primary_score: float = Field(..., ge=0.0, le=1.0)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = Field(default=0.0, ge=0.0)
    privacy_leaks: int = Field(default=0, ge=0)
    triage_flags: List[str] = Field(default_factory=list)


class PairedDuelCase(BaseModel):
    """Duel qualitatif apparié : RAG plat v0.9.6 vs Compilateur Topologique Étape 2."""

    model_config = ConfigDict(extra="forbid")

    duel_id: str
    title: str
    scenario: str
    baseline_rag_summary: str
    compiler_v2_summary: str
    compiler_metrics: Dict[str, Any] = Field(default_factory=dict)
    winner: str = "compiler_etape_2"


class ProbeSummary(BaseModel):
    """Synthèse agrégée d'une sonde sur l'ensemble des graines CRN."""

    model_config = ConfigDict(extra="forbid")

    probe_id: str
    passed: bool
    mean_score: float
    min_score: float
    std_score: float
    mean_latency_ms: float
    p95_latency_ms: float
    privacy_leaks: int
    metrics_summary: Dict[str, Any] = Field(default_factory=dict)
    per_seed: List[ProbeResult] = Field(default_factory=list)


class CampaignReport(BaseModel):
    """Rapport consolidé d'une campagne CRN multi-sondes (0 Mo VRAM)."""

    model_config = ConfigDict(extra="forbid")

    executed_at_utc: str
    dataset_sha256: str
    seeds: List[int]
    params: CompilerHyperparams
    probe_summaries: Dict[str, ProbeSummary] = Field(default_factory=dict)
    all_passed: bool
    overall_score: float
    triage: TriageFlags = Field(default_factory=TriageFlags)


@runtime_checkable
class AuditProbe(Protocol):
    """Interface standard d'une sonde d'audit exécutée par `CRNAuditRunner`."""

    probe_id: str

    def run(
        self,
        params: CompilerHyperparams,
        seed: int,
        dataset: FrozenAuditDataset,
    ) -> ProbeResult: ...


class CRNAuditRunner:
    """Orchestrateur CRN déterministe (`0 Mo VRAM`) pour les 5 sondes obligatoires."""

    def __init__(self, dataset: FrozenAuditDataset) -> None:
        self.dataset = dataset

    def run_campaign(
        self,
        probes: Sequence[AuditProbe],
        params: Optional[CompilerHyperparams] = None,
        seeds: Sequence[int] = (101, 202, 303, 404, 505),
    ) -> CampaignReport:
        hp = params or CompilerHyperparams()
        seed_list = [int(s) for s in seeds]
        summaries: Dict[str, ProbeSummary] = {}
        total_priv_leaks = int(self.dataset.privacy_leaks)
        k_exceeded = 0
        trunc_cnt = 0
        quote_cnt = 0
        unclosed_cnt = 0

        for probe in probes:
            per_seed: List[ProbeResult] = []
            for seed in seed_list:
                t0 = time.perf_counter()
                res = probe.run(hp, seed, self.dataset)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if res.latency_ms <= 0.0:
                    res = res.model_copy(update={"latency_ms": round(elapsed_ms, 3)})
                per_seed.append(res)
                total_priv_leaks += int(res.privacy_leaks)
                for flag in res.triage_flags:
                    if flag == "K_BUDGET_EXCEEDED":
                        k_exceeded += 1
                    elif flag == "TRUNCATED_SENTENCE":
                        trunc_cnt += 1
                    elif flag == "QUOTE_LEAK":
                        quote_cnt += 1
                    elif flag == "UNCLOSED_THOUGHT":
                        unclosed_cnt += 1

            scores = [float(r.primary_score) for r in per_seed]
            lats = [float(r.latency_ms) for r in per_seed]
            all_ok = all(r.passed for r in per_seed) and (sum(r.privacy_leaks for r in per_seed) == 0)

            # Agréger les métriques numériques communes sur les graines CRN
            numeric_keys: Dict[str, List[float]] = {}
            for r in per_seed:
                for k, v in r.metrics.items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        numeric_keys.setdefault(k, []).append(float(v))
            metrics_summary: Dict[str, Any] = {
                k: round(float(np.mean(vals)), 4) for k, vals in sorted(numeric_keys.items())
            }
            if per_seed:
                for k, v in per_seed[0].metrics.items():
                    if isinstance(v, (bool, str)):
                        metrics_summary[k] = v

            summaries[probe.probe_id] = ProbeSummary(
                probe_id=probe.probe_id,
                passed=all_ok,
                mean_score=round(float(np.mean(scores)), 6) if scores else 0.0,
                min_score=round(float(np.min(scores)), 6) if scores else 0.0,
                std_score=round(float(np.std(scores)), 6) if scores else 0.0,
                mean_latency_ms=round(float(np.mean(lats)), 3) if lats else 0.0,
                p95_latency_ms=round(float(np.percentile(lats, 95)), 3) if lats else 0.0,
                privacy_leaks=sum(int(r.privacy_leaks) for r in per_seed),
                metrics_summary=metrics_summary,
                per_seed=per_seed,
            )

        all_passed = bool(summaries) and all(s.passed for s in summaries.values()) and total_priv_leaks == 0
        overall = (
            round(float(np.mean([s.mean_score for s in summaries.values()])), 6)
            if summaries
            else 0.0
        )

        return CampaignReport(
            executed_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            dataset_sha256=self.dataset.sha256,
            seeds=seed_list,
            params=hp,
            probe_summaries=summaries,
            all_passed=all_passed,
            overall_score=overall,
            triage=TriageFlags(
                K_BUDGET_EXCEEDED=k_exceeded,
                VRAM_ALLOCATION_DETECTED=0,
                VAULT_MUTATION_DETECTED=0,
                PRIVACY_TOPIC_LEAK=total_priv_leaks,
                UNCLOSED_THOUGHT=unclosed_cnt,
                TRUNCATED_SENTENCE=trunc_cnt,
                QUOTE_LEAK=quote_cnt,
            ),
        )
