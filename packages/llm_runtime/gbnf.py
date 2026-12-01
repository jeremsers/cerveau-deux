"""
Compilateur Pydantic v2 -> Grammaire GBNF llama.cpp anti-troncature (0 Mo VRAM, pur CPU).

Garanties :
- Zéro import GPU / Ollama / `src/` / `apps/*`.
- Fermeture syntaxique bornée : borne explicitement la longueur des chaînes (`max_string_chars`)
  et la cardinalité des tableaux (`max_array_items`) afin qu'une génération sous contrainte de
  budget tokens ferme toujours ses guillemets, crochets et accolades sans troncature JSON.
- Validateur syntaxique GBNF intégré (`validate_gbnf_syntax`).
"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, List, Set, Tuple, Type

from pydantic import BaseModel

_RULE_NAME_SAFE_RE = re.compile(r"[^a-z0-9-]")
_DEF_LINE_RE = re.compile(r"^([a-z][a-z0-9-]*)\s*::=\s*(.+)$")
_NONTERM_TOKEN_RE = re.compile(r"\b([a-z][a-z0-9-]*)\b")


def _safe_rule_name(raw: str) -> str:
    cleaned = _RULE_NAME_SAFE_RE.sub("-", raw.lower()).strip("-")
    if not cleaned or not cleaned[0].isalpha():
        cleaned = f"r-{cleaned}" if cleaned else "r-node"
    return cleaned


def _gbnf_literal(text: str) -> str:
    """Encode une chaîne littérale exacte pour GBNF (ex. clé JSON ou enum)."""
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def _gbnf_json_string_literal(value: str) -> str:
    """Encode une valeur de chaîne JSON complète (avec guillemets JSON) en littéral GBNF."""
    return _gbnf_literal(json.dumps(value, ensure_ascii=False))


class _GBNFBuilder:
    """Traducteur déterministe JSON Schema (Pydantic v2) -> règles GBNF bornées."""

    def __init__(self, max_string_chars: int = 180, max_array_items: int = 5) -> None:
        self.max_string_chars = max(8, int(max_string_chars))
        self.max_array_items = max(1, int(max_array_items))
        self.rules: Dict[str, str] = {}
        self.defs: Dict[str, Dict[str, Any]] = {}
        self._counter = 0

    def _next_rule(self, hint: str) -> str:
        self._counter += 1
        return _safe_rule_name(f"{hint}-{self._counter}")

    def _ensure_primitives(self) -> None:
        self.rules.setdefault("ws", r'[ \t\n]{0,4}')
        self.rules.setdefault("char", r'[^"\\\x7F\x00-\x1F] | "\\" (["\\/bfnrt])')
        self.rules.setdefault("string", f'"\\"" char{{0,{self.max_string_chars}}} "\\"" ws')
        self.rules.setdefault("integer", r'("-"? ([0-9] | [1-9] [0-9]{0,8})) ws')
        self.rules.setdefault("number", r'("-"? ([0-9] | [1-9] [0-9]{0,8})) ("." [0-9]{1,6})? ws')
        self.rules.setdefault("boolean", r'("true" | "false") ws')
        self.rules.setdefault("null", r'"null" ws')

    def _resolve_schema(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        if "$ref" in schema:
            ref = str(schema["$ref"])
            if ref.startswith("#/$defs/"):
                key = ref.split("#/$defs/", 1)[1]
                if key in self.defs:
                    return self.defs[key]
        return schema

    def _compile_bounded_array(self, item_rule: str, min_items: int, max_items: int, hint: str) -> str:
        """
        Génère une règle de tableau JSON strictement bornée `[item, ...]` garantissant la
        fermeture `]` sous contrainte de budget tokens (aucune récursion infinie).
        """
        rule_name = self._next_rule(f"arr-{hint}")
        cap = max(0, min(int(max_items), self.max_array_items))
        floor = max(0, min(int(min_items), cap))
        if cap == 0:
            self.rules[rule_name] = '"[" ws "]" ws'
            return rule_name

        # Ex: "[" ws ( item ("," ws item){0,cap-1} )? "]" ws
        tail_max = cap - 1
        if floor == 0:
            if tail_max == 0:
                body = f'("[" ws ({item_rule})? "]" ws)'
            else:
                body = f'("[" ws ({item_rule} ("," ws {item_rule}){{0,{tail_max}}})? "]" ws)'
        else:
            tail_min = max(0, floor - 1)
            if tail_max == 0:
                body = f'("[" ws {item_rule} "]" ws)'
            else:
                body = f'("[" ws {item_rule} ("," ws {item_rule}){{{tail_min},{tail_max}}} "]" ws)'
        self.rules[rule_name] = body
        return rule_name

    def _compile_object(self, schema: Dict[str, Any], hint: str) -> str:
        props: Dict[str, Dict[str, Any]] = schema.get("properties") or {}
        if not props:
            rule_name = self._next_rule(f"obj-{hint}")
            self.rules[rule_name] = '"{" ws "}" ws'
            return rule_name

        required = set(schema.get("required") or ())
        # Ordre déterministe : clés requises d'abord, puis optionnelles (ordre déclaré)
        ordered_keys = [k for k in props.keys() if k in required] + [k for k in props.keys() if k not in required]

        parts: List[str] = ['"{" ws']
        for idx, prop_name in enumerate(ordered_keys):
            prop_schema = props[prop_name]
            val_rule = self.compile_node(prop_schema, hint=f"{hint}-{prop_name}")
            key_lit = _gbnf_json_string_literal(prop_name)
            prefix = '"," ws ' if idx > 0 else ""
            # Pour éviter toute ambiguïté de virgule en GBNF, les champs optionnels sont rendus
            # avec leur type (souvent nullable via anyOf) dans l'ordre fixe du contrat JSON.
            parts.append(f'{prefix}{key_lit} ws ":" ws {val_rule}')
        parts.append('"}" ws')

        rule_name = self._next_rule(f"obj-{hint}")
        self.rules[rule_name] = " ".join(parts)
        return rule_name

    def compile_node(self, raw_schema: Dict[str, Any], hint: str = "node") -> str:
        schema = self._resolve_schema(raw_schema)
        self._ensure_primitives()

        if "const" in schema:
            rule_name = self._next_rule(f"const-{hint}")
            self.rules[rule_name] = f'{_gbnf_literal(json.dumps(schema["const"], ensure_ascii=False))} ws'
            return rule_name

        if "enum" in schema:
            rule_name = self._next_rule(f"enum-{hint}")
            choices = [
                _gbnf_literal(json.dumps(val, ensure_ascii=False))
                for val in schema["enum"]
            ]
            self.rules[rule_name] = f'({" | ".join(choices)}) ws'
            return rule_name

        if "anyOf" in schema:
            alts = [self.compile_node(sub, hint=f"{hint}-alt{i}") for i, sub in enumerate(schema["anyOf"])]
            rule_name = self._next_rule(f"any-{hint}")
            self.rules[rule_name] = f'({" | ".join(alts)})'
            return rule_name

        typ = schema.get("type")
        if typ == "object" or "properties" in schema:
            return self._compile_object(schema, hint=hint)

        if typ == "array":
            item_schema = schema.get("items") or {"type": "string"}
            item_rule = self.compile_node(item_schema, hint=f"{hint}-item")
            min_items = int(schema.get("minItems") or 0)
            max_items = int(schema.get("maxItems") or self.max_array_items)
            return self._compile_bounded_array(item_rule, min_items=min_items, max_items=max_items, hint=hint)

        if typ == "string":
            max_len = min(int(schema.get("maxLength") or self.max_string_chars), self.max_string_chars)
            min_len = max(0, min(int(schema.get("minLength") or 0), max_len))
            if min_len == 0 and max_len == self.max_string_chars:
                return "string"
            rule_name = self._next_rule(f"str-{hint}")
            self.rules[rule_name] = f'"\\"" char{{{min_len},{max_len}}} "\\"" ws'
            return rule_name

        if typ == "integer":
            return "integer"
        if typ == "number":
            return "number"
        if typ == "boolean":
            return "boolean"
        if typ == "null":
            return "null"
        return "string"

    def build(self, schema_model: Type[BaseModel]) -> str:
        json_schema = schema_model.model_json_schema()
        self.defs = dict(json_schema.get("$defs") or {})
        self._ensure_primitives()
        root_target = self.compile_node(json_schema, hint=schema_model.__name__)

        ordered_lines: List[str] = [f"root ::= ws {root_target}"]
        for name, expr in self.rules.items():
            ordered_lines.append(f"{name} ::= {expr}")
        return "\n".join(ordered_lines) + "\n"


def compile_pydantic_to_gbnf(
    schema_model: Type[BaseModel],
    max_string_chars: int = 180,
    max_array_items: int = 5,
) -> str:
    """
    Compile un modèle Pydantic v2 en grammaire GBNF llama.cpp bornée anti-troncature.
    Garantit une syntaxe JSON fermée (`root ::= ws ...`) sur CPU (0 Mo VRAM).
    """
    if not (isinstance(schema_model, type) and issubclass(schema_model, BaseModel)):
        raise TypeError("schema_model doit être une sous-classe de pydantic.BaseModel.")
    builder = _GBNFBuilder(max_string_chars=max_string_chars, max_array_items=max_array_items)
    return builder.build(schema_model)


def _strip_quoted_and_char_classes(expr: str) -> str:
    """Retire les littéraux entre guillemets et classes [...] pour inspecter les références de règles."""
    out: List[str] = []
    i = 0
    n = len(expr)
    in_quote = False
    in_class = False
    while i < n:
        ch = expr[i]
        if ch == "\\" and (in_quote or in_class):
            i += 2
            continue
        if not in_class and ch == '"':
            in_quote = not in_quote
            out.append(" ")
            i += 1
            continue
        if not in_quote and ch == "[":
            in_class = True
            out.append(" ")
            i += 1
            continue
        if in_class and ch == "]":
            in_class = False
            out.append(" ")
            i += 1
            continue
        if not in_quote and not in_class:
            out.append(ch)
        i += 1
    return "".join(out)


def validate_gbnf_syntax(grammar: str) -> List[str]:
    """
    Valide mécaniquement la syntaxe d'une grammaire GBNF :
    - Présence obligatoire de la règle `root ::=`.
    - Équilibre des guillemets `"..."`, parenthèses `(...)`, crochets `[...]`.
    - Toute règle non-terminale référencée doit être définie dans la grammaire.
    Retourne `[]` si la grammaire est valide, sinon la liste des erreurs détectées.
    """
    errors: List[str] = []
    if not grammar or not grammar.strip():
        return ["Grammaire GBNF vide."]

    defined: Set[str] = set()
    rhs_list: List[Tuple[int, str]] = []
    for lineno, raw_line in enumerate(grammar.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _DEF_LINE_RE.match(line)
        if not match:
            errors.append(f"Ligne {lineno} invalide (format 'rule ::= expr' attendu) : {line[:60]}")
            continue
        lhs, rhs = match.group(1), match.group(2).strip()
        if not rhs:
            errors.append(f"Ligne {lineno} : règle '{lhs}' sans partie droite.")
            continue
        defined.add(lhs)
        rhs_list.append((lineno, rhs))

    if "root" not in defined:
        errors.append("Règle d'entrée 'root ::=' manquante.")

    for lineno, rhs in rhs_list:
        in_quote = False
        in_class = False
        paren_depth = 0
        i = 0
        while i < len(rhs):
            ch = rhs[i]
            if ch == "\\" and (in_quote or in_class):
                i += 2
                continue
            if not in_class and ch == '"':
                in_quote = not in_quote
            elif not in_quote and ch == "[":
                in_class = True
            elif in_class and ch == "]":
                in_class = False
            elif not in_quote and not in_class:
                if ch == "(":
                    paren_depth += 1
                elif ch == ")":
                    paren_depth -= 1
                    if paren_depth < 0:
                        errors.append(f"Ligne {lineno} : parenthèse fermante ')' sans ouvrante.")
            i += 1
        if in_quote:
            errors.append(f"Ligne {lineno} : guillemet non refermé.")
        if in_class:
            errors.append(f"Ligne {lineno} : classe de caractères '[...]' non refermée.")
        if paren_depth != 0:
            errors.append(f"Ligne {lineno} : parenthèses déséquilibrées (profondeur={paren_depth}).")

        stripped = _strip_quoted_and_char_classes(rhs)
        for token in _NONTERM_TOKEN_RE.findall(stripped):
            if token not in defined:
                errors.append(f"Ligne {lineno} : non-terminal '{token}' non défini.")

    return errors


def estimate_gbnf_safe_reply_tokens(
    schema_model: Type[BaseModel],
    max_string_chars: int = 180,
    max_array_items: int = 5,
) -> int:
    """
    Estime un plancher sûr de `reply_max_tokens` pour garantir qu'une sortie JSON contrainte
    par la grammaire GBNF bornée puisse toujours se fermer proprement sans troncature.
    """
    json_schema = schema_model.model_json_schema()
    defs = dict(json_schema.get("$defs") or {})

    def _estimate_chars(node: Dict[str, Any], depth: int = 0) -> int:
        if depth > 6:
            return 32
        if "$ref" in node:
            key = str(node["$ref"]).split("#/$defs/", 1)[-1]
            node = defs.get(key, {})
        if "enum" in node:
            return max((len(json.dumps(v, ensure_ascii=False)) for v in node["enum"]), default=12)
        if "anyOf" in node:
            return max((_estimate_chars(sub, depth + 1) for sub in node["anyOf"]), default=16)
        typ = node.get("type")
        if typ == "object" or "properties" in node:
            props = node.get("properties") or {}
            total = 4
            for k, v in props.items():
                total += len(k) + 6 + _estimate_chars(v, depth + 1)
            return total
        if typ == "array":
            item_chars = _estimate_chars(node.get("items") or {"type": "string"}, depth + 1)
            cap = min(int(node.get("maxItems") or max_array_items), max_array_items)
            return 4 + cap * (item_chars + 2)
        if typ == "string":
            return min(int(node.get("maxLength") or max_string_chars), max_string_chars) + 2
        if typ in ("integer", "number", "boolean", "null"):
            return 12
        return 32

    worst_chars = _estimate_chars(json_schema)
    # ~3.2 chars/token + marge de sécurité 15 % pour la ponctuation et fermeture JSON
    return max(32, int(math.ceil((worst_chars / 3.2) * 1.15)))
