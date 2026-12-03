"""AI check node: ask a vision model a yes/no question about the event frame.

The answer picks the if (yes) or else (no) branch. The model is called outside
the frame path, so this node has no synchronous `passes`; the executor hands it
to a scheduler port instead.
"""

from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from api.domain.credentials import CredentialType
from api.domain.workflow.base import WorkflowModel

AiCheckOnError = Literal["stop", "yes", "no"]

QUESTION_MAX_LENGTH = 500
MODEL_NAME_MAX_LENGTH = 128


class _AiCheckFields(WorkflowModel):
    kind: Literal["ai_check"] = "ai_check"
    credential_type: ClassVar[CredentialType | None] = "openai_compatible"
    # Where the event goes when the model times out, fails, or answers neither yes nor no.
    on_error: AiCheckOnError = "stop"


class AiCheckData(_AiCheckFields):
    credential_id: str = Field(default="", max_length=36)
    model: str = Field(default="", max_length=MODEL_NAME_MAX_LENGTH)
    question: str = Field(default="", max_length=QUESTION_MAX_LENGTH)


class RunnableAiCheck(_AiCheckFields):
    credential_id: UUID
    model: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MODEL_NAME_MAX_LENGTH)]
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=QUESTION_MAX_LENGTH)]
