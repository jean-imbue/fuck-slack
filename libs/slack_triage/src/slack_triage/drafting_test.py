import pytest

from slack_triage.drafting import VERDICTS, DraftError, build_prompt


def test_verdicts_are_the_three_buttons() -> None:
    assert VERDICTS == ("yes", "no", "fu")


@pytest.mark.parametrize("verdict", VERDICTS)
def test_build_prompt_includes_message_and_metadata(verdict: str) -> None:
    prompt = build_prompt("Dan Parker", "#eng", "can you review my PR?", verdict)
    assert "Dan Parker" in prompt
    assert "#eng" in prompt
    assert "can you review my PR?" in prompt
    # each stance contributes its own guidance sentence
    assert "Stance:" in prompt


def test_build_prompt_stances_differ() -> None:
    text = "did you get a chance to look at the deck?"
    prompts = {v: build_prompt("Priya", "DM", text, v) for v in VERDICTS}
    assert len(set(prompts.values())) == len(VERDICTS)
    # the fuck-you stance is the LinkedIn-corporate one
    assert "buzzword" in prompts["fu"].lower()


def test_build_prompt_rejects_unknown_verdict() -> None:
    with pytest.raises(DraftError):
        build_prompt("Sam", "DM", "hi", "maybe")
