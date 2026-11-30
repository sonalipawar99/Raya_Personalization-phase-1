# raya_core/local_model.py

import os
import requests
from dotenv import load_dotenv, find_dotenv

# Load environment variables
load_dotenv(find_dotenv())

# Ollama configuration
OLLAMA_HOST = os.getenv(
    "OLLAMA_HOST",
    "http://localhost:11434"
).rstrip("/")

LOCAL_MODEL_NAME = os.getenv(
    "LOCAL_MODEL_NAME",
    "gemma3:4b"
)

LOCAL_API_URL = f"{OLLAMA_HOST}/api/generate"


def ask_local(prompt: str, timeout: int = 120) -> str:
    """
    Send a prompt to the local Ollama model.
    Returns the generated text or a readable error message.
    """

    # Validate input
    if not isinstance(prompt, str) or not prompt.strip():
        return "[local_error] Empty or invalid prompt."

    # Ollama generate API payload
    payload = {
        "model": LOCAL_MODEL_NAME,
        "prompt": prompt.strip(),
        "stream": False,
        "options": {
            "num_predict": 512,
            "temperature": 0.2
        }
    }

    try:
        response = requests.post(
            LOCAL_API_URL,
            json=payload,
            timeout=timeout
        )

        response.raise_for_status()
        data = response.json()

        # Standard Ollama /api/generate response
        answer = data.get("response")

        if isinstance(answer, str) and answer.strip():
            return answer.strip()

        # Fallback for chat-style responses
        message = data.get("message")

        if isinstance(message, dict):
            content = message.get("content")

            if isinstance(content, str) and content.strip():
                return content.strip()

        return "[local_error] Ollama returned an empty response."

    except requests.exceptions.Timeout:
        return "[local_error] Ollama request timed out."

    except requests.exceptions.ConnectionError:
        return (
            "[local_error] Cannot connect to Ollama. "
            "Check whether Ollama is running."
        )

    except requests.exceptions.HTTPError as error:
        status = (
            error.response.status_code
            if error.response is not None
            else "unknown"
        )

        details = (
            error.response.text[:500]
            if error.response is not None
            else str(error)
        )

        return (
            f"[local_error] HTTP {status} from Ollama: "
            f"{details}"
        )

    except ValueError:
        return "[local_error] Ollama returned invalid JSON."

    except requests.exceptions.RequestException as error:
        return f"[local_error] Ollama request failed: {error}"

    except Exception as error:
        return f"[local_error] Unexpected error: {error}"
