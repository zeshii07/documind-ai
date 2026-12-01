
from app.database.chroma import chroma_db
from app.services.embedding_service import EmbeddingService


class VectorStoreService:

    def __init__(self):
        self.collection = chroma_db.get_collection()
        self.embedding_service = EmbeddingService()

    def index_chunks(
        self,
        chunks: list[dict],
        document_id: str,
        user_id: str
    ) -> dict:

        if not chunks:
            raise ValueError("No chunks provided for indexing.")

        document_id = str(document_id)
        user_id = str(user_id)

        # Sort chunks by their original index.
        chunks = sorted(
            chunks,
            key=lambda chunk: chunk["chunk_index"]
        )

        # Check for duplicate chunk indexes.
        chunk_indices = [
            chunk["chunk_index"] for chunk in chunks
        ]

        if len(chunk_indices) != len(set(chunk_indices)):
            raise ValueError("Duplicate chunk indexes found.")

        # Extract and validate chunk text.
        texts = []

        for chunk in chunks:

            content = chunk["content"]

            if not content or not content.strip():
                raise ValueError("A chunk contains empty content.")

            texts.append(content)

        # Step 1: Generate embeddings using Ollama.
        embeddings = self.embedding_service.generate_embeddings(
            texts,
            batch_size=64,
            task="search_document"
        )

        if len(embeddings) != len(chunks):
            raise ValueError(
                "Embedding count does not match chunk count."
            )

        # Step 2: Generate deterministic IDs and metadata.
        ids = []
        metadatas = []

        for chunk in chunks:

            chunk_index = int(chunk["chunk_index"])

            vector_id = (
                f"user_{user_id}_"
                f"doc_{document_id}_"
                f"chunk_{chunk_index}"
            )

            ids.append(vector_id)

            metadata = {
                "document_id": document_id,
                "user_id": user_id,
                "chunk_index": chunk_index
            }

            page_number = chunk.get("page_number")

            if page_number is not None:
                metadata["page_number"] = int(page_number)

            metadatas.append(metadata)

        # Step 3: Find existing vectors for this document.
        # IMPORTANT: Multiple conditions require $and.
        existing = self.collection.get(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"user_id": user_id}
                ]
            }
        )

        existing_ids = set(existing["ids"])
        new_ids = set(ids)

        # Step 4: Insert or update vectors.
        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

        # Step 5: Delete old chunks that no longer exist.
        obsolete_ids = list(existing_ids - new_ids)

        if obsolete_ids:
            self.collection.delete(ids=obsolete_ids)

        return {
            "document_id": document_id,
            "user_id": user_id,
            "indexed_chunks": len(ids),
            "removed_obsolete_chunks": len(obsolete_ids),
            "status": "success"
        }


# Create reusable service instance.
vector_store_service = VectorStoreService()
