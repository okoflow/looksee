"""Downloadable model bundles: what can be installed, install progress, and removal.

Installs run as background tasks inside the single API process, so their
progress lives in memory; a restart drops an unfinished download and the
installer cleans up its work directory on the next attempt.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

from api.application.errors import (
    PermissionDeniedError,
    ResourceConflictError,
    ResourceNotFoundError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from api.application.auth import Account

logger = logging.getLogger(__name__)

type Progress = Callable[[int], None]


@dataclass(frozen=True, slots=True)
class AvailableModel:
    """A model bundle published as a tar.gz archive with a pinned checksum."""

    id: str
    name: str
    description: str
    class_count: int
    size_bytes: int
    url: str
    sha256: str
    license: str


class InstallState(StrEnum):
    AVAILABLE = "available"
    DOWNLOADING = "downloading"
    INSTALLED = "installed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ModelListing:
    model: AvailableModel
    state: InstallState
    downloaded_bytes: int = 0
    error: str | None = None


class ModelInstaller(Protocol):
    def is_installed(self, model_id: str) -> bool: ...

    def install(self, model: AvailableModel, progress: Progress) -> None:
        """Download, verify and move the bundle into place; blocking."""
        ...

    def remove(self, model_id: str) -> None: ...


class ModelUsage(Protocol):
    async def workflows_using(self, model_id: str) -> list[str]: ...


@dataclass(slots=True)
class _Job:
    downloaded_bytes: int = 0
    error: str | None = None
    task: asyncio.Task[None] | None = None


class ModelLibrary:
    def __init__(
        self,
        available: Sequence[AvailableModel],
        installer: ModelInstaller,
        on_change: Callable[[str], None],
    ) -> None:
        self._available = {model.id: model for model in available}
        self._installer = installer
        self._on_change = on_change
        self._jobs: dict[str, _Job] = {}
        self._removing: set[str] = set()

    def list(self) -> list[ModelListing]:
        return [self._listing(model) for model in self._available.values()]

    def start_install(self, model_id: str, actor: Account) -> ModelListing:
        _require_owner(actor)
        model = self._model(model_id)
        self._require_not_removing(model_id)

        listing = self._listing(model)
        if listing.state is InstallState.INSTALLED:
            raise ResourceConflictError("model is already installed")

        if listing.state is InstallState.DOWNLOADING:
            return listing

        job = _Job()
        self._jobs[model_id] = job
        job.task = asyncio.create_task(self._install(model, job), name=f"install-{model_id}")

        return ModelListing(model, InstallState.DOWNLOADING)

    async def remove(self, model_id: str, actor: Account, usage: ModelUsage) -> None:
        _require_owner(actor)
        self._require_not_removing(model_id)

        state = self._listing_state(model_id)
        if state is InstallState.DOWNLOADING:
            raise ResourceConflictError("model is still downloading")

        if state is not InstallState.INSTALLED:
            raise ResourceNotFoundError("model is not installed")

        self._removing.add(model_id)
        try:
            workflows = await usage.workflows_using(model_id)
            if workflows:
                names = ", ".join(sorted(workflows))
                raise ResourceConflictError(f"model is used by workflows: {names}")

            removal = asyncio.create_task(self._remove_bundle(model_id))
            try:
                await asyncio.shield(removal)
            except asyncio.CancelledError:
                # The filesystem thread keeps running after its caller disconnects.
                await removal
                raise
        finally:
            self._removing.remove(model_id)

    async def _remove_bundle(self, model_id: str) -> None:
        await asyncio.to_thread(self._installer.remove, model_id)

        self._jobs.pop(model_id, None)
        self._on_change(model_id)

    async def wait(self) -> None:
        """Wait for the current install jobs to finish."""
        tasks = [job.task for job in self._jobs.values() if job.task is not None]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _install(self, model: AvailableModel, job: _Job) -> None:
        def progress(downloaded: int) -> None:
            job.downloaded_bytes = downloaded

        try:
            await asyncio.to_thread(self._installer.install, model, progress)
        except Exception as exc:
            logger.warning("model %s install failed: %s", model.id, exc)
            job.error = str(exc) or type(exc).__name__
        else:
            self._jobs.pop(model.id, None)
            self._on_change(model.id)
            logger.info("model %s installed from the library", model.id)
        finally:
            job.task = None

    def _model(self, model_id: str) -> AvailableModel:
        model = self._available.get(model_id)
        if model is None:
            raise ResourceNotFoundError("model is not in the library")

        return model

    def _require_not_removing(self, model_id: str) -> None:
        if model_id in self._removing:
            raise ResourceConflictError("model is being removed")

    def _listing(self, model: AvailableModel) -> ModelListing:
        job = self._jobs.get(model.id)
        state = self._listing_state(model.id)
        if job is None or state is InstallState.INSTALLED:
            return ModelListing(model, state)

        return ModelListing(model, state, job.downloaded_bytes, job.error)

    def _listing_state(self, model_id: str) -> InstallState:
        job = self._jobs.get(model_id)
        if job is not None and job.task is not None:
            return InstallState.DOWNLOADING

        if self._installer.is_installed(model_id):
            return InstallState.INSTALLED

        if job is not None and job.error is not None:
            return InstallState.FAILED

        return InstallState.AVAILABLE


def _require_owner(actor: Account) -> None:
    if actor.role != "owner":
        raise PermissionDeniedError("only the owner can manage models")
