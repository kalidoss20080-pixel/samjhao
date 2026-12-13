from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

try:
    import faiss  # type: ignore
except Exception:
    faiss = None
import numpy as np

from app.config import settings

RULES_PATH = Path(__file__).resolve().parent.parent / "data" / "verified_gov_rules.json"

UNAVAILABLE_MESSAGE = (
    "Official rule verification is unavailable. Please contact a government office or verified helper."
)


class OfficialRuleRAG:
    def __init__(self):
        self.rules: list[dict[str, Any]] = []
        self.corpus_texts: list[str] = []
        self.index = None
        self.embedding_backend = "uninitialized"
        self.st_model = None
        self.vocab: dict[str, int] = {}
        self.idf: np.ndarray | None = None
        self._load_and_index()

    def _rule_to_doc_text(self, rule: dict[str, Any]) -> str:
        parts = [
            rule.get("scheme_name", ""),
            " ".join(rule.get("aliases", [])),
            " ".join(rule.get("notice_categories", [])),
            rule.get("issuing_department", ""),
            rule.get("summary", ""),
            " ".join(rule.get("eligibility_and_rules", [])),
            " ".join(rule.get("required_documents", [])),
            " ".join(rule.get("keywords", [])),
        ]
        return " | ".join(p for p in parts if p)

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        tokens = re.findall(r"[a-z0-9]{2,}|[\u0900-\u097F\u0B00-\u0B7F\u0B80-\u0BFF]{2,}", text.lower())
        # Add simple bigrams for stronger phrase matching like "e kyc", "old age", "ration card"
        bigrams = [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        return tokens + bigrams

    @staticmethod
    def _keyword_matches(keyword: str, query_lower: str) -> bool:
        kw = keyword.lower().strip()
        if not kw:
            return False
        # Require word/token boundaries (Latin + Indic blocks) so short terms like "can" never match "cancel"
        return bool(
            re.search(
                rf"(?<![a-z0-9\u0900-\u097F\u0B00-\u0B7F\u0B80-\u0BFF]){re.escape(kw)}(?![a-z0-9\u0900-\u097F\u0B00-\u0B7F\u0B80-\u0BFF])",
                query_lower,
            )
        )

    def _fit_tfidf(self, docs: list[str]) -> np.ndarray:
        tokenized = [self._tokenize(d) for d in docs]
        vocab: dict[str, int] = {}
        df: dict[str, int] = {}
        for toks in tokenized:
            seen = set()
            for t in toks:
                if t not in vocab:
                    vocab[t] = len(vocab)
                if t not in seen:
                    df[t] = df.get(t, 0) + 1
                    seen.add(t)

        n_docs = len(docs)
        idf = np.zeros(len(vocab), dtype=np.float32)
        for term, idx in vocab.items():
            idf[idx] = math.log((1.0 + n_docs) / (1.0 + df.get(term, 0))) + 1.0

        self.vocab = vocab
        self.idf = idf
        return self._encode_tfidf(docs)

    def _encode_tfidf(self, texts: list[str]) -> np.ndarray:
        mat = np.zeros((len(texts), len(self.vocab)), dtype=np.float32)
        for i, text in enumerate(texts):
            toks = self._tokenize(text)
            if not toks:
                continue
            counts: dict[int, int] = {}
            for t in toks:
                idx = self.vocab.get(t)
                if idx is not None:
                    counts[idx] = counts.get(idx, 0) + 1
            for idx, c in counts.items():
                mat[i, idx] = (1.0 + math.log(c)) * self.idf[idx]
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return (mat / norms).astype(np.float32)

    def _load_and_index(self) -> None:
        with open(RULES_PATH, "r", encoding="utf-8") as f:
            self.rules = json.load(f)

        self.corpus_texts = [self._rule_to_doc_text(r) for r in self.rules]

        # Use SentenceTransformers only when explicitly enabled via ENABLE_NEURAL_EMBEDDINGS=true
        # (avoids multi-minute transformers import overhead on CPU-only hackathon environments)
        import os
        if os.getenv("ENABLE_NEURAL_EMBEDDINGS", "false").lower() == "true":
            try:
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(settings.embedding_model, local_files_only=True)
                embeddings = model.encode(
                    self.corpus_texts, normalize_embeddings=True, convert_to_numpy=True
                ).astype(np.float32)
                self.st_model = model
                self.embedding_backend = f"sentence-transformers/{settings.embedding_model}"
            except Exception:
                embeddings = self._fit_tfidf(self.corpus_texts)
                self.embedding_backend = "local-tfidf-cosine-vector"
        else:
            embeddings = self._fit_tfidf(self.corpus_texts)
            self.embedding_backend = "local-tfidf-cosine-vector"

        dim = embeddings.shape[1]
        self.embeddings = embeddings
        if faiss is not None:
            try:
                self.index = faiss.IndexFlatIP(dim)
                self.index.add(embeddings)
                self.vector_store = "faiss-IndexFlatIP"
                return
            except Exception:
                pass
        self.index = "numpy"
        self.vector_store = "numpy-cosine-index"

    def _encode_query(self, query: str) -> np.ndarray:
        if self.st_model is not None:
            vec = self.st_model.encode(
                [query], normalize_embeddings=True, convert_to_numpy=True
            ).astype(np.float32)
            return vec
        return self._encode_tfidf([query])

    @staticmethod
    def _is_outdated(published_date_str: str) -> tuple[bool, int]:
        try:
            pub = datetime.strptime(published_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            age_days = (datetime.now(timezone.utc) - pub).days
            return age_days > 730, age_days
        except Exception:
            return False, 0

    def retrieve(self, query_text: str, top_k: int = 3) -> dict[str, Any]:
        if not query_text or not query_text.strip() or self.index is None:
            return {
                "verification_status": "unavailable",
                "message": UNAVAILABLE_MESSAGE,
                "matched_rules": [],
                "top_score": 0.0,
                "embedding_backend": self.embedding_backend,
            }

        q_vec = self._encode_query(query_text)
        k = min(top_k, len(self.rules))
        if self.index == "numpy":
            sims = (self.embeddings @ q_vec.T).reshape(-1)
            top_indices = np.argsort(sims)[::-1][:k]
            scores = [[float(sims[i]) for i in top_indices]]
            indices = [top_indices.tolist()]
        else:
            scores, indices = self.index.search(q_vec, k)

        q_lower = query_text.lower()
        candidates = []
        for raw_score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.rules):
                continue
            rule = self.rules[idx]
            # Hybrid keyword overlap boost (bounded, word-boundary safe)
            keywords = rule.get("keywords", []) + rule.get("aliases", [])
            hits = sum(1 for kw in keywords if self._keyword_matches(kw, q_lower))
            keyword_bonus = min(0.35, hits * 0.10)
            raw_val = float(raw_score)
            # Prevent a single generic keyword from falsely qualifying an unrelated text
            if raw_val < 0.06 and hits < 2:
                combined_score = raw_val
            else:
                combined_score = min(0.98, raw_val + keyword_bonus)

            outdated, age_days = self._is_outdated(rule.get("published_date", ""))
            candidates.append(
                {
                    "rule_id": rule["rule_id"],
                    "scheme_name": rule["scheme_name"],
                    "notice_categories": rule["notice_categories"],
                    "issuing_department": rule["issuing_department"],
                    "source_name": rule["source_name"],
                    "official_url": rule["official_url"],
                    "secondary_url": rule.get("secondary_url", ""),
                    "published_date": rule["published_date"],
                    "is_outdated": outdated,
                    "age_days": age_days,
                    "freshness_note": (
                        f"Source is {age_days // 365}+ years old; verify current circular at official office."
                        if outdated
                        else "Verified recent official source."
                    ),
                    "summary": rule["summary"],
                    "eligibility_and_rules": rule["eligibility_and_rules"],
                    "required_documents": rule["required_documents"],
                    "official_contact_office": rule["official_contact_office"],
                    "vector_similarity": round(float(raw_score), 3),
                    "match_score": round(combined_score, 3),
                }
            )

        candidates.sort(key=lambda x: x["match_score"], reverse=True)
        top_score = candidates[0]["match_score"] if candidates else 0.0

        # Filter out clearly unrelated matches below threshold
        qualified = [c for c in candidates if c["match_score"] >= settings.rag_similarity_threshold]

        if not qualified:
            return {
                "verification_status": "unavailable",
                "message": UNAVAILABLE_MESSAGE,
                "matched_rules": [],
                "top_score": round(top_score, 3),
                "embedding_backend": self.embedding_backend,
            }

        top_rule = qualified[0]
        status = "outdated_source" if top_rule["is_outdated"] else "verified"
        return {
            "verification_status": status,
            "message": (
                "Official rule matched, but the source document is outdated. Confirm with the issuing office."
                if status == "outdated_source"
                else "Verified against official government rule knowledge base."
            ),
            "matched_rules": qualified,
            "top_score": round(top_score, 3),
            "embedding_backend": self.embedding_backend,
        }


_RAG_INSTANCE: OfficialRuleRAG | None = None


def get_rag_engine() -> OfficialRuleRAG:
    global _RAG_INSTANCE
    if _RAG_INSTANCE is None:
        _RAG_INSTANCE = OfficialRuleRAG()
    return _RAG_INSTANCE
