"""AI checks: reading the model's verdict, queueing off the frame path, and resuming the walk."""

import asyncio
from dataclasses import replace

import pytest

from api.application.ai_checks import (
    DESCRIPTION_MAX_LENGTH,
    AiCheckError,
    AiCheckQueue,
    AiVerdict,
    parse_verdict,
)
from api.domain.graph import WorkflowGraphIndex
from api.domain.workflow import AiCheckData

FRAME = b"\xff\xd8 latest frame"


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ('{"answer": "yes", "description": "A worker in a hard hat"}', AiVerdict(True, "A worker in a hard hat")),
        ('{"answer": "No", "description": "Bare head"}', AiVerdict(False, "Bare head")),
        ('{"answer": true}', AiVerdict(True, "")),
        ('```json\n{"answer": "no", "description": "Door closed"}\n```', AiVerdict(False, "Door closed")),
        ("Yes, the door is open.", AiVerdict(True, "the door is open.")),
        ("no", AiVerdict(False, "")),
        ("Да — человек в каске", AiVerdict(True, "человек в каске")),
    ],
)
def test_verdict_is_read_from_json_or_a_leading_yes_or_no(reply, expected):
    assert parse_verdict(reply) == expected


@pytest.mark.parametrize("reply", ["", "Maybe", '{"answer": "perhaps"}', '{"description": "no answer"}'])
def test_replies_that_are_neither_yes_nor_no_are_errors(reply):
    with pytest.raises(AiCheckError):
        parse_verdict(reply)


def test_description_is_one_clipped_line():
    verdict = parse_verdict('{"answer": "yes", "description": "' + "word\\n " * 200 + '"}')

    assert "\n" not in verdict.description
    assert len(verdict.description) == DESCRIPTION_MAX_LENGTH


class FakeModel:
    def __init__(self, reply="yes", error=None, delay=0.0):
        self.reply = reply
        self.error = error
        self.delay = delay
        self.asked = []

    async def ask(self, check, jpeg):
        self.asked.append((check.question, jpeg))
        await asyncio.sleep(self.delay)

        if self.error is not None:
            raise self.error

        return self.reply


@pytest.fixture
def frames():
    store = {"frame": FRAME, "reads": []}

    async def read(camera_id):
        store["reads"].append(camera_id)

        return store["frame"]

    return store, read


@pytest.fixture
def index(build_graph, basic_nodes):
    basic_nodes["ask"] = {"kind": "ai_check", "question": "Hard hat?", "model": "llava"}

    return WorkflowGraphIndex.build(build_graph(basic_nodes, [("cam", "det"), ("det", "ask")]))


async def run_one(queue, resume):
    worker = asyncio.create_task(queue.run(resume))

    try:
        await asyncio.wait_for(queue._queue.join(), timeout=2)
    finally:
        worker.cancel()


async def submit(queue, index, identity, make_event, check=None, context=None):
    await queue.submit(
        index,
        replace(identity, node_id="ask"),
        make_event(),
        check if check is not None else AiCheckData(question="Hard hat?", model="llava"),
        context if context is not None else {},
    )


@pytest.mark.parametrize(("reply", "branch", "answer"), [("yes", "if", "yes"), ("no", "else", "no")])
async def test_answer_resumes_the_matching_branch_with_answer_and_description(
    frames, index, identity, make_event, reply, branch, answer
):
    _store, read = frames
    model = FakeModel(reply=f'{{"answer": "{reply}", "description": "One worker"}}')
    queue = AiCheckQueue(model, read)
    resumed = []

    async def resume(pending, chosen, context):
        resumed.append((pending.identity.node_id, chosen, context))

    await submit(queue, index, identity, make_event, context={"snapshot_url": "/snapshots/a.jpg"})
    await run_one(queue, resume)

    assert model.asked == [("Hard hat?", FRAME)]
    assert resumed == [
        ("ask", branch, {"snapshot_url": "/snapshots/a.jpg", "ai_answer": answer, "ai_description": "One worker"})
    ]


async def test_frame_saved_by_an_upstream_snapshot_is_the_one_asked_about(frames, index, identity, make_event):
    store, read = frames
    model = FakeModel()
    queue = AiCheckQueue(model, read)

    async def resume(pending, chosen, context):
        return None

    await submit(queue, index, identity, make_event, context={"snapshot_jpeg": b"snapshot"})
    await run_one(queue, resume)

    assert model.asked == [("Hard hat?", b"snapshot")]
    assert store["reads"] == []


async def test_check_without_a_recent_frame_is_dropped(frames, index, identity, make_event, caplog):
    store, read = frames
    store["frame"] = None
    queue = AiCheckQueue(FakeModel(), read)

    await submit(queue, index, identity, make_event)

    assert queue._queue.empty()
    assert "no recent frame for AI check node=ask" in caplog.text


async def test_full_queue_drops_new_checks_instead_of_waiting(frames, index, identity, make_event, caplog):
    _store, read = frames
    queue = AiCheckQueue(FakeModel(), read, capacity=1)

    await submit(queue, index, identity, make_event)
    await submit(queue, index, identity, make_event)

    assert queue._queue.qsize() == 1
    assert "AI check queue is full" in caplog.text


@pytest.mark.parametrize(
    ("on_error", "expected"),
    [("stop", []), ("yes", [("if", "unavailable")]), ("no", [("else", "unavailable")])],
)
@pytest.mark.parametrize(
    "model",
    [FakeModel(error=AiCheckError("the model server answered HTTP 500")), FakeModel(reply="maybe")],
    ids=["model error", "unclear answer"],
)
async def test_failed_check_follows_the_node_failure_policy(
    frames, index, identity, make_event, caplog, on_error, expected, model
):
    _store, read = frames
    queue = AiCheckQueue(model, read)
    resumed = []

    async def resume(pending, chosen, context):
        resumed.append((chosen, context["ai_answer"]))

    check = AiCheckData(question="Hard hat?", model="llava", on_error=on_error)
    await submit(queue, index, identity, make_event, check=check)
    await run_one(queue, resume)

    assert resumed == expected
    assert f"AI check failed node=ask workflow={identity.workflow_id} on_error={on_error}" in caplog.text


async def test_slow_model_times_out_and_follows_the_failure_policy(frames, index, identity, make_event, caplog):
    _store, read = frames
    queue = AiCheckQueue(FakeModel(delay=1.0), read, timeout_seconds=0.01)
    resumed = []

    async def resume(pending, chosen, context):
        resumed.append(chosen)

    await submit(queue, index, identity, make_event, check=AiCheckData(question="q", model="m", on_error="no"))
    await run_one(queue, resume)

    assert resumed == ["else"]
    assert "the model did not answer in time" in caplog.text


async def test_a_failing_resume_is_logged_and_the_worker_keeps_going(frames, index, identity, make_event, caplog):
    _store, read = frames
    queue = AiCheckQueue(FakeModel(), read, concurrency=1)
    resumed = []

    async def resume(pending, chosen, context):
        resumed.append(chosen)
        if len(resumed) == 1:
            raise RuntimeError("database down")

    await submit(queue, index, identity, make_event)
    await submit(queue, index, identity, make_event)
    await run_one(queue, resume)

    assert resumed == ["if", "if"]
    assert "AI check failed node=ask" in caplog.text


async def test_model_calls_run_concurrently_up_to_the_limit(frames, index, identity, make_event):
    _store, read = frames
    running = {"now": 0, "peak": 0}

    class CountingModel:
        async def ask(self, check, jpeg):
            running["now"] += 1
            running["peak"] = max(running["peak"], running["now"])
            await asyncio.sleep(0.02)
            running["now"] -= 1

            return "yes"

    queue = AiCheckQueue(CountingModel(), read, concurrency=2)

    async def resume(pending, chosen, context):
        return None

    for _ in range(4):
        await submit(queue, index, identity, make_event)
    await run_one(queue, resume)

    assert running["peak"] == 2
