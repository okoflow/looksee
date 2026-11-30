"""Install, list and remove model bundles in the models directory.

A bundle is published as a tar.gz archive holding one `<model-id>/` directory
with `model.onnx` and `manifest.json`. It is checked against a pinned SHA-256,
unpacked beside its destination and moved into place in one rename, so the
model catalog never sees a half-written bundle.
"""

from __future__ import annotations

import fcntl
import hashlib
import logging
import os
import shutil
import tarfile
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from shared import MANIFEST_FILENAME, MODEL_FILENAME, bundle_model_path, read_manifest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from api.application.model_library import AvailableModel, Progress

logger = logging.getLogger(__name__)

_CHUNK_BYTES = 1 << 20
_DOWNLOAD_TIMEOUT = httpx.Timeout(30.0, read=120.0)


class ModelInstallError(Exception):
    """The downloaded archive is not the pinned, well-formed bundle."""


@dataclass(frozen=True, slots=True)
class DefaultModel:
    model_id: str
    url: str
    sha256: str


def has_any_bundle(models_dir: Path) -> bool:
    installer = FilesystemModelInstaller(models_dir)

    return any(
        installer.is_installed(weights.parent.name)
        for weights in models_dir.glob(f"*/{MODEL_FILENAME}")
    )


def install_default_model(
    models_dir: Path,
    model: DefaultModel,
    download: Callable[[str, Path], None],
) -> bool:
    """Install `model` unless the directory already holds a bundle; True when installed."""
    if has_any_bundle(models_dir):
        logger.info("models directory already has a bundle; skipping the default model")

        return False

    install_bundle(models_dir, model.model_id, model.url, model.sha256, download)
    logger.info("installed default model %s", model.model_id)

    return True


def install_bundle(
    models_dir: Path,
    model_id: str,
    url: str,
    sha256: str,
    download: Callable[[str, Path], None],
) -> Path:
    """Download one bundle archive and move its `<model_id>/` directory into place."""
    installed = bundle_model_path(models_dir, model_id).parent
    if installed.exists():
        raise ModelInstallError(f"{installed.name} already exists in the models directory")

    models_dir.mkdir(parents=True, exist_ok=True)

    with (
        _directory_lock(models_dir, fcntl.LOCK_SH),
        tempfile.TemporaryDirectory(dir=models_dir, prefix=".install-") as work,
    ):
        archive = Path(work) / "bundle.tar.gz"
        download(url, archive)
        _verify_sha256(archive, sha256)

        unpacked = Path(work) / "unpacked"
        _extract(archive, unpacked)

        bundle = unpacked / model_id
        _validate_bundle(bundle)

        if os.geteuid() == 0:
            owner = models_dir.stat()
            _chown_tree(bundle, owner.st_uid, owner.st_gid)

        bundle.rename(installed)

    return installed


def download_archive(url: str, destination: Path, progress: Progress | None = None) -> None:
    """Stream `url` to `destination`, reporting the bytes written so far."""
    written = 0
    with (
        httpx.stream("GET", url, follow_redirects=True, timeout=_DOWNLOAD_TIMEOUT) as response,
        destination.open("wb") as stream,
    ):
        response.raise_for_status()

        for chunk in response.iter_bytes(_CHUNK_BYTES):
            stream.write(chunk)
            written += len(chunk)
            if progress is not None:
                progress(written)


class FilesystemModelInstaller:
    """The library's view of the models directory the inference service reads."""

    def __init__(self, models_dir: Path) -> None:
        self._models_dir = models_dir

    def is_installed(self, model_id: str) -> bool:
        try:
            return bundle_model_path(self._models_dir, model_id).is_file()
        except ValueError:
            return False

    def install(self, model: AvailableModel, progress: Progress) -> None:
        remove_partial(self._models_dir)

        def download(url: str, destination: Path) -> None:
            download_archive(url, destination, progress)

        try:
            install_bundle(self._models_dir, model.id, model.url, model.sha256, download)
        except httpx.HTTPError as exc:
            raise ModelInstallError(f"download failed: {exc}") from exc

    def remove(self, model_id: str) -> None:
        bundle = bundle_model_path(self._models_dir, model_id).parent
        # Move aside first so readers never see a bundle with only some of its files.
        with (
            _directory_lock(self._models_dir, fcntl.LOCK_SH),
            tempfile.TemporaryDirectory(
                dir=self._models_dir, prefix=".remove-", ignore_cleanup_errors=True
            ) as work,
        ):
            bundle.rename(Path(work) / model_id)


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


def hand_over(models_dir: Path, uid: int, gid: int) -> None:
    """Give the models directory and every bundle in it to the API's user; root only."""
    if os.geteuid() != 0:
        logger.info("not running as root; leaving models directory ownership as is")

        return

    models_dir.mkdir(parents=True, exist_ok=True)
    _chown_tree(models_dir, uid, gid)


def _chown_tree(directory: Path, uid: int, gid: int) -> None:
    for path in (directory, *directory.rglob("*")):
        # lchown never follows a link a bundle might carry out of the directory.
        os.lchown(path, uid, gid)


def remove_partial(models_dir: Path) -> None:
    """Reclaim interrupted work only when no installer or removal is using the directory."""
    if not models_dir.is_dir():
        return

    try:
        with _directory_lock(models_dir, fcntl.LOCK_EX | fcntl.LOCK_NB):
            for leftover in (*models_dir.glob(".install-*"), *models_dir.glob(".remove-*")):
                shutil.rmtree(leftover, ignore_errors=True)
    except BlockingIOError:
        pass
    except OSError as exc:
        logger.warning("cannot clean interrupted model operations: %s", exc)


@contextmanager
def _directory_lock(directory: Path, operation: int) -> Iterator[None]:
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, operation)
        yield
    finally:
        os.close(fd)
