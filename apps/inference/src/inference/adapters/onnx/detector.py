"""Load, validate and cache architecture-independent ONNX detectors."""

from __future__ import annotations

import asyncio
import logging
import math
import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import onnxruntime as ort

from inference.adapters.onnx.base import UnsupportedModelError
from inference.adapters.onnx.registry import build_adapter
from shared import MANIFEST_FILENAME, bundle_model_path, read_manifest

if TYPE_CHECKING:
    import supervision as sv

    from inference.adapters.onnx.base import OnnxDetectionAdapter

logger = logging.getLogger(__name__)

_PROVIDER_PRIORITY = (
    "CUDAExecutionProvider",
    "CoreMLExecutionProvider",
    "CPUExecutionProvider",
)
_CPU_PROVIDERS = ["CPUExecutionProvider"]
_WARM_UP_FRAME = (640, 640, 3)

_CGROUP_CPU_MAX_PATH = Path("/sys/fs/cgroup/cpu.max")


def _resolve_providers() -> list[str]:
    available = ort.get_available_providers()

    return [name for name in _PROVIDER_PRIORITY if name in available]


def _session_options() -> ort.SessionOptions:
    """Cap the intra-op pool at the cgroup cpu quota; otherwise trust ORT.

    ONNX Runtime sizes its thread pool by host cores and ignores cgroup
    limits, so a quota-capped container oversubscribes its quota and stalls
    on scheduler churn. Outside that case its own core policy wins: forcing
    a count on Apple Silicon spills onto efficiency cores and slows runs.
    """
    options = ort.SessionOptions()

    quota = _cgroup_cpu_quota()
    if quota is not None and quota < (os.cpu_count() or 1):
        options.intra_op_num_threads = quota

    return options


def _cgroup_cpu_quota() -> int | None:
    try:
        cpu_max = _CGROUP_CPU_MAX_PATH.read_text()
    except OSError:
        return None

    quota_text, _, period_text = cpu_max.partition(" ")
    if quota_text == "max":
        return None

    try:
        quota = int(quota_text)
        period = int(period_text)
    except ValueError:
        logger.warning("skipping unparseable cgroup cpu.max: %r", cpu_max)

        return None

    if quota <= 0 or period <= 0:
        return None

    return math.ceil(quota / period)


class Detector:
    """One ONNX session plus a normalized architecture adapter and labels."""

    def __init__(self, model_path: Path, labels: dict[int, str]) -> None:
        options = _session_options()
        providers = _resolve_providers()

        try:
            session, self._adapter = _open(model_path, options, providers)
        except UnsupportedModelError:
            raise
        except Exception as exc:
            # ORT raises its own exception types (Fail, EPFail, ...) that share no
            # base below Exception, so any failure here is treated as a provider one.
            if providers == _CPU_PROVIDERS:
                raise

            logger.warning(
                "providers %s failed on model %s, falling back to CPU: %s",
                providers,
                model_path.parent.name,
                exc,
            )
            session, self._adapter = _open(model_path, options, _CPU_PROVIDERS)

        self._labels = labels

        logger.info(
            "model loaded name=%s adapter=%s labels=%d providers=%s intra_op_threads=%s",
            model_path.parent.name,
            type(self._adapter).__name__,
            len(labels),
            session.get_providers(),
            options.intra_op_num_threads or "auto",
        )

    def label_for(self, class_id: int) -> str:
        try:
            return self._labels[class_id]
        except KeyError as exc:
            raise ValueError(f"model returned unknown class id: {class_id}") from exc

    def detect(self, frame: np.ndarray) -> sv.Detections:
        return self._adapter.detect(frame)


def _open(
    model_path: Path,
    options: ort.SessionOptions,
    providers: list[str],
) -> tuple[ort.InferenceSession, OnnxDetectionAdapter]:
    """Open a session and, on an accelerator, run it once before trusting it.

    CoreML accepts some graphs at load time and only fails when it first builds
    the execution plan, so a warm-up frame surfaces that before the first real one.
    """
    session = ort.InferenceSession(str(model_path), sess_options=options, providers=providers)
    adapter = build_adapter(session)
    if providers != _CPU_PROVIDERS:
        adapter.detect(np.zeros(_WARM_UP_FRAME, dtype=np.uint8))

    return session, adapter


@dataclass(frozen=True, slots=True)
class _CachedDetector:
    revision: tuple[int, int, int]
    detector: Detector


def _bundle_revision(directory: Path) -> tuple[int, int, int]:
    # The library publishes immutable bundles by renaming the complete directory.
    stat = directory.stat()

    return stat.st_dev, stat.st_ino, stat.st_ctime_ns


class DetectorRegistry:
    """Share each installed bundle's session across workers that start with it."""

    def __init__(self, models_dir: Path) -> None:
        self._models_dir = models_dir
        self._detectors: dict[str, _CachedDetector] = {}
        self._load_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def get(self, model_id: str) -> Detector:
        model_path = bundle_model_path(self._models_dir, model_id)
        async with self._load_locks[model_id]:
            try:
                current = await asyncio.to_thread(
                    self._current, model_path, self._detectors.get(model_id)
                )
            except Exception:
                self._detectors.pop(model_id, None)

                raise

            self._detectors[model_id] = current

            return current.detector

    def _current(self, model_path: Path, cached: _CachedDetector | None) -> _CachedDetector:
        while True:
            revision = _bundle_revision(model_path.parent)
            if cached is not None and cached.revision == revision:
                return cached

            # A replacement can land between reading the manifest and opening the weights.
            try:
                detector = self._load(model_path)
            except Exception:
                if _bundle_revision(model_path.parent) != revision:
                    continue

                raise

            if _bundle_revision(model_path.parent) == revision:
                return _CachedDetector(revision, detector)

    @staticmethod
    def _load(model_path: Path) -> Detector:
        if not model_path.is_file():
            raise FileNotFoundError(f"model file not found: {model_path}")

        bundle_dir = model_path.parent
        manifest_path = bundle_dir / MANIFEST_FILENAME
        if not manifest_path.is_file():
            raise FileNotFoundError(f"model manifest not found: {manifest_path}")

        manifest = read_manifest(bundle_dir)

        return Detector(model_path, manifest.labels)
