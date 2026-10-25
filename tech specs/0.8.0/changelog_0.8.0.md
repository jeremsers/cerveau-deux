---
task_id: "EXO-028"
project_id: "exocortex"
component_tag: "social-logs"
title: "v0.8.0 — Ingestion brute des logs sociaux (Discord, Messenger)"
status: "done"
---
# EXO-028 — v0.8.0 — Ingestion brute des logs sociaux (Discord, Messenger)

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Premier lot du Pilier 3 (logs sociaux et jumeau socratique). Il pose le pipeline d'entrée : lire les exports officiels de vos messageries, en garder une copie brute dédoublonnée et datée en heure locale, sans aucune analyse. Les statistiques sociales (0.8.1), le style, le lexique et les axiomes (0.8.2) et le moteur dialectique (0.8.3) s'appuieront sur cette table.

### 1.2 Contenu
1. **Parseurs** (`src/ingestors/social_parsers.py`, bibliothèque standard uniquement) :
   - **Discord, paquet officiel** : `messages/index.json` (identifiant → nom du salon), un dossier par salon (`c<id>/` récent ou `<id>/` ancien) avec `channel.json` et `messages.json` **ou** `messages.csv`. Type de conversation (MP, groupe, serveur) lu dans `channel.json` (codes numériques ou textuels). Le paquet ne contient **que vos messages** : tous sont marqués `is_me`, auteur `me`. Messages réduits à une pièce jointe ignorés.
   - **Messenger, export Facebook** : `messages/…/message_N.html`, avec les classes récentes (`_a6-g`, `_a6-h`, `_a6-p`, `_a6-o`) et anciennes (`uiBoxWhite`, `_2pio`, `_2let`, `_2lem`) ; analyse HTML par un constructeur d'arbre minimal (`html.parser`), sauts de ligne `<br>` conservés. `message_N.json` également lu, avec correction de l'encodage latin-1 erroné des exports JSON de Facebook. Conversation de groupe si plus d'un interlocuteur.
   - **Dates** : formats courts (« 24 oct. 2026, 21:03 »), longs (« 24 octobre 2026 à 21:05:12 », non gérés jusqu'ici), américains (« déc. 3, 2025 10:15:04 am ») et ISO avec fuseau (convertis en heure locale `LOCAL_TIMEZONE`).
   - **Texte** : fins de ligne normalisées, espaces insécables (fréquentes en français) remplacées.
2. **Identité** : `SOCIAL_MY_NAMES` (vos noms Messenger, comparés sans accents ni casse) ; un avertissement est émis si la liste est vide alors qu'un export Messenger est présent.
3. **Table `social_raw_messages`** (migration v9) : source, `message_id` unique (identifiant Discord, ou empreinte stable fil + date + auteur + texte pour Messenger, qui n'a pas d'identifiant), horodatage local, auteur, `is_me`, contenu, nombre de caractères, conversation (identifiant, nom, type `dm`/`group`/`server`), date d'import.
4. **Ingestion** (`src/ingestors/social_ingestor.py`, `python run_exocortex.py --ingest-social [--path DOSSIER]`) : recherche récursive de tous les paquets Discord et exports Messenger sous `SOCIAL_RAW_DIR` (`social_raw/`), insertion par lots de 2 000, réimport sans doublon.
5. **Confidentialité** :
   - `SOCIAL_EXCLUDED_CONVERSATIONS` (nom, identifiant ou nom de dossier) : conversations jamais importées, et **retirées** de la base si elles l'avaient été avant d'être exclues ;
   - un message contenant la valeur d'un secret (`contains_secret_disclosure`) n'est pas conservé ;
   - `social_raw/` est ignoré par Git (sauf `.gitkeep`) ; la table n'est lue par aucun export Drive ;
   - les tests sont isolés du vrai dossier (`SOCIAL_RAW_DIR` redirigé par `conftest.py`).

### 1.3 Fichiers modifiés
`src/ingestors/social_parsers.py` (nouveau), `src/ingestors/social_ingestor.py` (nouveau), `src/database/db_manager.py`, `src/config.py`, `run_exocortex.py`, `tests/conftest.py`, `.gitignore`, `social_raw/.gitkeep` (nouveau), `.env.example`, `README.md`, `src/__init__.py`, `src/web_gui/index.html`, `start_web_center.bat`, `tests/test_v080_social_ingestion_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v080_social_ingestion_verification.py` (14 tests), sur des exports synthétiques reproduisant les formats réels :
- **Dates** : quatre formats français/anglais/ISO, conversion d'un horodatage UTC en heure locale.
- **Discord** : salon MP au format JSON et salon de serveur au format CSV (message multiligne), noms tirés de `index.json`, pièce jointe seule ignorée, tous les messages à vous.
- **Messenger** : HTML récent (espace insécable, `<br>`, date longue « à »), HTML ancien en groupe (identité reconnue sans accents, entités HTML décodées), message vide ignoré, identifiants stables d'un import à l'autre ; JSON avec encodage Facebook corrigé (« Café », « Jérémy »).
- **Ingestion** : 3 messages Discord + 7 Messenger, 1 secret écarté, 6 messages à vous, réimport sans doublon ; conversation exclue ignorée puis retirée de la base ; avertissement sans identité ; dossier absent sans erreur.
- **Confinement** : migration v9, `social_raw/` ignoré par Git, dossier de test distinct du vrai, aucune référence à la table dans la compilation Drive ; commande CLI déclarée.

Résultats : **278 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

## 3. POINTS D'ATTENTION
- **Avant le premier import** : renseigner `SOCIAL_MY_NAMES` (votre nom exact dans Messenger, éventuellement plusieurs graphies) et, si besoin, `SOCIAL_EXCLUDED_CONVERSATIONS`.
- **Discord** : demander le paquet dans Paramètres → Confidentialité et sécurité → Demander toutes mes données ; il arrive sous quelques jours. Il ne contient que vos messages : les statistiques relationnelles complètes (qui vous parle) ne seront possibles que pour Messenger.
- **Messenger** : choisir l'export « Messages » au format HTML (ou JSON) dans « Télécharger vos informations » ; décompresser l'archive dans `social_raw/`.
- Facebook modifie régulièrement les classes de son export HTML : si un nouvel export n'est plus reconnu (0 message lu), préférer le format JSON, que le parseur lit aussi.
