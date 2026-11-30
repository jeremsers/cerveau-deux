---
ticket_id: "S3_T04"
sprint: "sprint_03_moteur_differentiel_isomorphisme"
epic: "Projecteur de Transmission & Grammaires GBNF"
title: "Projecteur de transmission (CompiledCognitiveFrame -> contexte compact) et grammaires GBNF anti-troncature"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T04"
  - "S3_T01"
  - "S3_T02"
  - "S3_T03"
target_modules:
  - "packages/cognitive_core/transmission.py"
  - "apps/exocortex/compiler/stage5_payload.py"
  - "packages/llm_runtime/gbnf.py"
  - "packages/llm_runtime/prompt_guards.py"
vram_budget: "0 Mo VRAM"
---

# S3_T04 — Projecteur de transmission & grammaires GBNF anti-troncature

## 1. Objectif
Finaliser le pipeline du compilateur en traduisant le `CompiledCognitiveFrame` (Étages 1–6) en un **paquet de contexte compilé** court, structuré et sans ambiguïté, tout en fournissant la couche de verrouillage GBNF + garde-fous de budget additif pour les appels LLM en aval (`gemma-4` via `llama-server` ou `ollama_client`).

## 2. Contrats & Signatures

```python
class TransmissionRenderOptions(BaseModel):
    max_chars: int = 2400
    include_evidence_ids: bool = True
    include_isomorphisms: bool = True
    strip_literal_quotes: bool = True

class ContextTransmissionProjector:
    def build_frame(
        self,
        active_branch: str,
        regime: RegimeAllocation,
        active_axes: Sequence[AxisProjectionState],
        dual_results: Sequence[DualIntegralResult],
        micro_parallax: MicroParallaxResult,
        macro_delta: Optional[BranchMacroDelta] = None,
        isomorphisms: Sequence[IsomorphismAlert] = (),
        evidence_belief_ids: Sequence[str] = (),
        now: Optional[datetime] = None,
    ) -> CompiledCognitiveFrame: ...

    def render_header_block(
        self,
        frame: CompiledCognitiveFrame,
        options: Optional[TransmissionRenderOptions] = None,
    ) -> str: ...

def compile_pydantic_to_gbnf(schema_model: Type[BaseModel]) -> str: ...
def compute_additive_token_budget(reply_max_tokens: int, thinking_budget: int) -> int: ...
def split_thought_and_reply(raw_output: str) -> Tuple[str, str, List[str]]: ...  # (thinking, reply, triage_flags)
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** toute la projection, la génération GBNF et le parsing `<|channel>thought` tournent sur CPU sans charger aucun modèle ; aucun ordre de déchargement envoyé à un `llama-server` actif.
- **Zéro troncature en milieu de phrase :** si `max_chars` est atteint, la coupure s'effectue strictement sur une frontière de bloc/phrase complète (drapeau `TRUNCATED_SENTENCE = 0`).
- **Labels propres :** `short_label` sans guillemets littéraux (`QUOTE_LEAK = 0`) ; séparation nette entre posture analytique, axes actifs ($K \le 3$), tensions/coutures, deltas différentiels et preuves.
- **Confidentialité :** aucun contenu ni ID issu de `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` ne peut être rendu quand l'option de filtrage externe est active.
- **Herméticité tests :** zéro mutation de `Vault_Data/`.

## 4. Critères d'Acceptation
- [ ] `CompiledCognitiveFrame` généré valide intégralement le contrat JSON §5.1 de la Bible.
- [ ] `render_header_block` produit un en-tête compact (`<= max_chars`), déterministe, sans guillemets littéraux dans les labels et sans phrase coupée.
- [ ] `compute_additive_token_budget` garantit `max_tokens_total = reply_max_tokens + thinking_budget` (et `reply_max_tokens` exact quand `thinking_budget == 0` en régime $K=1$).
- [ ] `split_thought_and_reply` sépare proprement `thinking_text` et `reply_text` sur `<|channel>thought...<channel|>` et `<think>...</think>`, et lève le drapeau `UNCLOSED_THOUGHT` si la balise n'est pas refermée.
- [ ] `compile_pydantic_to_gbnf` génère une grammaire GBNF syntaxiquement valide pour les schémas critiques (Kanban, classification, audit de cohérence).
- [ ] Latence bout-en-bout des 7 étages CPU (`S2_T01` → `S3_T04`) **`< 50 ms`** (p95).

## 5. Critères de Sortie pour l'Audit
- `0` drapeau `TRUNCATED_SENTENCE`, `0` drapeau `QUOTE_LEAK`, `0` drapeau `UNCLOSED_THOUGHT` sur les cas nominaux.
- Latence bout-en-bout `< 50 ms` CPU prouvée dans `sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`.
