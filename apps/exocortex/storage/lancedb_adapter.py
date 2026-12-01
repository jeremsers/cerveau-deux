"""
Adaptateur LanceDB pur CPU (0 Mo VRAM) pour le Compilateur de Contexte Topologique.

Permet de lire les vecteurs bge-m3 pré-calculés sans jamais appeler Ollama/GPU,
d'agréger les vecteurs par branche taxonomique (macro_topic / sub_topic) et d'effectuer
des projections cosinus vectorisées pur CPU avec auto-exclusion lignée et filtrage privé.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

import numpy as np

from packages.memory_topology.embedding_bridge import BGE_M3_DIM, l2_normalize


def is_same_taxonomic_lineage(branch_a: Optional[str], branch_b: Optional[str]) -> bool:
    """
    Retourne True si `branch_a` et `branch_b` sont identiques ou liés par une relation
    parent/enfant taxonomique directe (`A` parent de `A/B`, ou `A/B` enfant de `A`).
    """
    if not branch_a or not branch_b:
        return False
    a = branch_a.strip().strip("/")
    b = branch_b.strip().strip("/")
    if not a or not b:
        return False
    return a == b or a.startswith(f"{b}/") or b.startswith(f"{a}/")


class LanceDBAdapter:
    """Lecteur/requêteur vectoriel pur CPU (LanceDB sur disque ou enregistrements en mémoire)."""

    def __init__(
        self,
        store_dir: Optional[Path | str] = None,
        table_name: str = "concepts",
        table: Any = None,
        records: Optional[Sequence[Dict[str, Any]]] = None,
        dim: int = BGE_M3_DIM,
    ) -> None:
        self.store_dir = Path(store_dir) if store_dir is not None else None
        self.table_name = table_name
        self._table = table
        self._records: Optional[List[Dict[str, Any]]] = list(records) if records is not None else None
        self._cached_table_records: Optional[List[Dict[str, Any]]] = None
        self.dim = int(dim)

    def invalidate_cache(self) -> None:
        """Vide le cache mémoire des enregistrements lus depuis la table LanceDB."""
        self._cached_table_records = None

    def _load_raw_records(self) -> List[Dict[str, Any]]:
        if self._records is not None:
            return self._records
        if self._cached_table_records is not None:
            return self._cached_table_records

        tbl = self._table
        if tbl is None and self.store_dir is not None and self.store_dir.exists():
            try:
                import lancedb

                db = lancedb.connect(str(self.store_dir))
                listing = db.list_tables() if hasattr(db, "list_tables") else db.table_names()
                names = getattr(listing, "tables", listing)
                if self.table_name in names:
                    tbl = db.open_table(self.table_name)
                    self._table = tbl
            except Exception:
                return []

        if tbl is None:
            return []

        try:
            df = tbl.to_pandas()
            if df.empty:
                self._cached_table_records = []
                return []
            loaded = df.to_dict("records")
            self._cached_table_records = loaded
            return loaded
        except Exception:
            return []

    def _extract_unit_vector(self, raw_vec: Any) -> Optional[np.ndarray]:
        if raw_vec is None:
            return None
        try:
            arr = np.asarray(raw_vec, dtype=np.float32)
        except Exception:
            return None
        if arr.shape != (self.dim,) or not np.all(np.isfinite(arr)):
            return None
        return l2_normalize(arr)

    def load_branch_vectors(self) -> Dict[str, List[np.ndarray]]:
        """
        Regroupe les vecteurs float32[1024] normalisés par chemin de branche taxonomique
        (`macro_topic` ou `macro_topic/sub_topic`).
        """
        grouped: Dict[str, List[np.ndarray]] = {}
        for rec in self._load_raw_records():
            macro = str(rec.get("semantic_topic") or rec.get("macro_topic") or "").strip()
            if not macro:
                continue
            vec = self._extract_unit_vector(rec.get("vector"))
            if vec is None:
                continue
            sub = str(rec.get("sub_topic") or "").strip()
            node_path = f"{macro}/{sub}" if sub else macro
            grouped.setdefault(node_path, []).append(vec)
        return grouped

    def query_by_vector(
        self,
        vector: np.ndarray,
        top_k: int = 10,
        exclude_branch: Optional[str] = None,
        exclude_topics: Optional[Sequence[str]] = None,
        target_branch: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Recherche cosinus pur CPU (0 Mo VRAM) dans les vecteurs chargés, avec exclusion
        stricte de lignée (`exclude_branch` : même branche, parent ou enfant), filtrage
        des macro-catégories confidentielles (`exclude_topics`) et filtre optionnel `target_branch`.
        """
        query = l2_normalize(np.asarray(vector, dtype=np.float32))
        if query.shape != (self.dim,):
            raise ValueError(f"Vecteur requête attendu de forme ({self.dim},), reçu {query.shape}.")

        excluded: Set[str] = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
        target_clean = target_branch.strip().strip("/") if target_branch else None
        candidates: List[Dict[str, Any]] = []
        vectors: List[np.ndarray] = []

        for rec in self._load_raw_records():
            macro = str(rec.get("semantic_topic") or rec.get("macro_topic") or "").strip()
            sub = str(rec.get("sub_topic") or "").strip()
            branch = f"{macro}/{sub}" if (macro and sub) else macro
            if macro in excluded or branch in excluded:
                continue
            if exclude_branch and is_same_taxonomic_lineage(branch, exclude_branch):
                continue
            if target_clean and branch != target_clean:
                continue
            vec = self._extract_unit_vector(rec.get("vector"))
            if vec is None:
                continue
            candidates.append(
                {
                    "id": str(rec.get("id") or rec.get("slug") or ""),
                    "title": str(rec.get("title") or ""),
                    "branch": branch,
                    "macro_topic": macro,
                    "sub_topic": sub or None,
                }
            )
            vectors.append(vec)

        if not vectors:
            return []

        mat = np.vstack(vectors)
        scores = mat @ query
        order = np.argsort(-scores)[: max(0, int(top_k))]
        results: List[Dict[str, Any]] = []
        for idx in order:
            item = dict(candidates[int(idx)])
            item["cosine_similarity"] = float(np.clip(scores[int(idx)], -1.0, 1.0))
            results.append(item)
        return results
