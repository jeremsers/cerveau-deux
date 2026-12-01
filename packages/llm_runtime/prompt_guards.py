"""
Garde-fous prompt/réponse pur CPU (0 Mo VRAM) pour l'exécution LLM aval :
- Budget additif strict `compute_additive_token_budget(reply_max_tokens, thinking_budget)`.
- Séparation déterministe pensée / réponse `split_thought_and_reply` sur balises Gemma-4
  (`<|channel>thought...<channel|>`) et Qwen/DeepSeek (`<think>...</think>`) avec levée
  systématique du drapeau `UNCLOSED_THOUGHT` si la balise n'est pas refermée.
- Contrôle mécanique de triage `audit_transmission_triage` (`TRUNCATED_SENTENCE`, `QUOTE_LEAK`).
"""

from __future__ import annotations

import re
from typing import List, Sequence, Tuple

from packages.schemas.contracts import _FORBIDDEN_QUOTE_CHARS

_GEMMA_OPEN = "<|channel>thought"
_GEMMA_CLOSE = "<channel|>"
_THINK_OPEN = "<think>"
_THINK_CLOSE = "</think>"

_GEMMA_BLOCK_RE = re.compile(r"<\|channel>thought(.*?)<channel\|>", re.DOTALL)
_THINK_BLOCK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL)
_TERMINAL_PUNCT = frozenset({".", "!", "?", "]", ")", ":"})


def compute_additive_token_budget(reply_max_tokens: int, thinking_budget: int) -> int:
    """
    Calcule le budget total de tokens générés en mode additif strict :
        max_tokens_total = reply_max_tokens + thinking_budget

    Empêche la pensée interne (`thinking_budget`) de cannibaliser le budget de réponse utile,
    et retourne exactement `reply_max_tokens` en régime K=1 (`thinking_budget == 0`).
    """
    reply_tok = int(reply_max_tokens)
    think_tok = int(thinking_budget)
    if reply_tok <= 0:
        raise ValueError(f"reply_max_tokens doit être strictement positif (reçu : {reply_tok}).")
    if think_tok < 0:
        raise ValueError(f"thinking_budget doit être >= 0 (reçu : {think_tok}).")
    return reply_tok + think_tok


def split_thought_and_reply(raw_output: str) -> Tuple[str, str, List[str]]:
    """
    Sépare `thinking_text` et `reply_text` sur les formats `<|channel>thought...<channel|>`
    et `<think>...</think>`, et retourne `(thinking, reply, triage_flags)`.

    Si une balise de pensée est ouverte mais jamais refermée (ex. saturation du budget tokens),
    lève systématiquement `UNCLOSED_THOUGHT` dans `triage_flags` et laisse `reply == ""`.
    """
    text = raw_output or ""
    flags: List[str] = []
    thoughts: List[str] = []
    remaining = text

    # 1. Extraire les blocs Gemma-4 fermés
    for match in _GEMMA_BLOCK_RE.finditer(remaining):
        thoughts.append(match.group(1).strip())
    remaining = _GEMMA_BLOCK_RE.sub("", remaining)

    # 2. Extraire les blocs <think>...</think> fermés
    for match in _THINK_BLOCK_RE.finditer(remaining):
        thoughts.append(match.group(1).strip())
    remaining = _THINK_BLOCK_RE.sub("", remaining)

    # 3. Détecter une balise de pensée ouverte et non refermée
    unclosed_idx = -1
    unclosed_len = 0
    for marker in (_GEMMA_OPEN, _THINK_OPEN):
        idx = remaining.find(marker)
        if idx != -1 and (unclosed_idx == -1 or idx < unclosed_idx):
            unclosed_idx = idx
            unclosed_len = len(marker)

    if unclosed_idx != -1:
        flags.append("UNCLOSED_THOUGHT")
        dangling_thought = remaining[unclosed_idx + unclosed_len :].strip()
        if dangling_thought:
            thoughts.append(dangling_thought)
        # Toute réponse avant une balise non refermée est considérée incomplète
        reply = ""
    else:
        # Nettoyer d'éventuelles balises fermantes orphelines
        reply = remaining.replace(_GEMMA_CLOSE, "").replace(_THINK_CLOSE, "").strip()

    thinking = "\n".join(t for t in thoughts if t).strip()
    return thinking, reply, flags


def audit_transmission_triage(
    rendered_text: str,
    label_texts: Sequence[str] = (),
) -> List[str]:
    """
    Audite mécaniquement un bloc rendu par le Projecteur de Transmission :
    - `QUOTE_LEAK` : présence d'un guillemet littéral dans le bloc ou dans un label fourni.
    - `TRUNCATED_SENTENCE` : phrase ou bloc coupé en milieu de phrase (ellipse `...`,
      parenthèse/crochet non refermé, ou ligne de contenu sans ponctuation terminale propre).
    """
    flags: List[str] = []

    if any(ch in _FORBIDDEN_QUOTE_CHARS for ch in rendered_text) or any(
        any(ch in _FORBIDDEN_QUOTE_CHARS for ch in lbl) for lbl in label_texts
    ):
        flags.append("QUOTE_LEAK")

    lines = [ln.strip() for ln in rendered_text.splitlines() if ln.strip()]
    truncated = False
    for line in lines:
        if line.endswith("...") or line.endswith("…"):
            truncated = True
            break
        if line.count("(") != line.count(")") or line.count("[") != line.count("]"):
            truncated = True
            break
        if line[-1] not in _TERMINAL_PUNCT:
            truncated = True
            break

    if truncated:
        flags.append("TRUNCATED_SENTENCE")

    return sorted(set(flags))
