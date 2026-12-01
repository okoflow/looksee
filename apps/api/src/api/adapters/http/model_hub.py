"""Client for the Looksee model service that serves licensed model bundles.

The service publishes a catalog at `GET /v1/catalog` and hands a licensed
deployment a short-lived archive link at `POST /v1/models/{id}/download`,
authorised with the license key as a bearer token. The key is sent only with
that request and never logged.
"""

from __future__ import annotations

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, ValidationError

from api.application.model_library import AvailableModel
from shared import ModelId

_TIMEOUT = httpx.Timeout(5.0)
_REFUSED_STATUSES = {401, 403}


class ModelHubError(Exception):
    """The model service refused the request or answered with something unexpected."""


class _CatalogEntry(BaseModel):
    # The service may describe a model with more fields than this version reads.
    model_config = ConfigDict(extra="ignore")

    id: ModelId
    name: str = Field(min_length=1, max_length=128)
    description: str
    class_count: int = Field(ge=0)
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    license: str
    feature: str = Field(min_length=1)

    def to_model(self) -> AvailableModel:
        return AvailableModel(
            id=self.id,
            name=self.name,
            description=self.description,
            class_count=self.class_count,
            size_bytes=self.size_bytes,
            url="",
            sha256=self.sha256,
            license=self.license,
            feature=self.feature,
        )


class _Catalog(BaseModel):
    model_config = ConfigDict(extra="ignore")

    models: list[_CatalogEntry]


class _DownloadLink(BaseModel):
    model_config = ConfigDict(extra="ignore")

    url: HttpUrl


class HttpModelHub:
    def __init__(self, base_url: str, license_key: str | None, http: httpx.AsyncClient) -> None:
        self._base_url = base_url.rstrip("/")
        self._license_key = license_key
        self._http = http

    async def catalog(self) -> list[AvailableModel]:
        try:
            response = await self._http.get(f"{self._base_url}/v1/catalog", timeout=_TIMEOUT)
            response.raise_for_status()
            catalog = _Catalog.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as exc:
            raise ModelHubError(f"model catalog is unavailable: {exc}") from exc

        return [entry.to_model() for entry in catalog.models]

    async def download_url(self, model_id: str) -> str:
        if self._license_key is None:
            raise ModelHubError("no license key is configured")

        try:
            response = await self._http.post(
                f"{self._base_url}/v1/models/{model_id}/download",
                headers={"Authorization": f"Bearer {self._license_key}"},
                timeout=_TIMEOUT,
            )
        except httpx.HTTPError as exc:
            raise ModelHubError(f"model service is unreachable: {exc}") from exc

        if response.status_code in _REFUSED_STATUSES:
            raise ModelHubError("the model service did not accept the license key")

        if response.is_error:
            raise ModelHubError(f"the model service answered {response.status_code}")

        try:
            link = _DownloadLink.model_validate_json(response.content)
        except ValidationError as exc:
            raise ModelHubError("the model service sent no download link") from exc

        return str(link.url)
