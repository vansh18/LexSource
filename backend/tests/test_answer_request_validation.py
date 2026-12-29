import pytest
from pydantic import ValidationError

from app.schemas.answer import AnswerRequest


def test_answer_request_trims_question_and_keeps_valid_options():
    request = AnswerRequest(question="  What is the filing duty?  ", result_limit=3)

    assert request.question == "What is the filing duty?"
    assert request.result_limit == 3


@pytest.mark.parametrize("question", ["  ", "\n\t", "a\x00b"])
def test_answer_request_rejects_blank_or_control_character_questions(question):
    with pytest.raises(ValidationError):
        AnswerRequest(question=question)


def test_answer_request_rejects_questions_over_limit():
    with pytest.raises(ValidationError):
        AnswerRequest(question="x" * 2_001)
