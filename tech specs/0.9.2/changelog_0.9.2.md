---
task_id: "EXO-034"
project_id: "exocortex"
component_tag: "taxonomy"
title: "v0.9.2 — Correctif de la rétro-classification : progression visible et fin de l'effet « Divers »"
status: "done"
---
# EXO-034 — v0.9.2 — Correctif de la rétro-classification

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Constat (premier lancement réel de `--backfill-taxonomy`)
1. **Aucune progression affichée** : après la ligne de lancement, rien pendant 5 minutes. La commande a été interrompue ; le dernier log visible était le déchargement du modèle (bloc `finally`), sans bilan, et `Taxonomie_Tags.md` n'a pas été réécrit. Les éléments classés avant l'arrêt étaient bien enregistrés (93 activités, 340 sessions) ; 139 sessions, les plus anciennes, restaient à classer.
2. **276 sessions sur 340 rangées dans « Divers »**. Un appel de diagnostic au 12B (sans écriture) a montré que c'était le **modèle** qui choisissait « Divers » : les premiers éléments sans proposition avaient été rangés dans « Divers » par le code, ce sous-domaine apparaissait ensuite dans la liste des sous-domaines existants envoyée au modèle, et la consigne « réutilise en priorité un existant » le lui faisait recopier pour tout. Effet boule de neige.
3. **Texte trop pauvre pour les sessions** : seul leur résumé était envoyé, c'est-à-dire le début du premier prompt (140 caractères, souvent avec des fautes de frappe).

### 1.2 Corrections
1. **Progression** : annonce du nombre d'éléments à traiter pour chaque type (activités, sessions, rafales) et barre de progression. **Ctrl+C** devient un arrêt propre : bilan affiché, `Taxonomie_Tags.md` réécrit, reprise au lancement suivant.
2. **Plus de « Divers » par défaut** : un élément oublié par le modèle ou classé sous un intitulé générique reste **à classer** (repris au passage suivant) au lieu d'être rangé dans « Divers ». `resolve_sub_topic` refuse les intitulés génériques proposés (`GENERIC_SUB_TOPICS` : Divers, Autre, Général, Misc…) ; « Divers » reste réservé au plafond de sous-domaines par pilier.
3. **Prompt** : « Divers » n'est plus listé parmi les sous-domaines existants, et la consigne interdit tout intitulé fourre-tout.
4. **Sessions** : le texte envoyé ajoute au résumé les titres des fiches distillées de la session.
5. **Réparation** : option `--reset-divers` (avec `--backfill-taxonomy`) qui remet à classer les éléments rangés dans « Divers » et retire ces sous-domaines du registre avant de reclasser ; les entités déjà relevées sont conservées.

### 1.3 Fichiers modifiés
`src/consolidators/taxonomy_consolidator.py`, `src/database/db_manager.py`, `src/llm/prompts.py`, `src/config.py`, `run_exocortex.py`, `src/__init__.py`, `src/web_gui/index.html`, `start_web_center.bat`, `tests/test_v061_taxonomy_maintenance_verification.py`.

## 2. VÉRIFICATION

- **Diagnostic réel** (12B local, aucune écriture en base) sur 8 sessions qui avaient été rangées dans « Divers » : avant correction, 8 « Divers » ; après correction, 8 sous-domaines précis (« Nationalisme_Sociologie », « Théories_Intelligence », « Civilisations_Précolombiennes », « Stratégie_Contenu », « Psychophysique_UX »…) avec leurs entités.
- **Rejeu sur une copie de la base réelle** (modèle simulé) : les 139 sessions restantes passent sans erreur et le document de taxonomie est écrit, ce qui confirme que l'arrêt du premier lancement était une interruption et non une erreur.
- Test v0.6.1 qui figeait l'ancien comportement remplacé, et 5 tests ajoutés : élément oublié ou générique laissé à classer, intitulés génériques refusés et absents du prompt, remise à zéro de « Divers », titres de fiches dans le texte des sessions, interruption conservant le travail fait et affichant le bilan.

Résultats : **338 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

## 3. POINTS D'ATTENTION
- **À lancer une fois** : `python run_exocortex.py --backfill-taxonomy --reset-divers` remet à classer les 276 sessions rangées à tort dans « Divers » et les reclasse avec le prompt corrigé.
- Un élément que le modèle ne parvient jamais à classer revient à chaque lancement (sans rien casser) ; il peut être ignoré.
