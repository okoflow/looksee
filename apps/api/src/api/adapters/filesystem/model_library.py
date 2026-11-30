"""Models Looksee can download, and the process-wide library that installs them."""

from api.adapters.filesystem.model_catalog import model_catalog
from api.adapters.filesystem.model_install import FilesystemModelInstaller
from api.application.model_library import AvailableModel, ModelLibrary
from api.config import settings

AVAILABLE_MODELS = (
    AvailableModel(
        id="dfine-s-coco",
        name="General objects (COCO)",
        description=(
            "D-FINE-S trained on COCO: people, vehicles, animals and everyday objects. "
            "Runs on CPU in about 60 ms per frame."
        ),
        class_count=80,
        size_bytes=38_094_652,
        url="https://github.com/okoflow/looksee/releases/download/model-dfine-s-coco-v1/dfine-s-coco.tar.gz",
        sha256="dd55398761eb38a7d7a476d386cc7c97494bd85ca53ac51962a73bd4e5ffd07c",
        license="Apache-2.0",
    ),
)

model_library = ModelLibrary(
    AVAILABLE_MODELS,
    FilesystemModelInstaller(settings.models_dir),
    on_change=model_catalog.forget,
)
