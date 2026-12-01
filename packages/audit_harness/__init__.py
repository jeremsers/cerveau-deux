"""Harnais générique d'audit, calibration CRN/OFAT/2D et compilation LATEST_HANDOFF.md (0 Mo VRAM)."""

from packages.audit_harness.aggregator import (
    check_crn_reproducibility,
    detect_stability_plateau,
)
from packages.audit_harness.handoff import (
    MAX_HANDOFF_BYTES_DEFAULT,
    compile_latest_handoff,
)
from packages.audit_harness.runner import (
    AuditProbe,
    CampaignReport,
    CRNAuditRunner,
    FrozenAuditDataset,
    PairedDuelCase,
    ProbeResult,
    ProbeSummary,
)
from packages.audit_harness.sweeps import (
    DEFAULT_OFAT_GRID,
    Grid2DCell,
    Grid2DReport,
    OFATCurve,
    OFATPoint,
    OFATReport,
    run_2d_grid_sweep,
    run_ofat_sweep,
)
from packages.audit_harness.triage import (
    DEFAULT_PRIVATE_TOPICS,
    TriageFlags,
    evaluate_triage_flags,
)

__all__ = [
    "AuditProbe",
    "CRNAuditRunner",
    "CampaignReport",
    "DEFAULT_OFAT_GRID",
    "DEFAULT_PRIVATE_TOPICS",
    "FrozenAuditDataset",
    "Grid2DCell",
    "Grid2DReport",
    "MAX_HANDOFF_BYTES_DEFAULT",
    "OFATCurve",
    "OFATPoint",
    "OFATReport",
    "PairedDuelCase",
    "ProbeResult",
    "ProbeSummary",
    "TriageFlags",
    "check_crn_reproducibility",
    "compile_latest_handoff",
    "detect_stability_plateau",
    "evaluate_triage_flags",
    "run_2d_grid_sweep",
    "run_ofat_sweep",
]
