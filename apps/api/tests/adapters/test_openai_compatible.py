"""OpenAI-compatible vision adapter against a mocked chat completions server."""

import base64
import json
from types import SimpleNamespace

import httpx
import pytest

import api.adapters.ai.openai_compatible as vision
from api.application.ai_checks import AiCheckError
from api.domain.credentials import OpenAiCompatiblePayload
from api.domain.workflow import AiCheckData

CREDENTIAL_ID = "5f1c6d4a-2d7e-4c1a-9b1e-3c2f1a0b9d8e"
CHECK = AiCheckData(credential_id=CREDENTIAL_ID, model=" llava ", question=" Is the door open? ")
JPEG = b"\xff\xd8jpeg"


@pytest.fixture
def credential(monkeypatch):
    holder = {"payload": OpenAiCompatiblePayload(base_url="http://ollama.local:11434/v1/")}

    async def read(credential_id, payload_type):
        assert (credential_id, payload_type) == (CREDENTIAL_ID, OpenAiCompatiblePayload)

        return holder["payload"]

    monkeypatch.setattr(vision, "read_credential_payload", read)

    return holder


@pytest.fixture
async def server(monkeypatch):
    requests = []
    responder = {"status": 200, "body": {"choices": [{"message": {"content": '{"answer": "yes"}'}}]}}

    def handler(request):
        requests.append(request)
        if isinstance(responder["body"], Exception):
            raise responder["body"]

        return httpx.Response(responder["status"], json=responder["body"])

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(vision, "client", client)

    yield SimpleNamespace(requests=requests, responder=responder)

    await client.aclose()


async def test_frame_and_question_go_to_the_chat_completions_endpoint(credential, server):
    reply = await vision.OpenAiCompatibleVision(timeout_seconds=5).ask(CHECK, JPEG)

    request = server.requests[0]
    body = json.loads(request.content)
    user_content = body["messages"][1]["content"]

    assert reply == '{"answer": "yes"}'
    assert str(request.url) == "http://ollama.local:11434/v1/chat/completions"
    assert "authorization" not in request.headers
    assert body["model"] == "llava"
    assert body["response_format"] == {"type": "json_object"}
    assert user_content[0] == {"type": "text", "text": "Is the door open?"}
    assert user_content[1]["image_url"]["url"] == f"data:image/jpeg;base64,{base64.b64encode(JPEG).decode()}"


async def test_api_key_is_sent_as_a_bearer_token(credential, server):
    credential["payload"] = OpenAiCompatiblePayload(base_url="https://api.openai.com/v1", api_key="sk-test")

    await vision.OpenAiCompatibleVision(timeout_seconds=5).ask(CHECK, JPEG)

    assert server.requests[0].headers["authorization"] == "Bearer sk-test"


async def test_missing_connection_is_a_check_error(credential, server):
    credential["payload"] = None

    with pytest.raises(AiCheckError, match="connection is unavailable"):
        await vision.OpenAiCompatibleVision(timeout_seconds=5).ask(CHECK, JPEG)

    assert server.requests == []


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [
        (500, {"error": "boom"}, "HTTP 500"),
        (200, {"choices": []}, "returned no message"),
        (200, {"choices": [{"message": {"content": None}}]}, "returned no message"),
        (200, httpx.ConnectError("refused"), r"unreachable \(ConnectError\)"),
    ],
)
async def test_server_failures_become_check_errors(credential, server, status, body, message):
    server.responder.update(status=status, body=body)

    with pytest.raises(AiCheckError, match=message):
        await vision.OpenAiCompatibleVision(timeout_seconds=5).ask(CHECK, JPEG)


async def test_api_key_never_appears_in_errors(credential, server):
    credential["payload"] = OpenAiCompatiblePayload(base_url="https://api.openai.com/v1", api_key="sk-hunter2")
    server.responder.update(status=401, body={"error": "bad key sk-hunter2"})

    with pytest.raises(AiCheckError) as excinfo:
        await vision.OpenAiCompatibleVision(timeout_seconds=5).ask(CHECK, JPEG)

    assert "hunter2" not in str(excinfo.value)
