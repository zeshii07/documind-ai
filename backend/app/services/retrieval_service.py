
from app.database.chroma import chroma_db
from app.services.embedding_service import EmbeddingService


class RetrievalService:

    def __init__(self):
        self.collection = chroma_db.get_collection()
        self.embedding_service = EmbeddingService()

    def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        document_id: str | None = None
    ) -> dict:

        # 1. Validate the search request.
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if not user_id:
            raise ValueError("User ID is required.")

        if top_k < 1 or top_k > 20:
            raise ValueError("top_k must be between 1 and 20.")

        user_id = str(user_id)

        # 2. Convert the user's question into an embedding.
        query_embedding = self.embedding_service.generate_embedding(
            query,
            task="search_query"
        )

        # 3. Restrict results to this user's documents.
        if document_id is not None:
            where_filter = {
                "$and": [
                    {"user_id": user_id},
                    {"document_id": str(document_id)}
                ]
            }
        else:
            where_filter = {"user_id": user_id}

        # 4. Search ChromaDB for the closest vectors.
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

        # 5. Convert ChromaDB results into a clean response.
        retrieved_chunks = []

        ids = results["ids"][0]

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        for vector_id, content, metadata, distance in zip(
            ids,
            documents,
            metadatas,
            distances
        ):

            similarity = 1 - distance

            retrieved_chunks.append({
                "vector_id": vector_id,
                "content": content,
                "metadata": metadata,
                "distance": round(distance, 4),
                "similarity": round(similarity, 4)
            })

        return {
            "query": query,
            "total_results": len(retrieved_chunks),
            "results": retrieved_chunks
        }


retrieval_service = RetrievalService()
