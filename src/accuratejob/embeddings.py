"""文本向量化：KNN 检索、语义匹配、风格相似度都用它。

- ollama : nomic-embed-text 等本地 embedding 模型（推荐）
- tfidf  : scikit-learn TF-IDF，零模型依赖，离线可用（效果差一些，适合测试）
Ollama 不可用时自动回落到 tfidf。
"""

from __future__ import annotations

import logging

import numpy as np

from .config import Settings
from .ollama_api import OllamaAPI, OllamaError

log = logging.getLogger(__name__)
MAX_CHARS = 5500        # nomic-embed-text 上下文 2048 token；英文约 3.5–4 字符/token，数字多时更少


class Embedder:
    def __init__(self, settings: Settings, force_offline: bool = False, require_local: bool = False):
        self.require_local = require_local
        self.calls = 0
        self.backend = "tfidf" if force_offline else settings.get("embeddings.backend", "tfidf")
        self.model = settings.get("embeddings.model", "nomic-embed-text")
        self.host = settings.get("llm.local.host", "http://localhost:11434")
        self.api = OllamaAPI(self.host) if self.backend == "ollama" else None
        if require_local:
            if self.api is None or not self.api.is_loopback:
                raise OllamaError("Strict local inference requires loopback Ollama embeddings")
            self.api.require_model(self.model)
        if self.backend == "ollama" and not self._ollama_ok():
            if require_local:
                raise OllamaError(f"Required embedding model failed: {self.model}")
            log.warning("Ollama embedding 不可用，回落到 TF-IDF")
            self.backend = "tfidf"

    def _ollama_ok(self) -> bool:
        try:
            self.api.require_model(self.model)
            self._validate_vectors(self.api.embed(self.model, ["ping"]), 1)
            return True
        except Exception:
            return False

    @staticmethod
    def _validate_vectors(values, size):
        vecs = np.asarray(values, dtype=float)
        if (vecs.ndim != 2 or len(vecs) != size or vecs.shape[1] == 0
                or not np.isfinite(vecs).all() or np.any(np.linalg.norm(vecs, axis=1) == 0)):
            raise OllamaError("Invalid embeddings: shape, zero norm or nonfinite values")
        return vecs

    def encode(self, texts: list[str], fit_on: list[str] | None = None) -> np.ndarray:
        """返回 L2 归一化后的矩阵（行 = 文本），余弦相似度 = 点积。
        tfidf 模式下 fit_on 指定词表来源（通常 = 语料 + 查询）。"""
        texts = [t or "" for t in texts]
        if not texts:
            return np.zeros((0, 0))
        if self.backend == "ollama":
            # 请求里 truncate=False（超长就报错而不是悄悄截断）；这里先按字符截到模型上下文以内，
            # 免得一条长文本让整次运行回落到 TF-IDF、前后分数不可比
            if any(len(t) > MAX_CHARS for t in texts):
                # 同一个长 JD 每次相似度计算都会截一次：只在第一次提示，其余记 debug
                first = not getattr(self, "_warned_truncate", False)
                self._warned_truncate = True
                (log.info if first else log.debug)("embedding 输入超过 %d 字符，已截断（长 JD 只取前 %d 字符）", MAX_CHARS, MAX_CHARS)
                texts = [t[:MAX_CHARS] for t in texts]
            try:
                batches = [self._validate_vectors(self.api.embed(self.model, texts[i:i+16]), len(texts[i:i+16]))
                           for i in range(0, len(texts), 16)]
                vecs = np.concatenate(batches, axis=0)
                self.calls += len(batches)
            except Exception as exc:
                if self.require_local:
                    raise OllamaError(f"Required embedding inference failed: {exc}") from exc
                log.warning("Embedding 调用失败，回落 TF-IDF: %s", exc)
                self.backend = "tfidf"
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
        """queries × corpus 的余弦相似度矩阵。"""
        if not corpus or not queries:
            return np.zeros((len(queries), len(corpus)))
        allv = self.encode(queries + corpus)
        q, c = allv[: len(queries)], allv[len(queries):]
        return q @ c.T
