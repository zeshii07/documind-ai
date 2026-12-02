
from app.database.chroma import chroma_db
from app.services.embedding_service import EmbeddingService


class RetrievalService:

    # Initial threshold. We will calibrate this using more test questions.
    DEFAULT_MIN_SIMILARITY = 0.60

    def __init__(self):
        self.collection = chroma_db.get_collection()
        self.embedding_service = EmbeddingService()

    def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        document_id: str | None = None,
        min_similarity: float = DEFAULT_MIN_SIMILARITY
    ) -> dict:

        # 1. Validate the search request.

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if not user_id:
            raise ValueError("User ID is required.")

        if not 1 <= top_k <= 20:
            raise ValueError("top_k must be between 1 and 20.")

        if not -1 <= min_similarity <= 1:
            raise ValueError(
                "min_similarity must be between -1 and 1."
            )

        user_id = str(user_id)

        # 2. Check whether the vector database contains data.

        collection_count = self.collection.count()

        if collection_count == 0:
            return {
                "query": query,
                "candidate_count": 0,
                "total_results": 0,
                "min_similarity": min_similarity,
                "results": []
            }

        # 3. Convert the user's question into an embedding.

        query_embedding = self.embedding_service.generate_embedding(
            query,
            task="search_query"
        )

        # 4. Restrict results to this user's documents.

        if document_id is not None:
            where_filter = {
                "$and": [
                    {"user_id": user_id},
                    {"document_id": str(document_id)}
                ]
            }
        else:
            where_filter = {"user_id": user_id}

        # 5. Search ChromaDB for the closest vectors.

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        # 6. Filter results using the similarity threshold.

        retrieved_chunks = []

        ids = results["ids"][0]
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        candidate_count = len(ids)

        for vector_id, content, metadata, distance in zip(
            ids,
            documents,
            metadatas,
            distances
        ):

            similarity = 1 - distance

            if similarity < min_similarity:
                continue

            retrieved_chunks.append({
                "vector_id": vector_id,
                "content": content,
                "metadata": metadata,
                "distance": round(distance, 4),
                "similarity": round(similarity, 4)
            })

        # 7. Return only relevant chunks.

        return {
            "query": query,
            "candidate_count": candidate_count,
            "total_results": len(retrieved_chunks),
            "min_similarity": min_similarity,
            "results": retrieved_chunks
        }


retrieval_service = RetrievalService()
