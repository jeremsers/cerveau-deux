---
ticket_id: "S1_T03"
sprint: "sprint_01_socle_snapshots"
epic: "Générateur de Snapshots Taxonomiques"
title: "Générateur de snapshots taxonomiques (t1 -> t2) et hooks de capture incrémentale"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S1_T01"
  - "S1_T02"
target_modules:
  - "apps/exocortex/storage/snapshot_manager.py"
  - "src/consolidators/graph_defragmenter.py"
  - "src/consolidators/taxonomy_consolidator.py"
vram_budget: "0 Mo VRAM"
---

# S1_T03 — Générateur de snapshots taxonomiques ($t_1 \to t_2$)

## 1. Objectif
Matérialiser périodiquement le « soi à l'instant $t$ » en figeant l'état géométrique et taxonomique de la base (`macro_topic` niveau 1 et `sub_topic` niveau 2) dans `snapshot_runs` et `tree_snapshots`. Chaque nœud agrège son centroïde `bge-m3` normalisé, sa `polarity_map` $(\mu, \sigma^2)$ par axe actif, ses compteurs de croyances/entités et son score de cohésion interne, en pur CPU.

## 2. Contrats & Signatures

```python
class SnapshotManager:
    def __init__(
        self,
        db: DBManager,
        vector_adapter: LanceDBAdapter,
        embedder: EmbeddingBridge,
    ) -> None: ...

    def create_snapshot(
        self,
        trigger_type: Literal["weekly", "consolidation", "manual"] = "manual",
        snapshot_id: Optional[str] = None,
        now: Optional[datetime] = None,
        notes: str = "",
    ) -> SnapshotSummary: ...

    def list_snapshots(self, limit: int = 52) -> List[SnapshotRunRecord]: ...

    def get_snapshot_tree(
        self,
        snapshot_id: str,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> Dict[str, TreeNodeSnapshot]: ...

    def select_reference_snapshot(
        self,
        current_snapshot_id: str,
        lookback_days: int = 30,
    ) -> Optional[str]: ...
```

### Hooks de déclenchement (non bloquants)
- **Hebdomadaire :** appelé en fin de cycle de `graph_defragmenter.py` (`trigger_type="weekly"`), après hygiène des doublons.
- **Événementiel :** appelé à l'issue d'une consolidation taxonomique majeure (`taxonomy_consolidator.py`, `trigger_type="consolidation"`).
- **Manuel :** invocable par CLI / futur endpoint FastAPI (`trigger_type="manual"`).

## 3. Invariants Stricts
- **`0 Mo VRAM` :** réutilise en priorité les vecteurs `bge-m3` déjà stockés dans LanceDB ; tout embedding manquant passe uniquement par `EmbeddingBridge` CPU.
- **Horloge injectable (`now`) :** aucun appel direct non injectable à `datetime.now()` pour éviter toute bombe temporelle dans les tests.
- **Confidentialité :** la lecture filtrée (`exclude_topics`) permet d'exclure à la source les macro-catégories privées (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`) pour les consommateurs externes.
- **Herméticité tests :** tests exécutés exclusivement dans `tmp_path` avec fixture `exo_env` ; `Vault_Data/` réel strictement intact.
- **Budget performance :** génération complète d'une base type (500 fiches + 34 sous-domaines + 16 macro-topics) en **`< 2,0 s` sur CPU**, poids SQLite **`< 500 Ko`** par snapshot.

## 4. Critères d'Acceptation
- [ ] `create_snapshot` calcule correctement les centroïdes normalisés L2 par `macro_topic` (niveau 1) et `macro_topic/sub_topic` (niveau 2), ainsi que `cohesion_score` (cosinus moyen des membres vs centroïde).
- [ ] Une branche sans vecteurs ou vide est gérée proprement sans division par zéro ni exception bloquante.
- [ ] `select_reference_snapshot` sélectionne le snapshot le plus proche de `J - lookback_days` (ex. $J-30$ ou $J-90$) et renvoie `None` s'il n'existe qu'un seul snapshot.
- [ ] Deux créations consécutives sur données inchangées produisent des centroïdes identiques (écart cosinus `< 1e-6`).
- [ ] Benchmark unitaire vérifiant latence `< 2 s` et taille `< 500 Ko` sur un jeu synthétique de 500 documents / 50 branches.

## 5. Critères de Sortie pour l'Audit
- Remplir les mesures de latence, empreinte disque et stabilité déterministe dans `sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md`.
- Préparer la sérialisation d'une paire de snapshots synthétiques $(t_1, t_2)$ réutilisable par la **Sonde 3** au Sprint 3.
