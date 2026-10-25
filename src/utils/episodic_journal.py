"""
Générateur unique des journaux épisodiques 01_Episodique/AAAA-MM-JJ.md (v0.5.6, A10).

Avant cette version, le cold start Takeout et la consolidation nocturne écrivaient chacun leur
propre journal : un journal cold start bloquait la consolidation de son jour, et le journal
nocturne écrasait les sessions Gemini du jour le plus récent. Désormais un journal est composé de
sections balisées, chacune remplacée séparément par son producteur :
- `telemetrie`  : consolidation nocturne (activité écran, tunnels, synthèse) ;
- `sessions_ia` : ingestion Takeout (sessions de chat de la journée) ;
- `lectures`    : pages lues et passages surlignés (v0.7.1), jamais exportée vers Drive ;
- `notes`       : texte écrit à la main hors balises (v0.9.3), conservé tel quel et jamais
  exporté vers Drive (aucune réécriture d'une autre section ne l'efface plus).
Le frontmatter est fusionné clé par clé.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

import yaml

from src.config import settings
from src.utils.atomic_io import atomic_write_text

SECTION_TELEMETRY = "telemetrie"
SECTION_AI_SESSIONS = "sessions_ia"
SECTION_READINGS = "lectures"
SECTION_NOTES = "notes"
SECTION_ORDER = (SECTION_TELEMETRY, SECTION_AI_SESSIONS, SECTION_READINGS, SECTION_NOTES)
# Sections tirées de la capture navigateur ou écrites à la main : jamais exportées vers Google Drive
PRIVATE_SECTIONS = (SECTION_READINGS, SECTION_NOTES)

_FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)$", re.DOTALL)
_SECTION_RE = re.compile(r"<!-- exo:section (\w+) -->\n?(.*?)\n?<!-- /exo:section \1 -->", re.DOTALL)
_JOURNAL_TITLE_RE = re.compile(r"^\s*#\s+Journal\s+Épisodique[^\n]*\n?")


def journal_path(date_str: str):
    return settings.EPISODIC_DIR / f"{date_str}.md"


def read_journal(date_str: str) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """
    Retourne (frontmatter, sections) d'un journal. Un journal antérieur à v0.5.6 (sans balises)
    est converti : un journal cold start devient la section `sessions_ia`, tout autre journal la
    section `telemetrie`.
    """
    path = journal_path(date_str)
    if not path.exists():
        return {}, {}
    raw = path.read_text(encoding="utf-8", errors="replace")
    match = _FRONTMATTER_RE.match(raw)
    frontmatter: Dict[str, Any] = {}
    body = raw
    if match:
        try:
            loaded = yaml.safe_load(match.group(1))
            frontmatter = loaded if isinstance(loaded, dict) else {}
        except yaml.YAMLError:
            frontmatter = {}
        body = match.group(2)

    sections = {name: content.strip() for name, content in _SECTION_RE.findall(body)}
    if sections:
        # Texte libre hors balises (notes écrites dans Obsidian) : versé dans la section `notes` (v0.9.3, I2)
        free_text = _JOURNAL_TITLE_RE.sub("", _SECTION_RE.sub("", body).strip(), count=1).strip()
        if free_text:
            previous = sections.get(SECTION_NOTES)
            sections[SECTION_NOTES] = f"{previous}\n\n{free_text}" if previous else free_text
    elif body.strip():
        legacy_body = re.sub(r"^\s*#\s+[^\n]*\n", "", body.strip(), count=1).strip()
        legacy_key = SECTION_AI_SESSIONS if frontmatter.get("origin") == "takeout_cold_start" else SECTION_TELEMETRY
        sections[legacy_key] = legacy_body
    return frontmatter, sections


def strip_sections(text: str, sections=PRIVATE_SECTIONS) -> str:
    """Retire d'un journal sérialisé les sections données (balises comprises)."""
    for name in sections:
        text = re.sub(
            rf"\n*<!-- exo:section {name} -->.*?<!-- /exo:section {name} -->\n?", "\n", text, flags=re.DOTALL
        )
    return text


def public_journal_text(date_str: str) -> str:
    """
    Journal destiné à l'export (Drive) : titre et sections publiques seulement. Le texte libre d'un
    journal non encore réécrit est aussi vu comme `notes`, donc jamais exporté (v0.9.3).
    """
    _, sections = read_journal(date_str)
    blocks = [sections[s] for s in SECTION_ORDER if s in sections and s not in PRIVATE_SECTIONS]
    blocks += [sections[s] for s in sorted(sections) if s not in SECTION_ORDER and s not in PRIVATE_SECTIONS]
    return f"# Journal Épisodique — {date_str}\n\n" + "\n\n".join(blocks)


def journal_has_section(date_str: str, section: str) -> bool:
    return section in read_journal(date_str)[1]


def write_journal_section(
    date_str: str,
    section: str,
    content: str,
    frontmatter_updates: Optional[Dict[str, Any]] = None,
    source: Optional[str] = None,
) -> Any:
    """Remplace une seule section du journal de la date (les autres sont conservées), écriture atomique."""
    frontmatter, sections = read_journal(date_str)
    frontmatter.pop("origin", None)  # remplacé par la liste `sources`
    frontmatter.update(frontmatter_updates or {})
    frontmatter["date"] = date_str
    frontmatter["type"] = "episodic_journal"
    if source:
        sources = list(frontmatter.get("sources") or [])
        if source not in sources:
            sources.append(source)
        frontmatter["sources"] = sources
    sections[section] = content.strip()

    ordered = [s for s in SECTION_ORDER if s in sections] + sorted(s for s in sections if s not in SECTION_ORDER)
    fm_yaml = yaml.safe_dump(
        {"date": frontmatter.pop("date"), "type": frontmatter.pop("type"), **frontmatter},
        sort_keys=False,
        allow_unicode=True,
    )
    blocks = [f"<!-- exo:section {name} -->\n{sections[name]}\n<!-- /exo:section {name} -->" for name in ordered]
    text = f"---\n{fm_yaml}---\n\n# Journal Épisodique — {date_str}\n\n" + "\n\n".join(blocks) + "\n"
    return atomic_write_text(journal_path(date_str), text)
