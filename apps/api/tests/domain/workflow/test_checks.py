"""AI check node payload: lenient draft, strict runnable refinement, failure policy."""

import pytest
from pydantic import ValidationError

from api.domain.workflow.checks import QUESTION_MAX_LENGTH, AiCheckData


def test_a_fresh_node_is_an_empty_draft_that_stops_on_model_failure():
    data = AiCheckData()

    assert (data.credential_id, data.model, data.question) == ("", "", "")
    assert data.on_error == "stop"


def test_the_node_asks_for_an_openai_compatible_connection():
    assert AiCheckData.credential_type == "openai_compatible"


@pytest.mark.parametrize("on_error", ["stop", "yes", "no"])
def test_failure_policy_accepts_stop_yes_and_no(on_error):
    assert AiCheckData(on_error=on_error).on_error == on_error


def test_failure_policy_rejects_other_branches():
    with pytest.raises(ValidationError):
        AiCheckData(on_error="if")


def test_question_is_capped():
    with pytest.raises(ValidationError):
        AiCheckData(question="?" * (QUESTION_MAX_LENGTH + 1))
