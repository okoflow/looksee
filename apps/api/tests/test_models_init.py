"""The models-init entrypoint never fails the stack."""

import httpx

from api.entrypoints import models_init


def test_empty_url_skips_the_install(monkeypatch, tmp_path):
    monkeypatch.setattr(models_init.settings, "default_model_url", "")
    monkeypatch.setattr(models_init.settings, "models_dir", tmp_path)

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
