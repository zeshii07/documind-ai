
import os
import time
import logging
import httpx

from pathlib import Path
from dotenv import load_dotenv


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger(__name__)


class LLMService:

    def __init__(self):

        self.model = os.getenv(
            "LLM_MODEL",
            "qwen2.5:3b"
        )

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        ).rstrip("/")

        self.endpoint = f"{self.base_url}/api/chat"

        self.timeout = float(
            os.getenv("OLLAMA_TIMEOUT_SECONDS", "180")
        )

        self.keep_alive = os.getenv(
            "OLLAMA_KEEP_ALIVE",
            "30m"
        )

        # Reuse one HTTP client instead of creating
        # a new connection for every LLM request.
        self.client = httpx.Client(
            timeout=httpx.Timeout(
                self.timeout,
                connect=10.0,
                write=30.0,
                pool=10.0
            )
        )

        logger.info(
            "LLM service initialized | Model: %s | Keep alive: %s",
            self.model,
            self.keep_alive
        )

    # --------------------------------------------------
    # Generate response
    # --------------------------------------------------

    def generate_response(
        self,
        prompt: str,
        system_prompt: str = (
            "You are a helpful AI assistant. "
            "Provide accurate, clear and useful answers."
        ),
        temperature: float = 0.2,
        max_tokens: int = 1000
    ) -> str:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if not system_prompt or not system_prompt.strip():
            raise ValueError("System prompt cannot be empty.")

        if not 0 <= temperature <= 2:
            raise ValueError(
                "Temperature must be between 0 and 2."
            )

        if max_tokens <= 0:
            raise ValueError(
                "max_tokens must be positive."
            )

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }

        start_time = time.perf_counter()

        try:

            response = self.client.post(
                self.endpoint,
                json=payload
            )

            response.raise_for_status()

        except httpx.TimeoutException as error:

            elapsed = time.perf_counter() - start_time

            logger.error(
                "Ollama timeout | Model: %s | Elapsed: %.2fs",
                self.model,
                elapsed
            )

            raise RuntimeError(
                "Ollama generation timed out."
            ) from error

        except httpx.HTTPStatusError as error:

            logger.error(
                "Ollama HTTP error: %s",
                error.response.status_code
            )

            raise RuntimeError(
                f"Ollama returned HTTP "
                f"{error.response.status_code}: "
                f"{error.response.text}"
            ) from error

        except httpx.RequestError as error:

            logger.exception("Ollama connection error")

            raise RuntimeError(
                "Could not connect to Ollama. "
                "Make sure the Ollama service is running."
            ) from error

        elapsed = time.perf_counter() - start_time

        # --------------------------------------------------
        # Parse response
        # --------------------------------------------------

        try:
            result = response.json()

        except ValueError as error:

            raise RuntimeError(
                "Ollama returned an invalid JSON response."
            ) from error

        answer = (
            result.get("message", {})
            .get("content", "")
        )

        if not isinstance(answer, str) or not answer.strip():

            raise RuntimeError(
                "Ollama returned an empty response."
            )

        # --------------------------------------------------
        # Performance metrics
        # --------------------------------------------------

        def duration_seconds(key):

            value = result.get(key)

            if isinstance(value, (int, float)):
                return value / 1_000_000_000

            return 0.0

        total_duration = duration_seconds(
            "total_duration"
        )

        load_duration = duration_seconds(
            "load_duration"
        )

        prompt_duration = duration_seconds(
            "prompt_eval_duration"
        )

        generation_duration = duration_seconds(
            "eval_duration"
        )

        prompt_tokens = result.get(
            "prompt_eval_count", 0
        )

        generated_tokens = result.get(
            "eval_count", 0
        )

        logger.info(
            (
                "OLLAMA PERFORMANCE | "
                "Model: %s | "
                "Request: %.2fs | "
                "Ollama total: %.2fs | "
                "Load: %.2fs | "
                "Prompt: %.2fs | "
                "Generation: %.2fs | "
                "Prompt tokens: %s | "
                "Generated tokens: %s"
            ),
            self.model,
            elapsed,
            total_duration,
            load_duration,
            prompt_duration,
            generation_duration,
            prompt_tokens,
            generated_tokens
        )

        return answer.strip()

    # --------------------------------------------------
    # Close HTTP client
    # --------------------------------------------------

    def close(self):

        self.client.close()


llm_service = LLMService()
