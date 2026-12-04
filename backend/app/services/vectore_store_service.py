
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

        chunks = sorted(
            chunks,
            key=lambda chunk: chunk["chunk_index"]
        )

        chunk_indices = [
            chunk["chunk_index"] for chunk in chunks
        ]

        if len(chunk_indices) != len(set(chunk_indices)):
            raise ValueError("Duplicate chunk indexes found.")

        texts = []

        for chunk in chunks:
            content = chunk["content"]

            if not content or not content.strip():
                raise ValueError("A chunk contains empty content.")

            texts.append(content)

        embeddings = self.embedding_service.generate_embeddings(
            texts,
            batch_size=64,
            task="search_document"
        )

        if len(embeddings) != len(chunks):
            raise ValueError(
                "Embedding count does not match chunk count."
            )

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

        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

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

    # --------------------------------------------------
    # DELETE ALL VECTORS FOR A DOCUMENT
    # --------------------------------------------------

    def delete_document_vectors(
        self,
        document_id: str,
        user_id: str
    ) -> dict:

        document_id = str(document_id)
        user_id = str(user_id)

        existing = self.collection.get(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"user_id": user_id}
                ]
            }
        )

        vector_ids = existing.get("ids", [])

        if vector_ids:
            self.collection.delete(ids=vector_ids)

        return {
            "document_id": document_id,
            "user_id": user_id,
            "deleted_vectors": len(vector_ids),
            "status": "success"
        }


# Reusable service instance.
vector_store_service = VectorStoreService()
