"""
Vérificateur automatique des frontières d'imports du Monorepo Exocortex.

Règles d'or vérifiées par analyse AST :
1. Transition `src/` autorisée :
   - `src/` -> `packages/*` et `src/` -> `apps/exocortex/*` AUTORISÉS.
   - `src/` -> `apps/rpg_engine/*` INTERDIT.
2. Isolation stricte de `packages/` :
   - `packages/*` -> `src/*` INTERDIT.
   - `packages/*` -> `apps/*` INTERDIT.
3. Graphe unidirectionnel interne à `packages/` :
   - `packages/schemas` -> zéro dépendance vers tout autre `packages/*`.
   - `packages/memory_topology` -> `packages/schemas` uniquement.
   - `packages/llm_runtime` -> `packages/schemas` uniquement.
   - `packages/cognitive_core` -> `packages/schemas`, `packages/memory_topology`.
   - `packages/audit_harness` -> `packages/schemas`, `packages/cognitive_core`,
     `packages/memory_topology`, `packages/llm_runtime`.
4. Isolation des verticales dans `apps/` :
   - `apps/exocortex/*` -> `apps/rpg_engine/*` INTERDIT.
   - `apps/rpg_engine/*` -> `apps/exocortex/*` et `src/*` INTERDITS.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

_SKIP_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    "node_modules",
    "Vault_Data",
    "models",
    "data",
    "audits",
}

# Dépendances internes autorisées entre sous-packages de `packages/`
_ALLOWED_PACKAGE_DEPS: Dict[str, Set[str]] = {
    "schemas": set(),
    "memory_topology": {"schemas"},
    "llm_runtime": {"schemas"},
    "cognitive_core": {"schemas", "memory_topology"},
    "audit_harness": {"schemas", "cognitive_core", "memory_topology", "llm_runtime"},
}


def _iter_python_files(root: Path, base_dirs: Iterable[str]) -> Iterable[Path]:
    for name in base_dirs:
        target = root / name
        if not target.exists():
            continue
        for path in sorted(target.rglob("*.py")):
            if any(part in _SKIP_DIRS for part in path.parts):
                continue
            yield path


def _module_parts_for_file(file_path: Path, repo_root: Path) -> Tuple[str, ...]:
    rel = file_path.relative_to(repo_root)
    parts = list(rel.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return tuple(parts)


def _resolve_imported_modules(
    tree: ast.AST,
    file_parts: Tuple[str, ...],
    is_package_init: bool,
) -> List[Tuple[int, str]]:
    """Extrait tous les modules importés (absolus et relatifs résolus) avec numéro de ligne."""
    results: List[Tuple[int, str]] = []
    current_pkg = file_parts if is_package_init else file_parts[:-1]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                results.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            level = node.level or 0
            if level > 0:
                trim = level - 1
                if trim > len(current_pkg):
                    base: Tuple[str, ...] = ()
                elif trim == 0:
                    base = current_pkg
                else:
                    base = current_pkg[:-trim]
                if node.module:
                    target = ".".join((*base, node.module))
                    results.append((node.lineno, target))
                else:
                    for alias in node.names:
                        if alias.name == "*":
                            target = ".".join(base)
                        else:
                            target = ".".join((*base, alias.name))
                        if target:
                            results.append((node.lineno, target))
            elif node.module:
                results.append((node.lineno, node.module))
                # Cas `from packages import schemas` ou `from apps import rpg_engine`
                if node.module in {"packages", "apps"}:
                    for alias in node.names:
                        if alias.name != "*":
                            results.append((node.lineno, f"{node.module}.{alias.name}"))

    return results


def _classify_zone(parts: Tuple[str, ...]) -> Optional[Tuple[str, Optional[str]]]:
    """Retourne (root_zone, sub_zone) pour un fichier ou module cible."""
    if not parts:
        return None
    top = parts[0]
    if top == "src":
        return ("src", parts[1] if len(parts) > 1 else None)
    if top == "packages":
        return ("packages", parts[1] if len(parts) > 1 else None)
    if top == "apps":
        return ("apps", parts[1] if len(parts) > 1 else None)
    return None


def _check_single_import(
    src_zone: Tuple[str, Optional[str]],
    dst_zone: Tuple[str, Optional[str]],
) -> Optional[str]:
    src_root, src_sub = src_zone
    dst_root, dst_sub = dst_zone

    # 1. Règles strictes pour packages/*
    if src_root == "packages":
        if dst_root == "src":
            return "packages/* ne peut jamais importer depuis src/"
        if dst_root == "apps":
            return "packages/* ne peut jamais importer depuis apps/*"
        if dst_root == "packages" and src_sub and dst_sub and src_sub != dst_sub:
            allowed = _ALLOWED_PACKAGE_DEPS.get(src_sub)
            if allowed is not None and dst_sub not in allowed:
                return (
                    f"Dépendance interne interdite : packages/{src_sub} -> packages/{dst_sub} "
                    f"(autorisées : {sorted(allowed) if allowed else 'aucune'})"
                )
        return None

    # 2. Règles de transition pour src/
    if src_root == "src":
        if dst_root == "apps" and dst_sub == "rpg_engine":
            return "src/ ne peut pas importer depuis apps/rpg_engine"
        # src/ -> packages/* et src/ -> apps/exocortex/* sont explicitement autorisés en transition
        return None

    # 3. Isolation verticale dans apps/*
    if src_root == "apps":
        if src_sub == "exocortex" and dst_root == "apps" and dst_sub == "rpg_engine":
            return "Import croisé interdit entre verticales : apps/exocortex -> apps/rpg_engine"
        if src_sub == "rpg_engine":
            if dst_root == "apps" and dst_sub == "exocortex":
                return "Import croisé interdit entre verticales : apps/rpg_engine -> apps/exocortex"
            if dst_root == "src":
                return "apps/rpg_engine ne peut pas importer depuis src/ (legacy Exocortex)"
        return None

    return None


def verify_import_boundaries(repo_root: Path) -> List[str]:
    """
    Analyse les imports Python sous `packages/`, `apps/` et `src/` et retourne la liste
    des violations de frontières architecturales (`[]` si tout est conforme).
    """
    root = Path(repo_root).resolve()
    violations: List[str] = []

    for py_file in _iter_python_files(root, ("packages", "apps", "src")):
        rel_str = py_file.relative_to(root).as_posix()
        file_parts = _module_parts_for_file(py_file, root)
        src_zone = _classify_zone(file_parts)
        if src_zone is None:
            continue

        try:
            # utf-8-sig tolère les éventuels BOM UTF-8 hérités dans src/
            source = py_file.read_text(encoding="utf-8-sig")
            tree = ast.parse(source, filename=rel_str)
        except SyntaxError as exc:
            violations.append(f"{rel_str}:{exc.lineno or 1}: SyntaxError lors de l'analyse AST ({exc.msg})")
            continue

        imported = _resolve_imported_modules(
            tree,
            file_parts=file_parts,
            is_package_init=(py_file.name == "__init__.py"),
        )
        for lineno, mod_name in imported:
            dst_zone = _classify_zone(tuple(mod_name.split(".")))
            if dst_zone is None:
                continue
            reason = _check_single_import(src_zone, dst_zone)
            if reason:
                violations.append(f"{rel_str}:{lineno}: import '{mod_name}' — {reason}")

    return sorted(set(violations))


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(argv) if argv is not None else sys.argv[1:]
    repo_root = Path(args[0]).resolve() if args else Path(__file__).resolve().parent.parent
    violations = verify_import_boundaries(repo_root)
    if violations:
        print(f"[BOUNDARIES FAIL] {len(violations)} violation(s) détectée(s) :")
        for item in violations:
            print(f"  - {item}")
        return 1
    print("[BOUNDARIES OK] 0 violation d'import détectée (packages/, apps/, src/).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
