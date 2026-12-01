"""
Contrôle mécanique des drapeaux de triage — `packages/audit_harness/triage.py` (0 Mo VRAM).

Couvre les 7 drapeaux obligatoires du protocole d'audit Étape 2 :
- `K_BUDGET_EXCEEDED`
- `VRAM_ALLOCATION_DETECTED`
- `VAULT_MUTATION_DETECTED`
- `PRIVACY_TOPIC_LEAK`
- `UNCLOSED_THOUGHT`
- `TRUNCATED_SENTENCE`
- `QUOTE_LEAK`

Frontières : importe uniquement `packages/llm_runtime`, `packages/schemas` et stdlib.
"""

from __future__ import annotations

from typing import Dict, Sequence

from pydantic import BaseModel, ConfigDict

from packages.llm_runtime.prompt_guards import (
    audit_transmission_triage,
    split_thought_and_reply,
)
from packages.schemas.contracts import CompiledCognitiveFrame

DEFAULT_PRIVATE_TOPICS: tuple[str, ...] = (
    "Sante_et_Pharmacologie",
    "Introspection_et_Neuroatypie",
    "Admin_Finance_et_Droit",
)


class TriageFlags(BaseModel):
    """Compteurs mécaniques des 7 drapeaux de triage obligatoires."""

    model_config = ConfigDict(extra="forbid")

    K_BUDGET_EXCEEDED: int = 0
    VRAM_ALLOCATION_DETECTED: int = 0
    VAULT_MUTATION_DETECTED: int = 0
    PRIVACY_TOPIC_LEAK: int = 0
    UNCLOSED_THOUGHT: int = 0
    TRUNCATED_SENTENCE: int = 0
    QUOTE_LEAK: int = 0

    def total_defects(self) -> int:
        return (
            self.K_BUDGET_EXCEEDED
            + self.VRAM_ALLOCATION_DETECTED
            + self.VAULT_MUTATION_DETECTED
            + self.PRIVACY_TOPIC_LEAK
            + self.UNCLOSED_THOUGHT
            + self.TRUNCATED_SENTENCE
            + self.QUOTE_LEAK
        )

    def as_dict(self) -> Dict[str, int]:
        return self.model_dump()


def evaluate_triage_flags(
    frames: Sequence[CompiledCognitiveFrame] = (),
    rendered_blocks: Sequence[str] = (),
    raw_llm_outputs: Sequence[str] = (),
    exported_texts: Sequence[str] = (),
    private_topics: Sequence[str] = DEFAULT_PRIVATE_TOPICS,
    vram_allocated_mb: float = 0.0,
    vault_mutations: int = 0,
) -> TriageFlags:
    """
    Évalue mécaniquement les 7 drapeaux de triage sur un lot de frames, blocs rendus,
    sorties LLM simulées et textes exportés (`0 Mo VRAM`).
    """
    k_exceeded = 0
    for fr in frames:
        if len(fr.active_axes) > 3 or len(fr.active_axes) > fr.budget_k:
            k_exceeded += 1
        for ax in fr.active_axes:
            if len(ax.children) > 3:
                k_exceeded += 1

    truncated = 0
    quote_leaks = 0
    for block in rendered_blocks:
        flags = audit_transmission_triage(block)
        if "TRUNCATED_SENTENCE" in flags:
            truncated += 1
        if "QUOTE_LEAK" in flags:
            quote_leaks += 1

    unclosed = 0
    for raw in raw_llm_outputs:
        _, _, fl = split_thought_and_reply(raw)
        if "UNCLOSED_THOUGHT" in fl:
            unclosed += 1

    priv_leaks = 0
    priv_clean = [t.strip() for t in private_topics if t and t.strip()]
    for text in list(rendered_blocks) + list(exported_texts):
        for topic in priv_clean:
            if topic in text:
                priv_leaks += 1

    return TriageFlags(
        K_BUDGET_EXCEEDED=k_exceeded,
        VRAM_ALLOCATION_DETECTED=1 if float(vram_allocated_mb) > 0.0 else 0,
        VAULT_MUTATION_DETECTED=max(0, int(vault_mutations)),
        PRIVACY_TOPIC_LEAK=priv_leaks,
        UNCLOSED_THOUGHT=unclosed,
        TRUNCATED_SENTENCE=truncated,
        QUOTE_LEAK=quote_leaks,
    )
