from app.database.chroma import chroma_db
from app.services.embedding_service import EmbeddingService
from app.services.bm25_service import BM25Service


class RetrievalService:
    DEFAULT_MIN_SIMILARITY = 0.60
    DEFAULT_RRF_K = 60
    MAX_CANDIDATES = 100

    def __init__(self):
        self.collection = chroma_db.get_collection()
        self.embedding_service = EmbeddingService()
        self.bm25_service = BM25Service()

    @staticmethod
    def _build_where_filter(user_id: str, document_id: str | None = None) -> dict:
        if document_id is None:
            return {"user_id": str(user_id)}
        return {
            "$and": [
                {"user_id": str(user_id)},
                {"document_id": str(document_id)}
            ]
        }

    @staticmethod
    def _validate_search(query: str, user_id: str, top_k: int, min_similarity: float):
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")
        if not user_id:
            raise ValueError("User ID is required.")
        if not 1 <= top_k <= 20:
            raise ValueError("top_k must be between 1 and 20.")
        if not -1 <= min_similarity <= 1:
            raise ValueError("min_similarity must be between -1 and 1.")

    def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        document_id: str | None = None,
        min_similarity: float = DEFAULT_MIN_SIMILARITY
    ) -> dict:
        """Original dense-only semantic search, retained as an evaluation baseline."""
        self._validate_search(query, user_id, top_k, min_similarity)

        if self.collection.count() == 0:
            return {
                "query": query, "candidate_count": 0, "total_results": 0,
                "min_similarity": min_similarity, "results": []
            }

        query_embedding = self.embedding_service.generate_embedding(
            query, task="search_query"
        )
        where_filter = self._build_where_filter(user_id, document_id)

        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"]
        )

        ids = result["ids"][0] if result.get("ids") else []
        documents = result["documents"][0] if result.get("documents") else []
        metadatas = result["metadatas"][0] if result.get("metadatas") else []
        distances = result["distances"][0] if result.get("distances") else []

        chunks = []
        for vector_id, content, metadata, distance in zip(ids, documents, metadatas, distances):
            similarity = 1 - distance
            if similarity >= min_similarity:
                chunks.append({
                    "vector_id": vector_id,
                    "content": content,
                    "metadata": metadata or {},
                    "distance": round(distance, 4),
                    "similarity": round(similarity, 4),
                    "retrieval_methods": ["semantic"]
                })

        return {
            "query": query,
            "candidate_count": len(ids),
            "total_results": len(chunks),
            "min_similarity": min_similarity,
            "results": chunks
        }

    def hybrid_search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        document_id: str | None = None,
        min_similarity: float = DEFAULT_MIN_SIMILARITY,
        rrf_k: int = DEFAULT_RRF_K
    ) -> dict:
        """Fuse dense ChromaDB results and BM25 results using RRF."""
        self._validate_search(query, user_id, top_k, min_similarity)
        if rrf_k < 1:
            raise ValueError("rrf_k must be at least 1.")

        where_filter = self._build_where_filter(user_id, document_id)

        # ChromaDB is the source of truth for lexical corpus content too.
        # Fetching by user/document filter preserves tenant isolation.
        corpus_result = self.collection.get(
            where=where_filter,
            include=["documents", "metadatas"]
        )
        ids = corpus_result.get("ids") or []
        documents = corpus_result.get("documents") or []
        metadatas = corpus_result.get("metadatas") or []

        corpus = [
            {"vector_id": vector_id, "content": content or "", "metadata": metadata or {}}
            for vector_id, content, metadata in zip(ids, documents, metadatas)
        ]

        if not corpus:
            return {
                "query": query, "candidate_count": 0,
                "semantic_candidates": 0, "keyword_candidates": 0,
                "total_results": 0, "min_similarity": min_similarity,
                "rrf_k": rrf_k, "results": []
            }

        candidate_k = min(max(top_k * 4, 20), self.MAX_CANDIDATES, len(corpus))

        # 1. Dense semantic retrieval.
        query_embedding = self.embedding_service.generate_embedding(
            query, task="search_query"
        )
        dense_result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=candidate_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"]
        )

        dense_ids = dense_result["ids"][0] if dense_result.get("ids") else []
        dense_docs = dense_result["documents"][0] if dense_result.get("documents") else []
        dense_meta = dense_result["metadatas"][0] if dense_result.get("metadatas") else []
        dense_distances = dense_result["distances"][0] if dense_result.get("distances") else []

        semantic_candidates = []
        for vector_id, content, metadata, distance in zip(
            dense_ids, dense_docs, dense_meta, dense_distances
        ):
            similarity = 1 - distance
            if similarity >= min_similarity:
                semantic_candidates.append({
                    "vector_id": vector_id,
                    "content": content or "",
                    "metadata": metadata or {},
                    "distance": round(distance, 4),
                    "similarity": round(similarity, 4)
                })

        # 2. BM25 keyword retrieval over the same scoped chunk corpus.
        keyword_candidates = self.bm25_service.rank(
            query=query, documents=corpus, top_k=candidate_k
        )

        # 3. Reciprocal Rank Fusion. RRF combines ranks, not incomparable
        # raw cosine and BM25 scores.
        fused = {}

        for rank, chunk in enumerate(semantic_candidates, start=1):
            vector_id = chunk["vector_id"]
            fused[vector_id] = {
                **chunk,
                "semantic_rank": rank,
                "bm25_rank": None,
                "bm25_score": None,
                "rrf_score": 1.0 / (rrf_k + rank),
                "retrieval_methods": ["semantic"]
            }

        for rank, chunk in enumerate(keyword_candidates, start=1):
            vector_id = chunk["vector_id"]
            contribution = 1.0 / (rrf_k + rank)

            if vector_id in fused:
                fused[vector_id]["rrf_score"] += contribution
                fused[vector_id]["bm25_rank"] = rank
                fused[vector_id]["bm25_score"] = chunk["bm25_score"]
                fused[vector_id]["retrieval_methods"].append("bm25")
            else:
                fused[vector_id] = {
                    "vector_id": vector_id,
                    "content": chunk["content"],
                    "metadata": chunk.get("metadata") or {},
                    "distance": None,
                    # None means no dense result; it is not a 0% similarity.
                    "similarity": None,
                    "semantic_rank": None,
                    "bm25_rank": rank,
                    "bm25_score": chunk["bm25_score"],
                    "rrf_score": contribution,
                    "retrieval_methods": ["bm25"]
                }

        ranked = sorted(
            fused.values(),
            key=lambda item: (
                -item["rrf_score"],
                item["semantic_rank"] or float("inf"),
                item["bm25_rank"] or float("inf"),
                item["vector_id"]
            )
        )

        results = []
        for item in ranked[:top_k]:
            result_item = dict(item)
            result_item["rrf_score"] = round(result_item["rrf_score"], 8)
            results.append(result_item)

        return {
            "query": query,
            "candidate_count": len(corpus),
            "semantic_candidates": len(semantic_candidates),
            "keyword_candidates": len(keyword_candidates),
            "total_results": len(results),
            "min_similarity": min_similarity,
            "rrf_k": rrf_k,
            "results": results
        }

    def get_document_chunks(self, document_id: str, user_id: str) -> list[dict]:
        """Return every indexed chunk for one document owned by this user."""
        if not document_id:
            raise ValueError("Document ID is required.")
        if not user_id:
            raise ValueError("User ID is required.")

        result = self.collection.get(
            where={
                "$and": [
                    {"user_id": str(user_id)},
                    {"document_id": str(document_id)}
                ]
            },
            include=["documents", "metadatas"]
        )

        ids = result.get("ids") or []
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []

        chunks = [
            {
                "vector_id": vector_id,
                "content": content or "",
                "metadata": metadata or {}
            }
            for vector_id, content, metadata in zip(ids, documents, metadatas)
        ]

        chunks.sort(
            key=lambda item: (
                item["metadata"].get("chunk_index", 0),
                item["metadata"].get("page_number") or 0,
                item["vector_id"]
            )
        )
        return chunks


retrieval_service = RetrievalService()
