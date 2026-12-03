import pytest

from api.application.entitlements import Entitlements
from api.application.model_library import AvailableModel, ModelLibrary
from api.entrypoints.http.dependencies import get_entitlements, get_model_library, get_model_usage
from api.main import app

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

LICENSED_MODEL = AvailableModel(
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
    async def catalog(self):
        return [LICENSED_MODEL]

    async def download_url(self, model_id):
        return f"https://signed.example.test/{model_id}.tar.gz"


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


@pytest.fixture
def installer():
    return FakeInstaller()


@pytest.fixture
def usage():
    return FakeUsage()


@pytest.fixture
def library(client, installer, usage):
    model_library = ModelLibrary([MODEL], installer, lambda _model_id: None)
    app.dependency_overrides[get_model_library] = lambda: model_library
    app.dependency_overrides[get_model_usage] = lambda: usage

    return model_library


def test_library_lists_models_without_download_details(client, owner, library):
    response = client.get("/models/library")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": "coco",
            "name": "COCO",
            "description": "Everyday objects",
            "class_count": 80,
            "size_bytes": 100,
            "license": "Apache-2.0",
            "requires_license": False,
            "locked": False,
            "state": "available",
            "downloaded_bytes": 0,
            "error": None,
        }
    ]


def test_install_is_accepted_and_finishes_in_the_background(client, owner, library):
    response = client.post("/models/library/coco/install")

    assert response.status_code == 202
    assert response.json()["state"] in {"downloading", "installed"}
    assert client.get("/models/library").json()[0]["state"] == "installed"


def test_unknown_library_model_is_404(client, owner, library):
    assert client.post("/models/library/yolo/install").status_code == 404


def test_model_in_use_is_not_removed(client, owner, library, installer, usage):
    installer.installed.add("coco")
    usage.workflows.append("Doorway")

    response = client.delete("/models/coco")

    assert response.status_code == 409
    assert "Doorway" in response.json()["detail"]
    assert installer.is_installed("coco")


def test_unused_model_is_removed(client, owner, library, installer):
    installer.installed.add("coco")

    assert client.delete("/models/coco").status_code == 204
    assert not installer.is_installed("coco")


@pytest.fixture
def hub_library(client, installer, usage):
    model_library = ModelLibrary([MODEL], installer, lambda _model_id: None, hub=FakeHub())
    app.dependency_overrides[get_model_library] = lambda: model_library
    app.dependency_overrides[get_model_usage] = lambda: usage

    return model_library


def test_licensed_model_is_listed_as_locked_without_a_license(client, owner, hub_library):
    licensed = client.get("/models/library").json()[1]

    assert licensed["id"] == "objects365"
    assert licensed["requires_license"] is True
    assert licensed["locked"] is True


def test_locked_model_install_is_forbidden(client, owner, hub_library, installer):
    response = client.post("/models/library/objects365/install")

    assert response.status_code == 403
    assert not installer.is_installed("objects365")


def test_licensed_deployment_installs_a_licensed_model(client, owner, hub_library, installer):
    app.dependency_overrides[get_entitlements] = lambda: Entitlements(
        edition="enterprise", features=frozenset({"model_catalog"})
    )

    response = client.post("/models/library/objects365/install")

    assert response.status_code == 202
    assert client.get("/models/library").json()[1]["state"] == "installed"
