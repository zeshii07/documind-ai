import math
import re
from collections import Counter


class BM25Service:
    """Dependency-free BM25Okapi-style keyword ranker."""

    # Common English function words add little lexical meaning. Keep negations
    # such as "not", "no", and "nor" because they can change a statement's meaning.
    STOP_WORDS = {
        "a", "an", "and", "are", "as", "at", "be", "been", "being",
        "but", "by", "can", "could", "did", "do", "does", "doing",
        "for", "from", "had", "has", "have", "having", "he", "her",
        "here", "hers", "him", "his", "how", "i", "if", "in", "into",
        "is", "it", "its", "just", "may", "me", "might", "more", "most",
        "my", "of", "on", "or", "our", "ours", "please", "same", "she",
        "should", "so", "some", "such", "than", "that", "the", "their",
        "theirs", "them", "then", "there", "these", "they", "this",
        "those", "through", "to", "too", "under", "up", "very", "was",
        "we", "were", "what", "when", "where", "which", "while", "who",
        "whom", "why", "will", "with", "would", "you", "your", "yours"
    }

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        if k1 <= 0:
            raise ValueError("k1 must be positive.")
        if not 0 <= b <= 1:
            raise ValueError("b must be between 0 and 1.")
        self.k1 = k1
        self.b = b

    @classmethod
    def tokenize(cls, text: str) -> list[str]:
        """Lowercase, split hyphenated terms, and remove common stop words."""
        tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
        return [token for token in tokens if token not in cls.STOP_WORDS]

    def rank(self, query: str, documents: list[dict], top_k: int = 20) -> list[dict]:
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")
        if top_k < 1:
            raise ValueError("top_k must be at least 1.")
        if not documents:
            return []

        query_terms = set(self.tokenize(query))
        if not query_terms:
            return []

        tokenized = [self.tokenize(item.get("content", "")) for item in documents]
        valid_indices = [i for i, tokens in enumerate(tokenized) if tokens]
        if not valid_indices:
            return []

        n_docs = len(valid_indices)
        lengths = [len(tokenized[i]) for i in valid_indices]
        avg_length = sum(lengths) / n_docs
        frequencies = {}
        document_frequency = Counter()

        for i in valid_indices:
            counts = Counter(tokenized[i])
            frequencies[i] = counts
            document_frequency.update(set(counts))

        scored = []
        for i in valid_indices:
            counts = frequencies[i]
            doc_length = len(tokenized[i])
            score = 0.0

            for term in query_terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue

                df = document_frequency[term]
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                normalization = self.k1 * (
                    1.0 - self.b + self.b * doc_length / avg_length
                )
                score += idf * tf * (self.k1 + 1.0) / (tf + normalization)

            if score > 0:
                result = dict(documents[i])
                result["bm25_score"] = round(score, 6)
                scored.append(result)

        scored.sort(
            key=lambda item: (
                -item["bm25_score"],
                str(item.get("vector_id", ""))
            )
        )
        ranked = scored[:top_k]
        for rank, item in enumerate(ranked, start=1):
            item["bm25_rank"] = rank
        return ranked
