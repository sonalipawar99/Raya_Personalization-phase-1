# raya_core/local_llm.py

import os
import requests
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

OLLAMA_HOST = os.getenv(
    "OLLAMA_HOST",
    "http://localhost:11434"
).rstrip("/")

LOCAL_MODEL = os.getenv(
    "LOCAL_MODEL_NAME",
    "gemma3:4b"
)


def ask_local(prompt, max_tokens=128):
    """
    Generate a response using a locally running Ollama model.
    """
    try:
        url = f"{OLLAMA_HOST}/api/generate"

        payload = {
            "model": LOCAL_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_predict": max_tokens
            }
        }

        response = requests.post(
            url,
            json=payload,
            timeout=120
        )

        response.raise_for_status()
        data = response.json()

        # Standard Ollama /api/generate response
        answer = data.get("response")

        if isinstance(answer, str) and answer.strip():
            return answer.strip()

        # Compatibility fallback for chat-style responses
        message = data.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()

        # Compatibility fallback for OpenAI-style responses
        choices = data.get("choices", [])
        if choices and isinstance(choices[0], dict):
            choice = choices[0]

            if isinstance(choice.get("text"), str):
                return choice["text"].strip()

            message = choice.get("message", {})
            if isinstance(message, dict):
                content = message.get("content")
                if isinstance(content, str):
                    return content.strip()

        return "[local_error] Ollama returned no usable response."

    except requests.exceptions.ConnectionError:
        return (
            "[local_error] Cannot connect to Ollama. "
            "Please ensure Ollama is running."
        )

    except requests.exceptions.Timeout:
        return "[local_error] Ollama request timed out."

    except requests.exceptions.RequestException as error:
        return f"[local_error] Ollama request failed: {error}"

    except Exception as error:
        return f"[local_error] Unexpected error: {error}"
