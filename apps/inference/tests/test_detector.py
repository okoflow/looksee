import numpy as np
import pytest

from inference.adapters.onnx import detector as detector_module
from inference.adapters.onnx.base import OnnxSignature, OnnxTensorSpec, UnsupportedModelError
from inference.adapters.onnx.detector import Detector

ACCELERATED = ["CoreMLExecutionProvider", "CPUExecutionProvider"]
CPU = ["CPUExecutionProvider"]


class BrokenRunError(Exception):
    """Stand-in for onnxruntime's own Fail error, which has no shared base."""


@pytest.fixture
def deploy_results():
    return {
        "labels": np.zeros((1, 300), dtype=np.int64),
        "boxes": np.zeros((1, 300, 4), dtype=np.float32),
        "scores": np.zeros((1, 300), dtype=np.float32),
    }


@pytest.fixture
def open_sessions(monkeypatch, deploy_signature, deploy_results, make_session):
    """Replace InferenceSession and record the providers of every session opened."""
    opened: list[list[str]] = []
    failing: set[str] = set()

    def open_session(_path, *, sess_options, providers):
        session = make_session(deploy_signature, deploy_results)
        opened.append(providers)
        if failing & set(providers):

            def fail(*_args):
                raise BrokenRunError("Error in building plan")

            session.run = fail
        session.get_providers = lambda: providers

        return session

    monkeypatch.setattr(detector_module.ort, "InferenceSession", open_session)

    def use(available: list[str], *, failing_providers: tuple[str, ...] = ()):
        monkeypatch.setattr(detector_module.ort, "get_available_providers", lambda: available)
        failing.update(failing_providers)

        return opened

    return use


def test_keeps_accelerator_that_runs_the_warm_up_frame(open_sessions, tmp_path):
    opened = open_sessions(ACCELERATED)

    Detector(tmp_path / "model.onnx", {0: "person"})

    assert opened == [ACCELERATED]


def test_falls_back_to_cpu_when_accelerator_fails_the_warm_up_frame(open_sessions, tmp_path):
    opened = open_sessions(ACCELERATED, failing_providers=("CoreMLExecutionProvider",))

    detector = Detector(tmp_path / "model.onnx", {0: "person"})

    assert opened == [ACCELERATED, CPU]
    assert len(detector.detect(np.zeros((8, 8, 3), dtype=np.uint8))) == 0


def test_skips_warm_up_on_cpu_and_propagates_its_failure(open_sessions, tmp_path):
    opened = open_sessions(CPU, failing_providers=("CPUExecutionProvider",))

    detector = Detector(tmp_path / "model.onnx", {0: "person"})

    assert opened == [CPU]
    with pytest.raises(BrokenRunError):
        detector.detect(np.zeros((8, 8, 3), dtype=np.uint8))


def test_does_not_retry_on_cpu_when_no_adapter_understands_the_model(
    monkeypatch, open_sessions, make_session, tmp_path
):
    unknown = OnnxSignature(
        inputs=(OnnxTensorSpec("images", "tensor(float)", (1, 3, 640, 640)),),
        outputs=(OnnxTensorSpec("output0", "tensor(float)", (1, 84, 8400)),),
    )
    opened = open_sessions(ACCELERATED)
    monkeypatch.setattr(
        detector_module.ort,
        "InferenceSession",
        lambda _path, *, sess_options, providers: opened.append(providers) or make_session(unknown),
    )

    with pytest.raises(UnsupportedModelError):
        Detector(tmp_path / "model.onnx", {0: "person"})

    assert opened == [ACCELERATED]
