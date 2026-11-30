"""Installing the default model bundle into an empty models directory."""

import hashlib
import io
import json
import tarfile

import pytest

from api.adapters.filesystem.model_install import (
    DefaultModel,
    ModelInstallError,
    has_any_bundle,
    install_default_model,
    remove_partial,
)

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
    (tmp_path / "kept").mkdir()

    remove_partial(tmp_path)

    assert [path.name for path in tmp_path.iterdir()] == ["kept"]
