"""Draft a Slack reply in one of three stances via a one-shot ``claude -p`` call.

This environment is "keyed" (``ANTHROPIC_API_KEY`` is set) but the key targets
Minds' LLM proxy (``ANTHROPIC_BASE_URL``), which litellm's Anthropic handler does
not speak. The ``claude -p`` CLI *is* configured for that proxy, so we shell out
to it for a single non-agentic completion (tools disabled, run from a throwaway
cwd so the repo's ``CLAUDE.md`` / hooks can't bleed into the reply). See the
use-ai-integration skill.
"""

import os
import subprocess
import tempfile

from pydantic import BaseModel, ConfigDict

MODEL = "claude-sonnet-4-6"

# The three verdicts the user can pick, mapped to the stance the draft takes.
VERDICTS = ("yes", "no", "fu")

_SYSTEM = (
    "You draft short Slack replies on behalf of the account owner. Given an "
    "incoming Slack message and a desired stance, output ONLY the reply text the "
    "owner would send -- no preamble, no surrounding quotes, no name or signature. "
    "Match Slack's casual register: 1-3 short sentences, conversational, lowercase "
    "is fine, at most one emoji. Do not restate the incoming message."
)

_GUIDANCE = {
    "yes": (
        "Stance: an easy, warm YES. Accept, agree, or affirm, and be genuinely "
        "helpful."
    ),
    "no": (
        "Stance: a polite, gracious NO. Decline or push back kindly; offer a small "
        "alternative if it's natural."
    ),
    "fu": (
        "Stance: a passive-aggressive corporate 'LinkedIn influencer' non-reply. On "
        "the surface polished, warm, and professional; underneath, dismissive and "
        "entirely non-committal. Lean on business buzzwords (circle back, bandwidth, "
        "align, stakeholders, take this offline, prioritize, revert, socialize, "
        "onward) and finish with an upbeat sign-off and a tasteful emoji like the "
        "prayer-hands or rocket. It must never actually commit to anything. Keep it "
        "clean and workplace-safe -- it's a joke reply, no profanity despite the "
        "button's name."
    ),
}


class DraftError(RuntimeError):
    """A ``claude -p`` drafting call failed or returned an unusable result."""


class _CliResult(BaseModel):
    """The subset of ``claude -p --output-format json`` output we rely on."""

    model_config = ConfigDict(extra="ignore")

    subtype: str | None = None
    is_error: bool = False
    result: str | None = None


def build_prompt(sender: str, channel: str, text: str, verdict: str) -> str:
    """Build the user prompt for one message + stance. Pure and unit-testable.

    ``verdict`` must be one of :data:`VERDICTS`.
    """
    if verdict not in _GUIDANCE:
        raise DraftError(f"unknown verdict: {verdict!r}")
    return (
        f"Incoming Slack message from {sender} in {channel}:\n\n{text}\n\n"
        f"{_GUIDANCE[verdict]}"
    )


def _run_claude(prompt: str) -> str:
    """Run one headless ``claude -p`` completion and return its reply text."""
    argv = [
        "claude",
        "-p",
        prompt,
        "--output-format",
        "json",
        "--tools",
        "",
        "--system-prompt",
        _SYSTEM,
        "--model",
        MODEL,
    ]
    # An inherited MAIN_CLAUDE_SESSION_ID makes the child look like the managed
    # main session and trips its stop/readiness hooks; drop it.
    env = dict(os.environ)
    env.pop("MAIN_CLAUDE_SESSION_ID", None)
    # Throwaway cwd: claude -p auto-discovers CLAUDE.md / .claude hooks from the
    # working directory; an empty dir keeps that project context out of the reply.
    with tempfile.TemporaryDirectory(prefix="slack_triage_draft_") as cwd:
        proc = subprocess.run(
            argv, capture_output=True, text=True, env=env, cwd=cwd, check=False
        )
    if proc.returncode != 0:
        raise DraftError(f"claude -p exited {proc.returncode}: {proc.stderr.strip()[:300]}")
    parsed = _CliResult.model_validate_json(proc.stdout)
    if parsed.is_error or parsed.subtype != "success" or not parsed.result:
        raise DraftError("claude -p did not return a successful result")
    return parsed.result.strip()


def draft_reply(sender: str, channel: str, text: str, verdict: str) -> str:
    """Return a drafted reply for ``text`` in the stance named by ``verdict``."""
    return _run_claude(build_prompt(sender, channel, text, verdict))
