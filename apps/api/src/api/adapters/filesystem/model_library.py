"""Models Looksee can download, and the process-wide library that installs them."""

from api.adapters.filesystem.model_catalog import model_catalog
from api.adapters.filesystem.model_install import FilesystemModelInstaller
from api.adapters.http.client import client
from api.adapters.http.model_hub import HttpModelHub
from api.application.model_library import AvailableModel, ModelLibrary
from api.config import COCO_MODEL_ID, COCO_MODEL_SHA256, COCO_MODEL_URL, settings

AVAILABLE_MODELS = (
    AvailableModel(
        id=COCO_MODEL_ID,
        name="General objects (COCO)",
        description=(
            "D-FINE-S trained on COCO: people, vehicles, animals and everyday objects. "
            "Runs on CPU in about 60 ms per frame."
        ),
        class_count=80,
        size_bytes=38_094_652,
        url=COCO_MODEL_URL,
        sha256=COCO_MODEL_SHA256,
        license="Apache-2.0",
    ),
)

model_library = ModelLibrary(
    AVAILABLE_MODELS,
    FilesystemModelInstaller(settings.models_dir),
    on_change=model_catalog.forget,
    hub=HttpModelHub(settings.model_hub_url, settings.license_key, client) if settings.model_hub_url else None,
)
