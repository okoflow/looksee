"""Install the default model on first start; never blocks the stack from starting."""

import logging
import sys
from pathlib import Path

import httpx

from api.adapters.filesystem.model_install import (
    DefaultModel,
    ModelInstallError,
    install_default_model,
    remove_partial,
)
from api.config import settings

logger = logging.getLogger("api.models_init")

_TIMEOUT = httpx.Timeout(30.0, read=120.0)


def _download(url: str, destination: Path) -> None:
    with (
        httpx.stream("GET", url, follow_redirects=True, timeout=_TIMEOUT) as response,
        destination.open("wb") as stream,
    ):
        response.raise_for_status()
        for chunk in response.iter_bytes():
            stream.write(chunk)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    # Release downloads redirect to signed URLs; keep them out of the logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not settings.default_model_url:
        logger.info("DEFAULT_MODEL_URL is empty; skipping the default model")
        return 0

    if not settings.default_model_sha256:
        logger.error("DEFAULT_MODEL_SHA256 is required with DEFAULT_MODEL_URL; skipping")
        return 0

    model = DefaultModel(
        model_id=settings.default_model_id,
        url=settings.default_model_url,
        sha256=settings.default_model_sha256,
    )
    remove_partial(settings.models_dir)
    try:
        install_default_model(settings.models_dir, model, _download)
    except (httpx.HTTPError, OSError) as exc:
        logger.warning("default model not installed, the stack starts without it: %s", exc)
    except ModelInstallError:
        logger.exception("default model rejected; the stack starts without it")

    return 0


if __name__ == "__main__":
    sys.exit(main())
