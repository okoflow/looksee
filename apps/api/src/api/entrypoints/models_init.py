"""Prepare the models directory on start: install the default model, hand it to the API.

Never blocks the stack from starting.
"""

import logging
import sys

import httpx

from api.adapters.filesystem.model_install import (
    DefaultModel,
    ModelInstallError,
    download_archive,
    hand_over,
    install_default_model,
    remove_partial,
)
from api.config import COCO_MODEL_SHA256, COCO_MODEL_URL, settings

logger = logging.getLogger("api.models_init")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    # Release downloads redirect to signed URLs; keep them out of the logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        remove_partial(settings.models_dir)
        _install_default()
    finally:
        _hand_over()

    return 0


def _hand_over() -> None:
    uid, gid = settings.models_owner_uid, settings.models_owner_gid
    if uid is None or gid is None:
        return

    try:
        hand_over(settings.models_dir, uid, gid)
    except OSError as exc:
        logger.warning("cannot give the models directory to %s:%s: %s", uid, gid, exc)


def _install_default() -> None:
    if not settings.default_model_url:
        logger.info("DEFAULT_MODEL_URL is empty; skipping the default model")

        return

    checksum = settings.default_model_sha256
    if checksum is None and settings.default_model_url == COCO_MODEL_URL:
        checksum = COCO_MODEL_SHA256

    if not checksum:
        logger.error("DEFAULT_MODEL_SHA256 is required with DEFAULT_MODEL_URL; skipping")

        return

    model = DefaultModel(
        model_id=settings.default_model_id,
        url=settings.default_model_url,
        sha256=checksum,
    )

    try:
        install_default_model(settings.models_dir, model, download_archive)
    except (httpx.HTTPError, OSError) as exc:
        logger.warning("default model not installed, the stack starts without it: %s", exc)
    except ModelInstallError:
        logger.exception("default model rejected; the stack starts without it")


if __name__ == "__main__":
    sys.exit(main())
