"""Model library: install in the background, report progress, remove unused models."""

import asyncio
import threading
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from api.application.auth import Account
from api.application.entitlements import COMMUNITY_ENTITLEMENTS as COMMUNITY
from api.application.entitlements import Entitlements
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


LICENSED = Entitlements(edition="enterprise", features=frozenset({"model_catalog"}))

OBJECTS365 = AvailableModel(
    id="objects365",
    name="Objects365",
    description="365 classes",
    class_count=365,
    size_bytes=200,
    url="",
    sha256="1" * 64,
    license="Apache-2.0",
    feature="model_catalog",
)


class FakeHub:
    def __init__(self, models=(OBJECTS365,)):
        self.models = list(models)
        self.unavailable = False
        self.catalog_calls = 0
        self.download_error = None

    async def catalog(self):
        self.catalog_calls += 1
        if self.unavailable:
            raise RuntimeError("model service is down")
        return self.models

    async def download_url(self, model_id):
        if self.download_error is not None:
            raise self.download_error
        return f"https://signed.example.test/{model_id}.tar.gz"


class RecordingInstaller(FakeInstaller):
    def __init__(self):
        super().__init__()
        self.urls = []

    def install(self, model, progress):
        self.urls.append(model.url)
        super().install(model, progress)


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def hub_library(installer, hub, clock=None):
    return ModelLibrary([MODEL], installer, lambda _model_id: None, hub=hub, clock=clock or Clock())


def library(installer):
    changed = []

    return ModelLibrary([MODEL], installer, changed.append), changed


async def test_lists_models_that_are_not_installed_yet():
    lib, _ = library(FakeInstaller())

    [listing] = await lib.list(COMMUNITY)

    assert listing.model == MODEL
    assert listing.state is InstallState.AVAILABLE


async def test_install_runs_in_the_background_and_refreshes_the_catalog():
    installer = FakeInstaller()
    lib, changed = library(installer)

    started = await lib.start_install("coco", account(), COMMUNITY)
    await lib.wait()

    assert started.state is InstallState.DOWNLOADING
    assert (await lib.list(COMMUNITY))[0].state is InstallState.INSTALLED
    assert changed == ["coco"]


async def test_failed_install_is_reported_and_can_be_retried():
    installer = FakeInstaller(fail_with=RuntimeError("checksum mismatch"))
    lib, changed = library(installer)

    await lib.start_install("coco", account(), COMMUNITY)
    await lib.wait()

    [listing] = await lib.list(COMMUNITY)
    assert listing.state is InstallState.FAILED
    assert listing.error == "checksum mismatch"
    assert listing.downloaded_bytes == 40
    assert changed == []

    installer.fail_with = None
    await lib.start_install("coco", account(), COMMUNITY)
    await lib.wait()

    assert (await lib.list(COMMUNITY))[0].state is InstallState.INSTALLED


async def test_installed_model_cannot_be_installed_again():
    lib, _ = library(FakeInstaller(installed={"coco"}))

    with pytest.raises(ResourceConflictError):
        await lib.start_install("coco", account(), COMMUNITY)


async def test_manually_installed_model_has_no_stale_download_error_or_progress():
    installer = FakeInstaller(fail_with=RuntimeError("offline"))
    lib, _ = library(installer)

    await lib.start_install("coco", account(), COMMUNITY)
    await lib.wait()

    installer.installed.add("coco")
    [listing] = await lib.list(COMMUNITY)
    assert (listing.state, listing.error, listing.downloaded_bytes) == (
        InstallState.INSTALLED,
        None,
        0,
    )


async def test_unknown_model_cannot_be_installed():
    lib, _ = library(FakeInstaller())

    with pytest.raises(ResourceNotFoundError):
        await lib.start_install("yolo", account(), COMMUNITY)


async def test_only_the_owner_manages_models():
    lib, _ = library(FakeInstaller(installed={"coco"}))

    with pytest.raises(PermissionDeniedError):
        await lib.start_install("coco", account("member"), COMMUNITY)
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
            await lib.start_install("coco", account(), COMMUNITY)
        with pytest.raises(ResourceConflictError, match="being removed"):
            await lib.remove("coco", account(), FakeUsage())
    finally:
        finish.set()

    with pytest.raises(asyncio.CancelledError):
        await removal
    await lib.start_install("coco", account(), COMMUNITY)
    await lib.wait()

    assert changed == ["coco", "coco"]


async def test_lists_licensed_models_from_the_model_service_as_locked_without_a_license():
    lib = hub_library(FakeInstaller(), FakeHub())

    free, licensed = await lib.list(COMMUNITY)

    assert free.locked is False
    assert licensed.model == OBJECTS365
    assert licensed.locked is True


async def test_licensed_model_is_unlocked_with_the_feature():
    lib = hub_library(FakeInstaller(), FakeHub())

    _, licensed = await lib.list(LICENSED)

    assert licensed.locked is False


async def test_locked_model_cannot_be_installed():
    installer = FakeInstaller()
    lib = hub_library(installer, FakeHub())

    with pytest.raises(PermissionDeniedError):
        await lib.start_install("objects365", account(), COMMUNITY)

    assert installer.installed == set()


async def test_licensed_model_installs_from_the_link_the_model_service_hands_out():
    installer = RecordingInstaller()
    lib = hub_library(installer, FakeHub())

    await lib.start_install("objects365", account(), LICENSED)
    await lib.wait()

    assert installer.urls == ["https://signed.example.test/objects365.tar.gz"]
    assert installer.is_installed("objects365")


async def test_refused_download_link_is_reported_as_a_failed_install():
    hub = FakeHub()
    hub.download_error = RuntimeError("the model service did not accept the license key")
    lib = hub_library(FakeInstaller(), hub)

    await lib.start_install("objects365", account(), LICENSED)
    await lib.wait()

    _, listing = await lib.list(LICENSED)
    assert listing.state is InstallState.FAILED
    assert listing.error == "the model service did not accept the license key"


async def test_free_models_stay_listed_when_the_model_service_is_down():
    hub = FakeHub()
    hub.unavailable = True
    lib = hub_library(FakeInstaller(), hub)

    [listing] = await lib.list(COMMUNITY)

    assert listing.model == MODEL


async def test_last_catalog_is_kept_when_the_model_service_goes_down():
    hub = FakeHub()
    clock = Clock()
    lib = hub_library(FakeInstaller(), hub, clock)
    await lib.list(COMMUNITY)

    hub.unavailable = True
    clock.now += 3600
    listings = await lib.list(COMMUNITY)

    assert [listing.model.id for listing in listings] == ["coco", "objects365"]


async def test_catalog_is_cached_between_requests():
    hub = FakeHub()
    clock = Clock()
    lib = hub_library(FakeInstaller(), hub, clock)

    await lib.list(COMMUNITY)
    await lib.list(COMMUNITY)
    clock.now += 3600
    await lib.list(COMMUNITY)

    assert hub.catalog_calls == 2


async def test_model_service_cannot_replace_a_built_in_model():
    shadow = replace(MODEL, url="", feature="model_catalog")
    lib = hub_library(FakeInstaller(), FakeHub(models=[shadow, OBJECTS365]))

    listings = await lib.list(COMMUNITY)

    assert [listing.model for listing in listings] == [MODEL, OBJECTS365]
