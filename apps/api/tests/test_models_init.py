"""The models-init entrypoint never fails the stack."""

import httpx
import pytest

from api.adapters.filesystem.model_library import AVAILABLE_MODELS
from api.config import Settings
from api.entrypoints import models_init


def test_first_start_installs_the_same_pinned_model_as_studio(monkeypatch, tmp_path):
    for name in ("DEFAULT_MODEL_ID", "DEFAULT_MODEL_URL", "DEFAULT_MODEL_SHA256"):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None, models_dir=tmp_path)
    monkeypatch.setattr(models_init, "settings", settings)
    installed = []
    monkeypatch.setattr(
        models_init,
        "install_default_model",
        lambda directory, model, download: installed.append(model),
    )

    assert models_init.main() == 0

    (model,) = installed
    catalog_model = next(item for item in AVAILABLE_MODELS if item.id == model.model_id)
    assert (model.url, model.sha256) == (catalog_model.url, catalog_model.sha256)


def test_empty_url_still_cleans_interrupted_work(monkeypatch, tmp_path):
    monkeypatch.setattr(models_init.settings, "default_model_url", "")
    monkeypatch.setattr(models_init.settings, "models_dir", tmp_path)
    (tmp_path / ".install-interrupted").mkdir()

    assert models_init.main() == 0
    assert list(tmp_path.iterdir()) == []


def test_network_failure_still_exits_cleanly(monkeypatch, tmp_path):
    def unreachable(url, destination):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(models_init.settings, "default_model_url", "https://example.test/m.tar.gz")
    monkeypatch.setattr(models_init.settings, "default_model_sha256", "a" * 64)
    monkeypatch.setattr(models_init.settings, "models_dir", tmp_path)
    monkeypatch.setattr(models_init, "download_archive", unreachable)

    assert models_init.main() == 0
    assert not any(tmp_path.glob("*/model.onnx"))


@pytest.mark.parametrize("checksum", [None, ""])
def test_missing_checksum_skips_the_install(monkeypatch, tmp_path, checksum):
    monkeypatch.setattr(models_init.settings, "default_model_url", "https://example.test/m.tar.gz")
    monkeypatch.setattr(models_init.settings, "default_model_sha256", checksum)
    monkeypatch.setattr(models_init.settings, "models_dir", tmp_path)
    monkeypatch.setattr(
        models_init, "download_archive", lambda *_: pytest.fail("downloaded an unpinned archive")
    )

    assert models_init.main() == 0
    assert list(tmp_path.iterdir()) == []


def test_hands_the_models_directory_to_the_configured_owner(monkeypatch, tmp_path):
    handed = []
    monkeypatch.setattr(models_init.settings, "default_model_url", "")
    monkeypatch.setattr(models_init.settings, "models_dir", tmp_path)
    monkeypatch.setattr(models_init.settings, "models_owner_uid", 1000)
    monkeypatch.setattr(models_init.settings, "models_owner_gid", 1001)
    monkeypatch.setattr(models_init, "hand_over", lambda *args: handed.append(args))

    assert models_init.main() == 0
    assert handed == [(tmp_path, 1000, 1001)]


def test_failed_hand_over_still_exits_cleanly(monkeypatch, tmp_path):
    def denied(*args):
        raise PermissionError("read-only file system")

    monkeypatch.setattr(models_init.settings, "default_model_url", "")
    monkeypatch.setattr(models_init.settings, "models_owner_uid", 1000)
    monkeypatch.setattr(models_init.settings, "models_owner_gid", 1000)
    monkeypatch.setattr(models_init, "hand_over", denied)

    assert models_init.main() == 0
