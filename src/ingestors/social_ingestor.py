"""
Ingestion brute des logs sociaux (v0.8.0) : `python run_exocortex.py --ingest-social [--path DOSSIER]`.

Les exports déposés dans SOCIAL_RAW_DIR (`social_raw/`, ignoré par Git) sont lus, dédoublonnés
(identifiant Discord, ou empreinte stable fil + date + auteur + texte pour Messenger) et stockés dans
`social_raw_messages`. Aucune analyse ici : statistiques (0.8.1) et sémantique (0.8.2) viennent ensuite.

Confidentialité :
- les conversations de SOCIAL_EXCLUDED_CONVERSATIONS ne sont jamais importées (et sont retirées si
  elles l'avaient été, avec les croyances, idées, Gold Examples et exemples du lexique qui en venaient) ;
- un message contenant la valeur d'un secret (mot de passe, clé d'API) n'est pas conservé ;
- ces données ne sont jamais exportées vers Google Drive.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from src.config import settings
from src.database.db_manager import DBManager
from src.ingestors.social_parsers import (
    SocialMessage,
    find_discord_message_dirs,
    find_messenger_threads,
    fold_name,
    parse_discord_package,
    parse_messenger_export,
)
from src.utils.privacy import contains_secret_disclosure

logger = logging.getLogger("Exocortex.SocialIngestor")

BATCH_SIZE = 2000


def _is_excluded(msg: SocialMessage, excluded: set) -> bool:
    return bool(excluded) and bool({fold_name(msg.conversation_name), fold_name(msg.conversation_id)} & excluded)


def ingest_social(
    db: DBManager,
    root: Optional[Path] = None,
    my_names: Optional[Iterable[str]] = None,
    excluded_conversations: Optional[Iterable[str]] = None,
) -> Dict[str, int]:
    """Importe tous les exports Discord et Messenger trouvés sous `root` ; retourne les compteurs."""
    root = Path(root or settings.SOCIAL_RAW_DIR)
    names = list(my_names if my_names is not None else settings.SOCIAL_MY_NAMES)
    excluded = {fold_name(c) for c in (excluded_conversations if excluded_conversations is not None else settings.SOCIAL_EXCLUDED_CONVERSATIONS) if c}
    stats = {"discord": 0, "messenger": 0, "new": 0, "excluded": 0, "secrets_dropped": 0, "mine": 0, "removed_conversations": 0}
    if not root.exists():
        logger.warning("Dossier des exports sociaux introuvable : %s", root)
        return stats

    if find_messenger_threads(root) and not names:
        logger.warning(
            "SOCIAL_MY_NAMES est vide : vos messages Messenger ne pourront pas être distingués de ceux de vos interlocuteurs."
        )

    def sources() -> Iterable[SocialMessage]:
        for messages_dir in find_discord_message_dirs(root):
            logger.info("Paquet Discord : %s", messages_dir)
            yield from parse_discord_package(messages_dir)
        yield from parse_messenger_export(root, names)

    batch: List[dict] = []
    for msg in sources():
        if _is_excluded(msg, excluded):
            stats["excluded"] += 1
            continue
        if contains_secret_disclosure(msg.content):
            stats["secrets_dropped"] += 1
            continue
        stats[msg.source] += 1
        stats["mine"] += int(msg.is_me)
        batch.append(msg.as_record())
        if len(batch) >= BATCH_SIZE:
            stats["new"] += db.insert_social_messages_batch(batch)
            batch = []
    stats["new"] += db.insert_social_messages_batch(batch)

    # Conversation exclue après un premier import : retirée de la base
    if excluded:
        for conv in db.get_social_conversations():
            if {fold_name(conv["conversation_name"] or ""), fold_name(conv["conversation_id"])} & excluded:
                stats["removed_conversations"] += 1
                db.delete_social_conversation(conv["source"], conv["conversation_id"])

    # Statistiques et rythmes (v0.8.1) : recalcul incrémental des jours et conversations touchés
    from src.consolidators.social_stats import refresh_social_stats

    refresh_social_stats(db, full=stats["removed_conversations"] > 0)
    # Unités de pensée (v0.8.2, CPU) ; leur classement attend la consolidation nocturne
    from src.consolidators.social_semantics import refresh_style_after_purge, refresh_units

    stats["units_changed"] = refresh_units(db)
    # Conversation retirée : profil de style, lexique et axiomes purgés de ce qui en venait (v0.9.4, P5)
    if stats["removed_conversations"]:
        refresh_style_after_purge(db)

    logger.info(
        "Logs sociaux : %d message(s) Discord, %d Messenger lus (%d nouveaux, %d à vous), %d exclus, %d secret(s) écartés.",
        stats["discord"], stats["messenger"], stats["new"], stats["mine"], stats["excluded"], stats["secrets_dropped"],
    )
    return stats
