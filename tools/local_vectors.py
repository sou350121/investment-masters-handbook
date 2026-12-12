"""Small-corpus local vector store. Always score the full filtered set, on CPU."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from collections import Counter
import math
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from threading import Lock
from zipfile import BadZipFile

import numpy as np

from tools.query_text import search_text
from tools.text_search import _terms

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
DIM = 384
_encoder = None


def _encode(texts):
    """Only the dedicated encoder process imports Torch. Never modify the API process."""
    global _encoder
    if os.getenv("IMH_ONNX_DIR"):
        if _encoder is None:
            os.environ["TOKENIZERS_PARALLELISM"] = "false"
            from tools.onnx_encoder import Encoder
            _encoder = Encoder(os.environ["IMH_ONNX_DIR"])
        return _encoder(texts)
    if _encoder is None:
        # This text model does not use vision/audio. Do not import optional native
        # media extensions from an unrelated desktop application.
        sys.modules.setdefault("torchvision", None)
        sys.modules.setdefault("torchaudio", None)
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        import torch
        torch.set_num_threads(min(os.cpu_count() or 1, 4))
        from sentence_transformers import SentenceTransformer
        _encoder = SentenceTransformer(MODEL, revision=REVISION, device="cpu",
                                        local_files_only=True, trust_remote_code=False)
    return _encoder.encode(texts, batch_size=16, normalize_embeddings=True,
                           show_progress_bar=False, convert_to_numpy=True)


class TextEncoder:
    def __init__(self):
        self.pool = ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn"))
        self.lock = Lock()

    def __call__(self, texts):
        with self.lock:
            return self.pool.submit(_encode, texts).result(timeout=240 if len(texts) > 1 else 90)

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)


def _matrix(rows, count):
    a = np.asarray(rows, dtype=np.float32)
    if a.shape != (count, DIM) or not np.isfinite(a).all():
        raise ValueError("Invalid vector dimensions or nonfinite values")
    if not np.allclose(np.linalg.norm(a, axis=1), 1., atol=1e-4):
        raise ValueError("Expected unit-length embeddings")
    return a


def _signature(docs):
    digest = sha256(f"imh-1/{MODEL}/{REVISION}/{DIM}".encode())
    seen = set()
    for doc in docs:
        m = doc.metadata
        kind = m["source_type"]
        key = {"rule": "rule_id", "investor_doc": "chunk_id"}[kind]
        identity = (kind, m.get(key))
        if not identity[1] or identity in seen or not doc.page_content.strip():
            raise ValueError("Missing or duplicate document identity")
        seen.add(identity)
        digest.update(json.dumps([m, doc.page_content], ensure_ascii=False,
                                 sort_keys=True, allow_nan=False).encode())
    if not seen:
        raise ValueError("Cannot index an empty handbook")
    return digest.hexdigest()


def _read(path, signature, count):
    with np.load(path, allow_pickle=False) as archive:
        if archive["signature"].item() != signature:
            raise ValueError("Source or encoder changed")
        matrix = _matrix(archive["vectors"], count)
        if archive["checksum"].item() != sha256(matrix.tobytes()).hexdigest():
            raise ValueError("Damaged vector cache")
    return matrix


def _write(path, signature, matrix):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".npz", delete=False) as tmp:
        scratch = Path(tmp.name)
    try:
        np.savez_compressed(scratch, signature=signature, vectors=matrix,
                            checksum=sha256(matrix.tobytes()).hexdigest())
        _read(scratch, signature, len(matrix))
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def _match(meta, where):
    if where is None or where == {}:
        return True
    if not isinstance(where, dict):
        raise ValueError("Expected metadata filter")
    if "$and" in where:
        items = where["$and"]
        if (set(where) != {"$and"} or not isinstance(items, list) or not items
                or not all(isinstance(x, dict) and x for x in items)):
            raise ValueError("Invalid conjunction")
        return all(_match(meta, part) for part in items)
    if any(key not in {"investor_id", "kind", "source_type", "rule_id"}
           or not isinstance(value, str) for key, value in where.items()):
        raise ValueError("Invalid metadata filter")
    return all(meta.get(key) == value for key, value in where.items())


class LocalVectors:
    backend = "numpy"

    def __init__(self, docs, directory, encode=None):
        self.docs = list(docs)
        self.signature = _signature(self.docs)
        self.count = len(self.docs)
        self.rule_terms = {}
        self.df = Counter()
        for doc in self.docs:
            if doc.metadata["source_type"] == "rule":
                # Only the actual condition and rationale affect term overlap.
                core = doc.page_content.split("手册位置", 1)[0].partition("\nIF ")[2] or doc.page_content
                words = _terms(search_text(core).casefold())
                self.rule_terms[doc.metadata["rule_id"]] = words
                self.df.update(words)
        path = Path(directory) / "minilm-v1.npz"
        self.encode = encode or TextEncoder()
        try:
            try:
                self.matrix = _read(path, self.signature, self.count)
                self.cache = "loaded"
            except (OSError, ValueError, KeyError, EOFError, BadZipFile):
                self.cache = "rebuilt" if path.exists() else "built"
                self.matrix = _matrix(self.encode([d.page_content for d in self.docs]), self.count)
            # A readable file alone is insufficient. Check that live query vectors
            # still match the same model, row ordering and normalization.
            i = self.count // 2
            test = self._query(self.docs[i].page_content)
            if float(self.matrix[i] @ test) < .999:
                raise ValueError("Encoder self-check disagrees with index")
            if self.cache != "loaded":
                _write(path, self.signature, self.matrix)
            self.matrix.setflags(write=False)
        except BaseException:
            self.close()
            raise

    def close(self):
        if hasattr(self.encode, "close"):
            self.encode.close()

    def _query(self, text):
        return _matrix(self.encode([text]), 1)[0]

    def research_rules(self, query, k):
        """Re-rank all valid rule vectors against the user's words, not the portfolio fields."""
        query = search_text(query)
        hits = self.similarity_search_with_score(query, self.count, {"source_type": "rule"})
        words = _terms(query.split("\n", 1)[0].casefold())
        weights = {t: math.log(1 + len(self.rule_terms)/(1+self.df[t]))
                   for t in sorted(words) if t in self.df}
        total = sum(weights.values()) or 1.

        def rank(row):
            doc, distance = row
            rid = doc.metadata["rule_id"]
            # Preserve raw vector distance in the returned evidence.
            coverage = sum(v for t,v in weights.items() if t in self.rule_terms[rid]) / total
            return (rid == query.strip(), 1. - distance + .8 * coverage)

        return sorted(hits, key=rank, reverse=True)[:max(0,k)]

    def similarity_search_with_score(self, query, k=5, filter=None):
        if not query.strip() or k < 1:
            return []
        indices = [i for i, d in enumerate(self.docs) if _match(d.metadata, filter)]
        if not indices:
            return []
        similarities = (self.matrix @ self._query(query))[indices]
        order = np.argsort(-similarities, kind="stable")[:k]
        return [(self.docs[indices[j]], 1. - float(np.clip(similarities[j], -1., 1.)))
                for j in order]
