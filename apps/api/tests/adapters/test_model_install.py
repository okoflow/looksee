"""Installing the default model bundle into an empty models directory."""

import hashlib
import io
import json
import tarfile

import httpx
import pytest

from api.adapters.filesystem import model_install
from api.adapters.filesystem.model_install import (
    DefaultModel,
    FilesystemModelInstaller,
    ModelInstallError,
    hand_over,
    has_any_bundle,
    install_default_model,
    remove_partial,
)
from api.application.model_library import AvailableModel

MANIFEST = {"name": "General objects", "labels": ["person", "car"]}


def make_archive(members):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def bundle_archive(model_id="dfine-s-coco", manifest=MANIFEST):
    return make_archive(
        {
            f"{model_id}/model.onnx": b"onnx-bytes",
            f"{model_id}/manifest.json": json.dumps(manifest).encode(),
        }
    )


def serving(data):
    calls = []

    def download(url, destination):
        calls.append(url)
        destination.write_bytes(data)

    return download, calls


def pinned(data, model_id="dfine-s-coco"):
    return DefaultModel(
        model_id, "https://example.test/bundle.tar.gz", hashlib.sha256(data).hexdigest()
    )


def test_installs_the_bundle_into_an_empty_directory(tmp_path):
    data = bundle_archive()
    download, calls = serving(data)

    installed = install_default_model(tmp_path, pinned(data), download)

    assert installed is True
    assert calls == ["https://example.test/bundle.tar.gz"]
    assert (tmp_path / "dfine-s-coco" / "model.onnx").read_bytes() == b"onnx-bytes"
    assert has_any_bundle(tmp_path)
    assert [path.name for path in tmp_path.iterdir()] == ["dfine-s-coco"]


def test_skips_when_a_bundle_is_already_installed(tmp_path):
    (tmp_path / "my-model").mkdir()
    (tmp_path / "my-model" / "model.onnx").write_bytes(b"mine")
    download, calls = serving(bundle_archive())

    installed = install_default_model(tmp_path, pinned(bundle_archive()), download)

    assert installed is False
    assert calls == []
    assert not (tmp_path / "dfine-s-coco").exists()


def test_rejects_an_archive_with_another_checksum(tmp_path):
    download, _ = serving(bundle_archive())
    model = DefaultModel("dfine-s-coco", "https://example.test/bundle.tar.gz", "0" * 64)

    with pytest.raises(ModelInstallError, match="checksum"):
        install_default_model(tmp_path, model, download)

    assert list(tmp_path.iterdir()) == []


def test_rejects_an_archive_without_the_expected_bundle(tmp_path):
    data = bundle_archive(model_id="other-model")
    download, _ = serving(data)

    with pytest.raises(ModelInstallError, match="bundle directory"):
        install_default_model(tmp_path, pinned(data), download)

    assert list(tmp_path.iterdir()) == []


def test_rejects_an_invalid_manifest(tmp_path):
    data = bundle_archive(manifest={"labels": []})
    download, _ = serving(data)

    with pytest.raises(ModelInstallError, match="manifest"):
        install_default_model(tmp_path, pinned(data), download)

    assert not (tmp_path / "dfine-s-coco").exists()


def test_refuses_paths_outside_the_archive_root(tmp_path):
    models = tmp_path / "models"
    data = make_archive({"../escaped.txt": b"x", "dfine-s-coco/model.onnx": b"x"})
    download, _ = serving(data)

    with pytest.raises(ModelInstallError, match="cannot be unpacked"):
        install_default_model(models, pinned(data), download)

    assert not (tmp_path / "escaped.txt").exists()


def test_remove_partial_drops_interrupted_installs(tmp_path):
    (tmp_path / ".install-abc").mkdir()
    (tmp_path / ".remove-xyz").mkdir()
    (tmp_path / "kept").mkdir()

    remove_partial(tmp_path)

    assert [path.name for path in tmp_path.iterdir()] == ["kept"]


def library_model(data, model_id="dfine-s-coco"):
    return AvailableModel(
        id=model_id,
        name="General objects",
        description="",
        class_count=2,
        size_bytes=len(data),
        url=f"https://example.test/{model_id}.tar.gz",
        sha256=hashlib.sha256(data).hexdigest(),
        license="Apache-2.0",
    )


def test_installer_reports_progress_and_installs_beside_other_bundles(tmp_path, monkeypatch):
    other = tmp_path / "people" / "model.onnx"
    other.parent.mkdir()
    other.write_bytes(b"x")
    data = bundle_archive()

    def download(url, destination, progress=None):
        destination.write_bytes(data)
        progress(len(data))

    monkeypatch.setattr(model_install, "download_archive", download)
    installer = FilesystemModelInstaller(tmp_path)
    reported = []

    installer.install(library_model(data), reported.append)

    assert installer.is_installed("dfine-s-coco")
    assert installer.is_installed("people")
    assert reported == [len(data)]


def test_overlapping_library_installs_keep_both_work_directories(tmp_path, monkeypatch):
    installer = FilesystemModelInstaller(tmp_path)
    first = bundle_archive("first")
    second = bundle_archive("second")
    first_model = library_model(first, "first")
    second_model = library_model(second, "second")

    def download(url, destination, progress):
        if url == first_model.url:
            installer.install(second_model, progress)
            destination.write_bytes(first)
        else:
            destination.write_bytes(second)

    monkeypatch.setattr(model_install, "download_archive", download)
    installer.install(first_model, lambda _: None)

    assert {path.name for path in tmp_path.iterdir()} == {"first", "second"}


def test_ownership_failure_leaves_the_existing_catalog_unchanged(tmp_path, monkeypatch):
    data = bundle_archive()
    download, _ = serving(data)
    monkeypatch.setattr(model_install.os, "geteuid", lambda: 0)

    def deny_ownership(path, uid, gid):
        raise PermissionError("read-only ownership")

    monkeypatch.setattr(model_install.os, "chown", deny_ownership)
    monkeypatch.setattr(model_install.os, "lchown", deny_ownership)

    with pytest.raises(PermissionError):
        install_default_model(tmp_path, pinned(data), download)

    assert list(tmp_path.iterdir()) == []


def test_installer_refuses_to_overwrite_an_existing_bundle(tmp_path, monkeypatch):
    (tmp_path / "dfine-s-coco").mkdir()
    data = bundle_archive()
    monkeypatch.setattr(
        model_install,
        "download_archive",
        lambda url, destination, progress=None: destination.write_bytes(data),
    )

    with pytest.raises(ModelInstallError, match="already exists"):
        FilesystemModelInstaller(tmp_path).install(library_model(data), lambda _: None)


def test_installer_wraps_download_errors(tmp_path, monkeypatch):
    def offline(url, destination, progress=None):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(model_install, "download_archive", offline)

    with pytest.raises(ModelInstallError, match="download failed"):
        FilesystemModelInstaller(tmp_path).install(library_model(b""), lambda _: None)

    assert list(tmp_path.iterdir()) == []


def test_installer_removes_a_bundle(tmp_path):
    bundle = tmp_path / "people"
    bundle.mkdir()
    (bundle / "model.onnx").write_bytes(b"x")
    installer = FilesystemModelInstaller(tmp_path)

    installer.remove("people")

    assert list(tmp_path.iterdir()) == []


def test_an_unrecognized_directory_name_is_not_an_installed_model(tmp_path):
    other = tmp_path / "My exports"
    other.mkdir()
    weights = other / "model.onnx"
    weights.write_bytes(b"unmanaged")
    installer = FilesystemModelInstaller(tmp_path)

    assert not has_any_bundle(tmp_path)
    assert not installer.is_installed(other.name)

    with pytest.raises(ValueError):
        installer.remove(other.name)

    assert weights.read_bytes() == b"unmanaged"


def test_hand_over_chowns_every_path_without_following_links(tmp_path, monkeypatch):
    bundle = tmp_path / "people"
    bundle.mkdir()
    (bundle / "model.onnx").write_bytes(b"x")
    (bundle / "escape").symlink_to("/etc")
    chowned = []
    monkeypatch.setattr(model_install.os, "geteuid", lambda: 0)
    monkeypatch.setattr(model_install.os, "lchown", lambda path, uid, gid: chowned.append(path))

    hand_over(tmp_path, 1000, 1000)

    assert set(chowned) == {tmp_path, bundle, bundle / "model.onnx", bundle / "escape"}


def test_hand_over_is_a_no_op_without_root(tmp_path, monkeypatch):
    monkeypatch.setattr(model_install.os, "geteuid", lambda: 501)
    monkeypatch.setattr(model_install.os, "lchown", lambda *args: pytest.fail("chowned"))

    hand_over(tmp_path / "missing", 1000, 1000)

    assert not (tmp_path / "missing").exists()
