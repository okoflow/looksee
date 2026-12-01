"""Model service client: catalog parsing, licensed download links, refusals."""

import json

import httpx
import pytest

from api.adapters.http.model_hub import HttpModelHub, ModelHubError

ENTRY = {
    "id": "objects365",
    "name": "Objects365",
    "description": "365 classes",
    "class_count": 365,
    "size_bytes": 200,
    "sha256": "1" * 64,
    "license": "Apache-2.0",
    "feature": "model_catalog",
}


def hub(handler, license_key="key-123"):
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    return HttpModelHub("https://models.example.test/", license_key, http)


async def test_reads_the_catalog_as_licensed_models():
    def handler(request):
        assert request.url == "https://models.example.test/v1/catalog"
        assert "authorization" not in request.headers
        return httpx.Response(200, json={"models": [{**ENTRY, "added_in": "2026-12"}]})

    [model] = await hub(handler).catalog()

    assert model.id == "objects365"
    assert model.feature == "model_catalog"
    assert model.url == ""


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503),
        httpx.Response(200, json={"models": [{**ENTRY, "id": "../etc"}]}),
        httpx.Response(200, json={"models": [{**ENTRY, "feature": ""}]}),
        httpx.Response(200, content=b"not json"),
    ],
)
async def test_bad_catalog_is_an_error(response):
    with pytest.raises(ModelHubError):
        await hub(lambda _request: response).catalog()


async def test_download_link_is_requested_with_the_license_key():
    def handler(request):
        assert request.method == "POST"
        assert request.url == "https://models.example.test/v1/models/objects365/download"
        assert request.headers["authorization"] == "Bearer key-123"
        return httpx.Response(200, json={"url": "https://bucket.example.test/objects365.tar.gz?sig=abc"})

    url = await hub(handler).download_url("objects365")

    assert url == "https://bucket.example.test/objects365.tar.gz?sig=abc"


@pytest.mark.parametrize("status", [401, 403])
async def test_refused_license_key_says_so(status):
    with pytest.raises(ModelHubError, match="did not accept the license key"):
        await hub(lambda _request: httpx.Response(status)).download_url("objects365")


async def test_download_without_a_license_key_never_calls_the_service():
    def handler(request):
        raise AssertionError("no request expected")

    with pytest.raises(ModelHubError, match="no license key"):
        await hub(handler, license_key=None).download_url("objects365")


async def test_error_messages_never_carry_the_license_key():
    def handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(ModelHubError) as error:
        await hub(handler).download_url("objects365")

    assert "key-123" not in str(error.value)


async def test_answer_without_a_link_is_an_error():
    response = httpx.Response(200, content=json.dumps({"link": "x"}).encode())

    with pytest.raises(ModelHubError, match="no download link"):
        await hub(lambda _request: response).download_url("objects365")
