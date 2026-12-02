
import os
import httpx

from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


class LLMService:

    def __init__(self):

        self.model = os.getenv(
            "LLM_MODEL",
            "qwen2.5:3b"
        )

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        )

        self.endpoint = f"{self.base_url}/api/chat"

        self.timeout = 180.0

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

        # Validate inputs
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if not system_prompt or not system_prompt.strip():
            raise ValueError("System prompt cannot be empty.")

        if not 0 <= temperature <= 2:
            raise ValueError("Temperature must be between 0 and 2.")

        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive.")

        # Prepare request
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
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }

        # Send request to Ollama
        try:
            response = httpx.post(
                self.endpoint,
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()

        except httpx.TimeoutException as error:
            raise RuntimeError(
                "Ollama generation timed out."
            ) from error

        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Ollama returned HTTP {error.response.status_code}: "
                f"{error.response.text}"
            ) from error

        except httpx.RequestError as error:
            raise RuntimeError(
                "Could not connect to Ollama. "
                "Make sure the Ollama service is running."
            ) from error

        # Extract generated content
        result = response.json()

        answer = (
            result.get("message", {})
            .get("content", "")
        )

        if not answer.strip():
            raise RuntimeError(
                "Ollama returned an empty response."
            )

        return answer.strip()


llm_service = LLMService()

import os
import httpx

from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


class LLMService:

    def __init__(self):

        self.model = os.getenv(
            "LLM_MODEL",
            "qwen2.5:3b"
        )

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        )

        self.endpoint = f"{self.base_url}/api/chat"

        self.timeout = 180.0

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

        # Validate inputs
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if not system_prompt or not system_prompt.strip():
            raise ValueError("System prompt cannot be empty.")

        if not 0 <= temperature <= 2:
            raise ValueError("Temperature must be between 0 and 2.")

        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive.")

        # Prepare request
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
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens
            }
        }

        # Send request to Ollama
        try:
            response = httpx.post(
                self.endpoint,
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()

        except httpx.TimeoutException as error:
            raise RuntimeError(
                "Ollama generation timed out."
            ) from error

        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Ollama returned HTTP {error.response.status_code}: "
                f"{error.response.text}"
            ) from error

        except httpx.RequestError as error:
            raise RuntimeError(
                "Could not connect to Ollama. "
                "Make sure the Ollama service is running."
            ) from error

        # Extract generated content
        result = response.json()

        answer = (
            result.get("message", {})
            .get("content", "")
        )

        if not answer.strip():
            raise RuntimeError(
                "Ollama returned an empty response."
            )

        return answer.strip()


llm_service = LLMService()
