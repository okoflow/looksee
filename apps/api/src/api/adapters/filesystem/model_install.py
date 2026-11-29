"""Install the default model bundle into an empty models directory.

The bundle is a tar.gz archive holding one `<model-id>/` directory with
`model.onnx` and `manifest.json`. It is checked against a pinned SHA-256,
unpacked beside its destination and moved into place in one rename, so the
model catalog never sees a half-written bundle.
"""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from shared import MANIFEST_FILENAME, MODEL_FILENAME, read_manifest

if TYPE_CHECKING:
    from collections.abc import Callable

logger = logging.getLogger(__name__)

_CHUNK_BYTES = 1 << 20


class ModelInstallError(Exception):
    """The downloaded archive is not the pinned, well-formed bundle."""


@dataclass(frozen=True, slots=True)
class DefaultModel:
    model_id: str
    url: str
    sha256: str


def has_any_bundle(models_dir: Path) -> bool:
    return models_dir.is_dir() and any(models_dir.glob(f"*/{MODEL_FILENAME}"))


def install_default_model(
    models_dir: Path,
    model: DefaultModel,
    download: Callable[[str, Path], None],
) -> bool:
    """Install `model` unless the directory already holds a bundle; True when installed."""
    if has_any_bundle(models_dir):
        logger.info("models directory already has a bundle; skipping the default model")
        return False

    models_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=models_dir, prefix=".install-") as work:
        archive = Path(work) / "bundle.tar.gz"
        download(model.url, archive)
        _verify_sha256(archive, model.sha256)

        unpacked = Path(work) / "unpacked"
        _extract(archive, unpacked)
        bundle = unpacked / model.model_id
        _validate_bundle(bundle)

        installed = models_dir / model.model_id
        bundle.rename(installed)

    _adopt_owner(installed, models_dir)
    logger.info("installed default model %s", model.model_id)
    return True


def _verify_sha256(archive: Path, expected: str) -> None:
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        while chunk := stream.read(_CHUNK_BYTES):
            digest.update(chunk)

    if digest.hexdigest() != expected.lower():
        raise ModelInstallError("model archive checksum does not match the pinned SHA-256")


def _extract(archive: Path, destination: Path) -> None:
    destination.mkdir()
    try:
        with tarfile.open(archive, "r:gz") as tar:
            # The data filter refuses absolute paths, links out of the tree and devices.
            tar.extractall(destination, filter="data")
    except (tarfile.TarError, OSError) as exc:
        raise ModelInstallError(f"model archive cannot be unpacked: {exc}") from exc


def _validate_bundle(bundle: Path) -> None:
    if not (bundle / MODEL_FILENAME).is_file() or not (bundle / MANIFEST_FILENAME).is_file():
        raise ModelInstallError(f"model archive has no {bundle.name}/ bundle directory")

    try:
        read_manifest(bundle)
    except ValueError as exc:
        raise ModelInstallError(f"model archive has an invalid manifest: {exc}") from exc


def _adopt_owner(bundle: Path, models_dir: Path) -> None:
    """Give the bundle to whoever owns the models directory, as the host user expects."""
    if os.geteuid() != 0:
        return

    owner = models_dir.stat()
    for path in (bundle, *bundle.rglob("*")):
        os.chown(path, owner.st_uid, owner.st_gid)


def remove_partial(models_dir: Path) -> None:
    """Drop work directories left behind by an interrupted install."""
    for leftover in models_dir.glob(".install-*"):
        shutil.rmtree(leftover, ignore_errors=True)
