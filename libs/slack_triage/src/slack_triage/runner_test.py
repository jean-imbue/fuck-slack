import json

import pytest
from flask.testing import FlaskClient

from slack_triage.runner import create_app


def _fake_drafter(sender: str, channel: str, text: str, verdict: str) -> str:
    return f"[{verdict}] reply to {sender} in {channel}"


@pytest.fixture
def client() -> FlaskClient:
    app = create_app(drafter=_fake_drafter)
    app.config.update(TESTING=True)
    return app.test_client()


def test_index_serves_the_app(client: FlaskClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"fuck slack" in resp.data


def test_health_ok(client: FlaskClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_messages_are_the_demo_inbox(client: FlaskClient) -> None:
    resp = client.get("/api/messages")
    assert resp.status_code == 200
    msgs = resp.get_json()
    assert len(msgs) >= 1
    for m in msgs:
        assert {"name", "handle", "chan", "text", "time"} <= set(m)


def test_draft_happy_path_uses_the_drafter(client: FlaskClient) -> None:
    resp = client.post(
        "/api/draft",
        data=json.dumps(
            {"name": "Dan", "chan": "#eng", "text": "review my PR?", "verdict": "fu"}
        ),
        content_type="application/json",
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"draft": "[fu] reply to Dan in #eng"}


@pytest.mark.parametrize(
    "payload",
    [
        {"text": "hi", "verdict": "maybe"},  # unknown verdict
        {"text": "hi"},  # missing verdict
        {"verdict": "yes"},  # missing text
        {},  # empty
    ],
)
def test_draft_rejects_bad_input(client: FlaskClient, payload: dict) -> None:
    resp = client.post(
        "/api/draft", data=json.dumps(payload), content_type="application/json"
    )
    assert resp.status_code == 400
