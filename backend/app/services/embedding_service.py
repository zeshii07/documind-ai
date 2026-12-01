
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


# Load environment variables from backend/.env
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


class EmbeddingService:

    def __init__(self):
        self.model = os.getenv(
            "EMBEDDING_MODEL",
            "nomic-embed-text"
        )

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        )

        self.endpoint = f"{self.base_url}/api/embed"

        self.timeout = 120.0

    def generate_embedding(
        self,
        text: str,
        task: str = "search_document"
    ) -> list[float]:

        if not text or not text.strip():
            raise ValueError("Input text cannot be empty.")

        if task not in ("search_document", "search_query"):
            raise ValueError("Invalid embedding task.")

        # Nomic uses different prefixes for documents and questions.
        prepared_text = f"{task}: {text}"

        payload = {
            "model": self.model,
            "input": prepared_text
        }

        response = httpx.post(
            self.endpoint,
            json=payload,
            timeout=self.timeout
        )

        response.raise_for_status()

        result = response.json()
        embeddings = result["embeddings"]

        if not embeddings:
            raise ValueError("No embedding was returned.")

        return embeddings[0]

    def generate_embeddings(
        self,
        texts: list[str],
        batch_size: int = 64,
        task: str = "search_document"
    ) -> list[list[float]]:

        if batch_size <= 0:
            raise ValueError("Batch size must be positive.")

        if task not in ("search_document", "search_query"):
            raise ValueError("Invalid embedding task.")

        if not texts:
            return []

        if any(not text or not text.strip() for text in texts):
            raise ValueError("Input texts cannot contain empty strings.")

        all_embeddings = []

        for start in range(0, len(texts), batch_size):

            batch = texts[start:start + batch_size]

            prepared_batch = [
                f"{task}: {text}" for text in batch
            ]

            payload = {
                "model": self.model,
                "input": prepared_batch
            }

            response = httpx.post(
                self.endpoint,
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()

            result = response.json()
            batch_embeddings = result["embeddings"]

            if len(batch_embeddings) != len(batch):
                raise ValueError(
                    "The number of returned embeddings "
                    "does not match the number of input texts."
                )

            all_embeddings.extend(batch_embeddings)

        return all_embeddings
