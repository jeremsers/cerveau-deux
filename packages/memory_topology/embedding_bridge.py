"""
Bridge d'embeddings bge-m3 100 % CPU (0 Mo VRAM) et implémentation mock déterministe.

Invariants :
- Aucun appel Ollama / llama-server / GPU / CUDA / pynvml.
- OnnxBgeM3Bridge force explicitement `providers=["CPUExecutionProvider"]`.
- Tous les vecteurs retournés sont en float32 de dimension 1024 normalisés L2 (||v|| == 1).
"""

from __future__ import annotations

import hashlib
import re
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Protocol, Sequence, Tuple, runtime_checkable

import numpy as np

BGE_M3_DIM = 1024
_CPU_EXECUTION_PROVIDERS: Tuple[str, ...] = ("CPUExecutionProvider",)
_TOKEN_RE = re.compile(r"[a-zA-Z0-9À-ÖØ-öø-ÿ_]+")


def l2_normalize(vec: np.ndarray) -> np.ndarray:
    """Normalise L2 un vecteur 1D ou un lot 2D en float32 (sécurisé contre la norme nulle)."""
    arr = np.asarray(vec, dtype=np.float32)
    if arr.ndim == 1:
        norm = float(np.linalg.norm(arr))
        if norm <= 1e-12:
            out = np.zeros_like(arr, dtype=np.float32)
            if out.size > 0:
                out[0] = 1.0
            return out
        return (arr / norm).astype(np.float32, copy=False)
    if arr.ndim == 2:
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        safe_norms = np.where(norms > 1e-12, norms, 1.0)
        normalized = (arr / safe_norms).astype(np.float32, copy=False)
        zero_rows = (norms[:, 0] <= 1e-12)
        if np.any(zero_rows) and normalized.shape[1] > 0:
            normalized[zero_rows, 0] = 1.0
        return normalized
    raise ValueError(f"Tableau 1D ou 2D attendu pour l2_normalize, reçu ndim={arr.ndim}.")


@runtime_checkable
class EmbeddingBridge(Protocol):
    """Contrat unique d'embedding CPU (0 Mo VRAM) consommé par le compilateur et le stockage."""

    dim: int

    def embed_one(self, text: str) -> np.ndarray:
        """Retourne un vecteur float32 normalisé L2 de forme (dim,)."""
        ...

    def embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        """Retourne une matrice float32 normalisée L2 de forme (N, dim)."""
        ...


class _LRUVectorCache:
    """Cache LRU léger en mémoire pour éviter de recalculer les ancres et requêtes fréquentes."""

    def __init__(self, max_size: int = 2048) -> None:
        self._max_size = max(0, int(max_size))
        self._store: OrderedDict[str, np.ndarray] = OrderedDict()

    def get(self, key: str) -> Optional[np.ndarray]:
        if self._max_size == 0 or key not in self._store:
            return None
        self._store.move_to_end(key)
        return self._store[key].copy()

    def put(self, key: str, value: np.ndarray) -> None:
        if self._max_size == 0:
            return
        self._store[key] = value.copy()
        self._store.move_to_end(key)
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


class DeterministicMockBridge:
    """
    Embedder déterministe pur CPU (0 Mo VRAM, zéro modèle disque) pour les tests unitaires
    et campagnes de calibration reproductibles à graine fixe (CRN).
    """

    def __init__(
        self,
        seed: int = 42,
        dim: int = BGE_M3_DIM,
        cache_size: int = 2048,
    ) -> None:
        if dim <= 0:
            raise ValueError("La dimension d'embedding doit être strictement positive.")
        self.seed = int(seed)
        self.dim = int(dim)
        self._cache = _LRUVectorCache(max_size=cache_size)
        self._overrides: Dict[str, np.ndarray] = {}

    def register_override(self, text: str, vector: Sequence[float] | np.ndarray) -> None:
        """Associe un vecteur exact (normalisé L2) à un texte donné pour les tests géométriques."""
        arr = np.asarray(vector, dtype=np.float32)
        if arr.shape != (self.dim,):
            raise ValueError(f"Vecteur override attendu de forme ({self.dim},), reçu {arr.shape}.")
        normed = l2_normalize(arr)
        self._overrides[text] = normed
        self._cache.put(text, normed)

    def _seed_for_key(self, key: str) -> int:
        digest = hashlib.blake2b(
            f"{self.seed}::{key}".encode("utf-8"),
            digest_size=8,
        ).digest()
        return int.from_bytes(digest, byteorder="little", signed=False)

    def _compute_vector(self, text: str) -> np.ndarray:
        if text in self._overrides:
            return self._overrides[text].copy()

        tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
        acc = np.zeros(self.dim, dtype=np.float64)

        # Composante lexicale (donne un recouvrement cosinus réaliste aux textes partageant du vocabulaire)
        for tok in tokens:
            rng = np.random.default_rng(self._seed_for_key(f"tok:{tok}"))
            acc += rng.standard_normal(self.dim)

        # Composante phrastique globale (distingue les formulations complètes même sans token)
        phrase_rng = np.random.default_rng(self._seed_for_key(f"txt:{text}"))
        acc += 0.35 * phrase_rng.standard_normal(self.dim)

        return l2_normalize(acc.astype(np.float32))

    def embed_one(self, text: str) -> np.ndarray:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        vec = self._compute_vector(text)
        self._cache.put(text, vec)
        return vec.copy()

    def embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        rows = [self.embed_one(t) for t in texts]
        return np.vstack(rows).astype(np.float32, copy=False)


TokenizerFn = Callable[[Sequence[str]], Dict[str, np.ndarray]]


class OnnxBgeM3Bridge:
    """
    Runtime bge-m3 ONNX strictement cantonné au CPU (`CPUExecutionProvider`, 0 Mo VRAM).

    Le chargement de la session est paresseux ou explicite et échoue proprement si le
    fichier modèle local ou `onnxruntime` est absent.
    """

    def __init__(
        self,
        model_path: Path | str,
        tokenizer_fn: Optional[TokenizerFn] = None,
        dim: int = BGE_M3_DIM,
        max_length: int = 512,
        cache_size: int = 2048,
        eager_load: bool = False,
    ) -> None:
        self.model_path = Path(model_path)
        self.dim = int(dim)
        self.max_length = int(max_length)
        self._tokenizer_fn = tokenizer_fn
        self._cache = _LRUVectorCache(max_size=cache_size)
        self._session: Any = None

        if eager_load:
            self._ensure_session()

    @staticmethod
    def get_execution_providers() -> Tuple[str, ...]:
        """Retourne les providers ONNX autorisés (exclusivement CPU)."""
        return _CPU_EXECUTION_PROVIDERS

    def _ensure_session(self) -> Any:
        if self._session is not None:
            return self._session

        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Modèle ONNX bge-m3 introuvable : '{self.model_path}'. "
                "Placez le fichier bge-m3 ONNX dans models/ ou utilisez DeterministicMockBridge en test."
            )

        try:
            import onnxruntime as ort  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Le package 'onnxruntime' est requis pour OnnxBgeM3Bridge (0 Mo VRAM CPU). "
                "Installez-le avec : pip install onnxruntime"
            ) from exc

        session_options = ort.SessionOptions()
        self._session = ort.InferenceSession(
            str(self.model_path),
            sess_options=session_options,
            providers=list(_CPU_EXECUTION_PROVIDERS),
        )
        return self._session

    def _tokenize(self, texts: Sequence[str]) -> Dict[str, np.ndarray]:
        if self._tokenizer_fn is not None:
            return self._tokenizer_fn(texts)
        raise RuntimeError(
            "Aucun tokenizer configuré pour OnnxBgeM3Bridge : fournissez `tokenizer_fn` "
            "(ex. tokenizer HuggingFace/tokenizers local pour BAAI/bge-m3)."
        )

    def _pool_output(self, raw_output: np.ndarray, attention_mask: Optional[np.ndarray]) -> np.ndarray:
        arr = np.asarray(raw_output, dtype=np.float32)
        if arr.ndim == 2:
            pooled = arr
        elif arr.ndim == 3:
            # BGE-M3 utilise l'état CLS (index 0) ou mean pooling si un masque est fourni
            if attention_mask is not None and attention_mask.ndim == 2:
                mask = attention_mask.astype(np.float32)[..., None]
                denom = np.maximum(mask.sum(axis=1), 1e-9)
                pooled = (arr * mask).sum(axis=1) / denom
            else:
                pooled = arr[:, 0, :]
        else:
            raise RuntimeError(f"Sortie ONNX inattendue de forme {arr.shape}.")

        if pooled.shape[1] != self.dim:
            raise RuntimeError(
                f"Dimension ONNX bge-m3 inattendue : reçu {pooled.shape[1]}, attendu {self.dim}."
            )
        return l2_normalize(pooled)

    def embed_one(self, text: str) -> np.ndarray:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        batch = self.embed_batch([text])
        return batch[0].copy()

    def embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        results: list[Optional[np.ndarray]] = [self._cache.get(t) for t in texts]
        missing_indices = [idx for idx, vec in enumerate(results) if vec is None]

        if missing_indices:
            session = self._ensure_session()
            missing_texts = [texts[idx] for idx in missing_indices]
            encoded = self._tokenize(missing_texts)
            input_names = {inp.name for inp in session.get_inputs()}
            feed = {k: v for k, v in encoded.items() if k in input_names}
            outputs = session.run(None, feed)
            if not outputs:
                raise RuntimeError("La session ONNX bge-m3 n'a retourné aucun tenseur.")
            vectors = self._pool_output(outputs[0], encoded.get("attention_mask"))
            for pos, orig_idx in enumerate(missing_indices):
                vec = vectors[pos]
                self._cache.put(texts[orig_idx], vec)
                results[orig_idx] = vec

        return np.vstack([v for v in results if v is not None]).astype(np.float32, copy=False)
