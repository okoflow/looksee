"""Ask a vision model about an event frame off the frame path, then resume the graph.

Frames are handled one at a time for every camera, and a model can take seconds
to answer, so the executor only queues an AI check. Workers here call the model
and hand the chosen branch back to the frame pipeline to continue the walk.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from uuid import UUID

    from api.application.execution import ExecutionIdentity
    from api.domain.events import DetectionEvent
    from api.domain.graph import WorkflowGraphIndex
    from api.domain.workflow import AiCheckData
    from api.domain.workflow.nodes import EdgeBranch

logger = logging.getLogger(__name__)

AI_ANSWER_KEY = "ai_answer"
AI_DESCRIPTION_KEY = "ai_description"
DESCRIPTION_MAX_LENGTH = 300

type AiAnswer = Literal["yes", "no", "unavailable"]

_YES = frozenset({"yes", "y", "true", "да"})
_NO = frozenset({"no", "n", "false", "нет"})
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")
_LEADING_WORD = re.compile(r"^\W*(\w+)\W*(.*)$", flags=re.DOTALL)


class AiCheckError(Exception):
    """The model could not be reached or did not answer yes or no; the message is safe to log."""


@dataclass(frozen=True, slots=True)
class AiVerdict:
    answer: bool
    description: str


class VisionModel(Protocol):
    async def ask(self, check: AiCheckData, jpeg: bytes) -> str:
        """Return the model's raw reply to the check's question about the frame; raise AiCheckError on failure."""
        ...


type FrameReader = Callable[[UUID], Awaitable[bytes | None]]


@dataclass(frozen=True, slots=True)
class PendingCheck:
    index: WorkflowGraphIndex
    identity: ExecutionIdentity
    event: DetectionEvent
    check: AiCheckData
    context: dict[str, Any]
    jpeg: bytes


type CheckResumer = Callable[[PendingCheck, EdgeBranch, dict[str, Any]], Awaitable[None]]


def parse_verdict(reply: str) -> AiVerdict:
    """Read `{"answer": "yes"|"no", "description": "..."}`, or a reply that starts with yes or no."""
    text = _CODE_FENCE.sub("", reply.strip())

    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None

    if isinstance(parsed, dict):
        return _verdict_from_json(parsed)

    match = _LEADING_WORD.match(text)
    if match is None:
        raise AiCheckError("the model answered neither yes nor no")

    word, rest = match.groups()

    return AiVerdict(answer=_read_answer(word), description=_clip(rest))


def _verdict_from_json(parsed: dict[str, Any]) -> AiVerdict:
    answer = parsed.get("answer")
    description = parsed.get("description")

    return AiVerdict(
        answer=_read_answer(answer),
        description=_clip(description if isinstance(description, str) else ""),
    )


def _read_answer(value: object) -> bool:
    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()
    if normalized in _YES:
        return True

    if normalized in _NO:
        return False

    raise AiCheckError("the model answered neither yes nor no")


def _clip(description: str) -> str:
    return " ".join(description.split())[:DESCRIPTION_MAX_LENGTH]


class AiCheckQueue:
    """Bounded in-memory queue of AI checks with a fixed number of concurrent model calls.

    A restart drops the checks still waiting; they are seconds old and the next
    event asks again. A full queue drops new checks rather than slowing frames.
    """

    def __init__(
        self,
        model: VisionModel,
        read_frame: FrameReader,
        *,
        capacity: int = 32,
        concurrency: int = 2,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._model = model
        self._read_frame = read_frame
        self._queue: asyncio.Queue[PendingCheck] = asyncio.Queue(maxsize=capacity)
        self._concurrency = concurrency
        self._timeout_seconds = timeout_seconds

    async def submit(
        self,
        index: WorkflowGraphIndex,
        identity: ExecutionIdentity,
        event: DetectionEvent,
        check: AiCheckData,
        context: dict[str, Any],
    ) -> None:
        jpeg = await self._frame_for(event, context)
        if jpeg is None:
            logger.warning("no recent frame for AI check node=%s camera=%s", identity.node_id, event.camera_id)

            return

        pending = PendingCheck(index=index, identity=identity, event=event, check=check, context=context, jpeg=jpeg)

        try:
            self._queue.put_nowait(pending)
        except asyncio.QueueFull:
            logger.warning("AI check queue is full; dropping node=%s camera=%s", identity.node_id, event.camera_id)

    async def run(self, resume: CheckResumer) -> None:
        async with asyncio.TaskGroup() as workers:
            for number in range(self._concurrency):
                workers.create_task(self._work(resume), name=f"ai-check-{number}")

    async def _frame_for(self, event: DetectionEvent, context: dict[str, Any]) -> bytes | None:
        # A snapshot upstream already saved the frame people will see in the alert; ask about that one.
        snapshot = context.get("snapshot_jpeg")
        if isinstance(snapshot, bytes):
            return snapshot

        return await self._read_frame(event.camera_id)

    async def _work(self, resume: CheckResumer) -> None:
        while True:
            pending = await self._queue.get()

            try:
                await self._process(pending, resume)
            except Exception:
                logger.exception(
                    "AI check failed node=%s workflow=%s",
                    pending.identity.node_id,
                    pending.identity.workflow_id,
                )
            finally:
                self._queue.task_done()

    async def _process(self, pending: PendingCheck, resume: CheckResumer) -> None:
        decision = await self._decide(pending)
        if decision is None:
            return

        branch, answer, description = decision
        context = {**pending.context, AI_ANSWER_KEY: answer, AI_DESCRIPTION_KEY: description}

        await resume(pending, branch, context)

    async def _decide(self, pending: PendingCheck) -> tuple[EdgeBranch, AiAnswer, str] | None:
        try:
            async with asyncio.timeout(self._timeout_seconds):
                reply = await self._model.ask(pending.check, pending.jpeg)

            verdict = parse_verdict(reply)
        except (AiCheckError, TimeoutError) as exc:
            reason = str(exc) or "the model did not answer in time"
            logger.warning(
                "AI check failed node=%s workflow=%s on_error=%s reason=%s",
                pending.identity.node_id,
                pending.identity.workflow_id,
                pending.check.on_error,
                reason,
            )

            return _fallback(pending.check)

        if verdict.answer:
            return "if", "yes", verdict.description

        return "else", "no", verdict.description


def _fallback(check: AiCheckData) -> tuple[EdgeBranch, AiAnswer, str] | None:
    if check.on_error == "yes":
        return "if", "unavailable", ""

    if check.on_error == "no":
        return "else", "unavailable", ""

    return None
