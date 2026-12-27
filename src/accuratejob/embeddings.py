"""Text embeddings, used for KNN retrieval, semantic matching and style similarity.

- builtin: nomic-embed-text, downloaded with the built-in model
- ollama : a local embedding model such as nomic-embed-text (recommended)
- tfidf  : scikit-learn TF-IDF, no model needed, works offline (weaker; good for tests)
Falls back to tfidf when neither is there.
"""

from __future__ import annotations

import logging

import numpy as np

from .builtin_server import BuiltinAPI
from .config import Settings
from .ollama_api import OllamaAPI, OllamaError, embedding_ollama_host, not_local_reason
from .privacy import error_text

log = logging.getLogger(__name__)
MAX_CHARS = 5500        # nomic-embed-text has a 2048-token context; English is about 3.5–4 characters per token, less with many numbers


class Embedder:
    def __init__(self, settings: Settings, force_offline: bool = False, require_local: bool = False):
        self.require_local = require_local
        self.calls = 0
        self.backend = "tfidf" if force_offline else settings.get("embeddings.backend", "tfidf")
        self.wanted = self.backend          # what settings asked for; backend is what is really used after a fallback
        self.model = settings.get("embeddings.model", "nomic-embed-text")
        self.host = embedding_ollama_host(settings)
        self.fallback: dict[str, str] = {}   # {"stage": config | start | probe | encode, "reason": …} once TF-IDF has taken over
        self.fallbacks = 0
        self.api = None
        if self.backend == "ollama":
            stage = "config"
            try:
                if reason := not_local_reason(self.host, self.model):
                    raise OllamaError(reason)
                self.api = OllamaAPI(self.host)
                stage = "start"
                self.api.require_model(self.model)
                stage = "probe"
                self._validate_vectors(self.api.embed(self.model, ["ping"]), 1)
            except Exception as exc:
                self._fall_back(stage, exc)
        elif self.backend == "builtin":
            self.api = BuiltinAPI(settings.root)
            try:                                     # started by the first text; until then only its file is looked for
                self.api.require_model(self.model)
            except Exception as exc:
                self._fall_back("start", exc)
        elif require_local:
            raise OllamaError("Strict local inference requires the built-in or loopback Ollama embeddings")

    def _fall_back(self, stage: str, exc: Exception) -> None:
        """TF-IDF takes over from here on, or strict mode stops."""
        if self.require_local:
            raise OllamaError(f"Required embedding model {self.model} failed ({stage}): {error_text(exc)}") from None
        log.warning("Local embeddings unavailable (%s); falling back to TF-IDF: %s", stage, error_text(exc))
        self.backend = "tfidf"
        self.fallbacks += 1
        self.fallback = {"stage": stage, "reason": {"config": "not_local" if self.host else "no_address", "start": "embedding_unavailable",
                                                    "probe": "bad_vectors", "encode": "embedding_failed"}[stage]}

    def status(self) -> dict:
        """What was asked for and what is really used, for the run summary."""
        return {"requested_backend": self.wanted, "effective_backend": self.backend, "fallback_reason": self.fallback.get("reason", ""),
                "fallback_stage": self.fallback.get("stage", ""), "fallback_count": self.fallbacks}

    @staticmethod
    def _validate_vectors(values, size):
        vecs = np.asarray(values, dtype=float)
        if (vecs.ndim != 2 or len(vecs) != size or vecs.shape[1] == 0
                or not np.isfinite(vecs).all() or np.any(np.linalg.norm(vecs, axis=1) == 0)):
            raise OllamaError("Invalid embeddings: shape, zero norm or nonfinite values")
        return vecs

    def encode(self, texts: list[str], fit_on: list[str] | None = None) -> np.ndarray:
        """Returns an L2-normalized matrix (row = text), so cosine similarity = dot product.
        In tfidf mode fit_on sets where the vocabulary comes from (usually corpus + queries)."""
        texts = [t or "" for t in texts]
        if not texts:
            return np.zeros((0, 0))
        if self.backend != "tfidf":
            # Requests use truncate=False (too long is an error, not a silent cut), so text is first cut to fit the model's context;
            # otherwise one long text would push the whole run back to TF-IDF and make scores incomparable
            if any(len(t) > MAX_CHARS for t in texts):
                # a long JD is cut again for every similarity call: warn once, log the rest at debug
                first = not getattr(self, "_warned_truncate", False)
                self._warned_truncate = True
                (log.info if first else log.debug)("Embedding input over %d characters was truncated (first %d characters of long JDs are used)", MAX_CHARS, MAX_CHARS)
                texts = [t[:MAX_CHARS] for t in texts]
            try:
                batches = [self._validate_vectors(self.api.embed(self.model, texts[i:i+16]), len(texts[i:i+16]))
                           for i in range(0, len(texts), 16)]
                vecs = np.concatenate(batches, axis=0)
                self.calls += len(batches)
            except Exception as exc:
                self._fall_back("encode", exc)
                return self.encode(texts, fit_on)
        else:
            from sklearn.feature_extraction.text import TfidfVectorizer

            vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
            try:
                vec.fit((fit_on or []) + texts)
                vecs = vec.transform(texts).toarray()
            except ValueError as exc:
                if "empty vocabulary" not in str(exc):
                    raise
                vecs = np.zeros((len(texts), 1))
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vecs / norms

    def similarity(self, queries: list[str], corpus: list[str]) -> np.ndarray:
        """Cosine similarity matrix of queries × corpus."""
        if not corpus or not queries:
            return np.zeros((len(queries), len(corpus)))
        allv = self.encode(queries + corpus)
        q, c = allv[: len(queries)], allv[len(queries):]
        return q @ c.T
