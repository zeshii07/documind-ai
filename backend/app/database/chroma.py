
from pathlib import Path

import chromadb


# Resolve the backend directory.
BASE_DIR = Path(__file__).resolve().parents[2]

# Store ChromaDB data persistently.
CHROMA_PATH = BASE_DIR / "chroma_data"


class ChromaDatabase:

    def __init__(self):

        # PersistentClient saves data to disk.
        self.client = chromadb.PersistentClient(
            path=str(CHROMA_PATH)
        )

        # Create or retrieve our collection.
        self.collection = self.client.get_or_create_collection(
            name="document_chunks",
            metadata={
                "hnsw:space": "cosine"
            }
        )

    def get_collection(self):
        return self.collection


# Create one reusable database instance.
chroma_db = ChromaDatabase()
