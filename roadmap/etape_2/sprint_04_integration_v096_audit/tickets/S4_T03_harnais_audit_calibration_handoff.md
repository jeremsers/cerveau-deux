---
ticket_id: "S4_T03"
sprint: "sprint_04_integration_v096_audit"
epic: "Harnais d'Audit, Calibration & Handoff"
title: "Harnais d'audit et calibration (CRN, OFAT, grille 2D, 5 sondes, LATEST_HANDOFF.md <= 150 Ko)"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S4_T01"
  - "S4_T02"
target_modules:
  - "packages/audit_harness/runner.py"
  - "packages/audit_harness/sweeps.py"
  - "packages/audit_harness/triage.py"
  - "packages/audit_harness/aggregator.py"
  - "packages/audit_harness/handoff.py"
  - "apps/exocortex/probes/"
vram_budget: "0 Mo VRAM"
---

# S4_T03 — Harnais d'audit, calibration & compilateur `LATEST_HANDOFF.md` (`<= 150 Ko`)

## 1. Objectif
Industrialiser la boucle d'évaluation et de calibration de l'Étape 2 conformément à [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md) :
1. Exécuter de façon déterministe (graines fixes **CRN**) les **5 sondes obligatoires** sur le dataset figé CPU (`polarity_pairs.jsonl`, `temporal_pivots.jsonl`, `vault_sample_anon.jsonl`).
2. Automatiser le **balayage OFAT** sur les 7 hyperparamètres (`kappa`, `unfold_variance_threshold`, `seam_margin_threshold`, `satiety_impulse`, `satiety_decay`, `isomorphism_min_sim`, `hot_dissonance_delta`) et la **grille 2D** sur les couples critiques (`kappa × seam_margin_threshold`, `unfold_variance_threshold × satiety_impulse`, `isomorphism_min_sim × hot_dissonance_delta`).
3. Compiler un artefact unique **`LATEST_HANDOFF.md`** strictement plafonné à **`<= 150 Ko`** (`<= 153 600` octets) incluant métriques agrégées, plateaux de calibration, drapeaux de triage mécanique et duels qualitatifs appariés (RAG plat vs Compilateur Topologique).

## 2. Contrats & Signatures

```python
class AuditProbe(Protocol):
    probe_id: str  # "S1_polarity" | "S2_budget_k3" | "S3_macro_delta" | "S4_isomorphism_fpr" | "S5_anti_hysteresis"
    def run(self, params: CompilerHyperparams, seed: int, dataset: FrozenAuditDataset) -> ProbeResult: ...

class CRNAuditRunner:
    def run_campaign(
        self,
        probes: Sequence[AuditProbe],
        params: CompilerHyperparams,
        seeds: Sequence[int] = (101, 202, 303, 404, 505),
    ) -> CampaignReport: ...

def run_ofat_sweep(
    runner: CRNAuditRunner,
    base_params: CompilerHyperparams,
    sweep_grid: Dict[str, Sequence[float]],
) -> OFATReport: ...

def run_2d_grid_sweep(
    runner: CRNAuditRunner,
    base_params: CompilerHyperparams,
    param_x: str, values_x: Sequence[float],
    param_y: str, values_y: Sequence[float],
) -> Grid2DReport: ...

def compile_latest_handoff(
    campaign: CampaignReport,
    ofat: Optional[OFATReport],
    grid_2d: Optional[Grid2DReport],
    paired_duels: Sequence[PairedDuelCase],
    output_path: Path,
    max_bytes: int = 153_600,  # 150 Ko strict
) -> Path: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** 100 % des 5 sondes, des sweeps OFAT et des grilles 2D s'exécutent sur CPU sans aucun appel LLM/GPU.
- **Plafond dur `<= 150 Ko` :** `compile_latest_handoff` garantit `output_path.stat().st_size <= 153_600` octets par compression structurée (jamais de troncature au milieu d'une phrase ou d'un tableau Markdown).
- **Confidentialité :** vérification mécanique (`PRIVACY_TOPIC_LEAK = 0`) garantissant qu'aucun topic de `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` n'apparaît dans le dataset figé ni dans `LATEST_HANDOFF.md`.
- **Herméticité tests :** aucune lecture/écriture sur `Vault_Data/` réel ; exécution de bout en bout reproductible à $10^{-6}$ près sur graines CRN identiques.

## 4. Critères d'Acceptation
- [ ] Les 5 sondes obligatoires (`S1` à `S5`) sont implémentées et exécutables par une commande unique CPU.
- [ ] Deux exécutions identiques avec les mêmes graines CRN produisent des scores strictement égaux (`delta <= 1e-6`).
- [ ] Le balayage OFAT couvre les 7 hyperparamètres et la grille 2D couvre `kappa × seam_margin_threshold` (plus les couples secondaires).
- [ ] Le triage mécanique vérifie tous les drapeaux (`K_BUDGET_EXCEEDED`, `VRAM_ALLOCATION_DETECTED`, `VAULT_MUTATION_DETECTED`, `PRIVACY_TOPIC_LEAK`, `UNCLOSED_THOUGHT`, `TRUNCATED_SENTENCE`, `QUOTE_LEAK`).
- [ ] Test dédié prouvant que même avec 500 traces synthétiques en entrée, `LATEST_HANDOFF.md` reste `<= 153 600` octets et syntaxiquement intègre.

## 5. Critères de Sortie pour l'Audit
- Exécution complète de la campagne finale dans `sprint_04_integration_v096_audit/audit/` produisant :
  - `RESULTS_TEMPLATE.md` complété (5/5 sondes PASS),
  - `LATEST_HANDOFF.md` (`<= 150 Ko`) validant le passage en production de l'Étape 2.
