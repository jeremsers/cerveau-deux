"""Couche runtime LLM pure CPU (grammaires GBNF bornées et garde-fous de budget/triage, 0 Mo VRAM)."""

from packages.llm_runtime.gbnf import (
    compile_pydantic_to_gbnf,
    estimate_gbnf_safe_reply_tokens,
    validate_gbnf_syntax,
)
from packages.llm_runtime.prompt_guards import (
    audit_transmission_triage,
    compute_additive_token_budget,
    split_thought_and_reply,
)

__all__ = [
    "audit_transmission_triage",
    "compile_pydantic_to_gbnf",
    "compute_additive_token_budget",
    "estimate_gbnf_safe_reply_tokens",
    "split_thought_and_reply",
    "validate_gbnf_syntax",
]
