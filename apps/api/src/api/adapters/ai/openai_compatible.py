"""Ask an OpenAI-compatible chat completions server (OpenAI, Ollama, vLLM) about one frame."""

from __future__ import annotations

import base64
import logging
from typing import TYPE_CHECKING, Any

import httpx

from api.adapters.http.client import client
from api.adapters.persistence.credentials import read_credential_payload
from api.application.ai_checks import AiCheckError
from api.domain.credentials import OpenAiCompatiblePayload

if TYPE_CHECKING:
    from api.domain.workflow import AiCheckData

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You check frames from a security camera. Answer the user's question about the image with yes or no. "
    'Reply with JSON only: {"answer": "yes" or "no", "description": "one short sentence about what you see"}.'
)
MAX_REPLY_TOKENS = 200


class OpenAiCompatibleVision:
    def __init__(self, timeout_seconds: float) -> None:
        self._timeout_seconds = timeout_seconds

    async def ask(self, check: AiCheckData, jpeg: bytes) -> str:
        credential = await read_credential_payload(check.credential_id, OpenAiCompatiblePayload)
        if credential is None:
            raise AiCheckError("the model connection is unavailable")

        url = f"{str(credential.base_url).rstrip('/')}/chat/completions"
        headers = {} if credential.api_key is None else {"Authorization": f"Bearer {credential.api_key}"}

        try:
            response = await client.post(
                url,
                json=chat_request(check, jpeg),
                headers=headers,
                timeout=self._timeout_seconds,
            )
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPStatusError as exc:
            raise AiCheckError(f"the model server answered HTTP {exc.response.status_code}") from None
        except httpx.HTTPError as exc:
            # The request URL can carry secrets in its query, so only the error class is logged.
            raise AiCheckError(f"the model server is unreachable ({type(exc).__name__})") from None
        except ValueError:
            raise AiCheckError("the model server did not return JSON") from None

        return reply_text(body)


def chat_request(check: AiCheckData, jpeg: bytes) -> dict[str, Any]:
    image_url = f"data:image/jpeg;base64,{base64.b64encode(jpeg).decode('ascii')}"

    return {
        "model": check.model.strip(),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": check.question.strip()},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            },
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0,
        "max_tokens": MAX_REPLY_TOKENS,
    }


def reply_text(body: Any) -> str:
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise AiCheckError("the model server returned no message") from None

    if not isinstance(content, str):
        raise AiCheckError("the model server returned no message")

    return content
