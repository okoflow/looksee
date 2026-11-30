"""The models-init entrypoint never fails the stack."""

import httpx

from api.entrypoints import models_init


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


def test_missing_checksum_skips_the_install(monkeypatch, tmp_path):
    monkeypatch.setattr(models_init.settings, "default_model_url", "https://example.test/m.tar.gz")
    monkeypatch.setattr(models_init.settings, "default_model_sha256", "")
    monkeypatch.setattr(models_init.settings, "models_dir", tmp_path)
    monkeypatch.setattr(models_init, "download_archive", lambda url, destination: None)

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
