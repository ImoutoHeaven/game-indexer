"""BGE-M3 embedding wrapper."""

from functools import lru_cache
import logging
import os
from typing import List, Optional

import numpy as np
from FlagEmbedding import BGEM3FlagModel

logger = logging.getLogger(__name__)


def _resolve_local_model_path(model_name: str) -> Optional[str]:
    """Return the cached local snapshot directory for a Hub model ID, or None."""
    if not model_name or os.path.exists(model_name):
        return None
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        return None
    try:
        # Resolve from the local HF cache first so warm startups skip Hub network checks.
        return snapshot_download(repo_id=model_name, local_files_only=True)
    except Exception:  # noqa: BLE001
        return None


class BgeM3Embedder:
    """Encapsulates BGEM3FlagModel for dense encoding."""

    def __init__(self, model_name: str = "BAAI/bge-m3", use_fp16: bool = False):
        local_path = _resolve_local_model_path(model_name)
        if local_path:
            try:
                self.model = BGEM3FlagModel(local_path, use_fp16=use_fp16)
                return
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Failed to load cached snapshot %s (%s); falling back to %s",
                    local_path,
                    exc,
                    model_name,
                )
        self.model = BGEM3FlagModel(model_name, use_fp16=use_fp16)

    def encode_dense(self, texts: List[str], batch_size: int = 64, max_length: int = 128) -> np.ndarray:
        """
        Encode a list of texts into dense vectors.

        Returns a numpy array with shape (len(texts), 1024). Empty input returns
        an empty array with the same second dimension.
        """
        if not texts:
            return np.zeros((0, 1024), dtype=np.float32)

        encoded = self.model.encode(
            texts,
            batch_size=batch_size,
            max_length=max_length,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False,
        )
        dense_vecs = encoded["dense_vecs"]
        return dense_vecs


@lru_cache(maxsize=None)
def get_cached_bge_m3(model_name: str, use_fp16: bool) -> BgeM3Embedder:
    """Return one cached embedder instance per (model_name, use_fp16) pair."""
    return BgeM3Embedder(model_name=model_name, use_fp16=use_fp16)
