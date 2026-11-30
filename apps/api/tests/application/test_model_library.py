"""Model library: install in the background, report progress, remove unused models."""

import asyncio
import threading
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from api.application.auth import Account
from api.application.errors import (
    PermissionDeniedError,
    ResourceConflictError,
    ResourceNotFoundError,
)
from api.application.model_library import AvailableModel, InstallState, ModelLibrary

MODEL = AvailableModel(
    id="coco",
    name="COCO",
    description="Everyday objects",
    class_count=80,
    size_bytes=100,
    url="https://example.test/coco.tar.gz",
    sha256="0" * 64,
    license="Apache-2.0",
)


def account(role="owner"):
    return Account(
        id=uuid4(),
        email=f"{role}@example.com",
        name=role,
        password_hash="hash",
        role=role,
        created_at=datetime(2026, 11, 30, tzinfo=UTC),
    )


class FakeInstaller:
    def __init__(self, installed=(), fail_with=None):
        self.installed = set(installed)
        self.fail_with = fail_with
        self.reported = 40

    def is_installed(self, model_id):
        return model_id in self.installed

    def install(self, model, progress):
        progress(self.reported)
        if self.fail_with is not None:
            raise self.fail_with
        self.installed.add(model.id)

    def remove(self, model_id):
        self.installed.discard(model_id)


class FakeUsage:
    def __init__(self, workflows=()):
        self.workflows = list(workflows)

    async def workflows_using(self, model_id):
        return self.workflows


def library(installer):
    changed = []

    return ModelLibrary([MODEL], installer, changed.append), changed


async def test_lists_models_that_are_not_installed_yet():
    lib, _ = library(FakeInstaller())

    [listing] = lib.list()

    assert listing.model == MODEL
    assert listing.state is InstallState.AVAILABLE


async def test_install_runs_in_the_background_and_refreshes_the_catalog():
    installer = FakeInstaller()
    lib, changed = library(installer)

    started = lib.start_install("coco", account())
    await lib.wait()

    assert started.state is InstallState.DOWNLOADING
    assert lib.list()[0].state is InstallState.INSTALLED
    assert changed == ["coco"]


async def test_failed_install_is_reported_and_can_be_retried():
    installer = FakeInstaller(fail_with=RuntimeError("checksum mismatch"))
    lib, changed = library(installer)

    lib.start_install("coco", account())
    await lib.wait()

    [listing] = lib.list()
    assert listing.state is InstallState.FAILED
    assert listing.error == "checksum mismatch"
    assert listing.downloaded_bytes == 40
    assert changed == []

    installer.fail_with = None
    lib.start_install("coco", account())
    await lib.wait()

    assert lib.list()[0].state is InstallState.INSTALLED


async def test_installed_model_cannot_be_installed_again():
    lib, _ = library(FakeInstaller(installed={"coco"}))

    with pytest.raises(ResourceConflictError):
        lib.start_install("coco", account())


async def test_manually_installed_model_has_no_stale_download_error_or_progress():
    installer = FakeInstaller(fail_with=RuntimeError("offline"))
    lib, _ = library(installer)

    lib.start_install("coco", account())
    await lib.wait()

    installer.installed.add("coco")
    [listing] = lib.list()
    assert (listing.state, listing.error, listing.downloaded_bytes) == (
        InstallState.INSTALLED,
        None,
        0,
    )


async def test_unknown_model_cannot_be_installed():
    lib, _ = library(FakeInstaller())

    with pytest.raises(ResourceNotFoundError):
        lib.start_install("yolo", account())


async def test_only_the_owner_manages_models():
    lib, _ = library(FakeInstaller(installed={"coco"}))

    with pytest.raises(PermissionDeniedError):
        lib.start_install("coco", account("member"))
    with pytest.raises(PermissionDeniedError):
        await lib.remove("coco", account("member"), FakeUsage())


async def test_removes_an_unused_model_and_refreshes_the_catalog():
    installer = FakeInstaller(installed={"coco", "custom"})
    lib, changed = library(installer)

    await lib.remove("custom", account(), FakeUsage())

    assert installer.installed == {"coco"}
    assert changed == ["custom"]


async def test_refuses_to_remove_a_model_a_workflow_uses():
    installer = FakeInstaller(installed={"coco"})
    lib, _ = library(installer)

    with pytest.raises(ResourceConflictError, match="Doorway, Parking"):
        await lib.remove("coco", account(), FakeUsage(["Parking", "Doorway"]))

    assert installer.installed == {"coco"}
    await lib.remove("coco", account(), FakeUsage())


async def test_refuses_to_remove_a_model_that_is_not_installed():
    lib, _ = library(FakeInstaller())

    with pytest.raises(ResourceNotFoundError):
        await lib.remove("coco", account(), FakeUsage())


async def test_cancelling_a_removal_keeps_the_model_reserved_until_the_disk_work_finishes():
    loop = asyncio.get_running_loop()
    hidden = asyncio.Event()
    finish = threading.Event()

    class PausedInstaller(FakeInstaller):
        def remove(self, model_id):
            super().remove(model_id)
            loop.call_soon_threadsafe(hidden.set)
            if not finish.wait(timeout=5):
                raise TimeoutError("removal did not finish")

    lib, changed = library(PausedInstaller(installed={"coco"}))
    removal = asyncio.create_task(lib.remove("coco", account(), FakeUsage()))
    try:
        await asyncio.wait_for(hidden.wait(), timeout=5)
        removal.cancel()
        await asyncio.sleep(0)

        with pytest.raises(ResourceConflictError, match="being removed"):
            lib.start_install("coco", account())
        with pytest.raises(ResourceConflictError, match="being removed"):
            await lib.remove("coco", account(), FakeUsage())
    finally:
        finish.set()

    with pytest.raises(asyncio.CancelledError):
        await removal
    lib.start_install("coco", account())
    await lib.wait()

    assert changed == ["coco", "coco"]
