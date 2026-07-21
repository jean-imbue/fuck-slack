"""Tinder-style Slack message triage: swipe yes / no / fuck-you and get an auto-drafted reply.

Services run from /mngr/code (the repo root). Conventions:

- Persistent state (anything written and read across runs -- cursors,
  caches, snapshots, user records): read and write it under ``DATA_DIR``
  (defined below), never a hardcoded ``runtime/slack-triage/`` at the call
  site. ``DATA_DIR`` defaults to ``runtime/slack-triage/`` but honors the
  ``SLACK_TRIAGE_DATA_DIR`` env var, so an editing agent can point a throwaway
  instance at a *copy* of the data instead of the live store (see the
  update-service skill). Do NOT use ``Path(__file__)``-based paths for
  state -- the bug to avoid is one process writing to
  ``/mngr/code/runtime/...`` while another reads from
  ``/mngr/code/libs/<pkg>/runtime/...``.
- Static assets shipped alongside this file (templates, default
  configs, bundled JSON): ``Path(__file__).parent / "assets/..."`` is
  fine and is the right pattern.
- Listen port: bind ``PORT`` (defined below), which defaults to this
  service's assigned port but honors the ``SLACK_TRIAGE_PORT`` env var, so
  an editing agent can boot a throwaway instance on a *spare* port
  alongside the live one (see the update-service skill). Never hardcode
  the port at the ``run_simple`` call.

This is a synchronous Flask app served by the threaded Werkzeug server.
The system_interface proxy at ``/service/slack-triage/`` rewrites absolute
paths in served HTML and installs a scoped service worker that prepends
the prefix to the page's own fetches, so the app can serve at ``/`` and
still work behind the proxy. Use ``flask_sock`` if you need WebSockets.
"""

import os
from collections.abc import Callable
from pathlib import Path

from flask import Flask, Response, jsonify, request
from werkzeug.serving import run_simple

from slack_triage.drafting import VERDICTS, draft_reply

# A drafter turns (sender, channel, text, verdict) into a reply string. The
# default calls the LLM; tests inject a stub so the routes exercise without it.
Drafter = Callable[[str, str, str, str], str]

# Persistent state for this service lives under DATA_DIR. It defaults to
# ``runtime/slack-triage/`` but is overridable via the ``SLACK_TRIAGE_DATA_DIR`` env var so a
# throwaway instance can run against a *copy* of the data while editing --
# see the update-service skill. Always read/write state through DATA_DIR;
# never hardcode ``runtime/slack-triage/`` at a call site, or the override is
# bypassed. A writing call site should ``DATA_DIR.mkdir(parents=True,
# exist_ok=True)`` before writing.
DATA_DIR = Path(os.environ.get("SLACK_TRIAGE_DATA_DIR", "runtime/slack-triage"))

# Listen port. Defaults to this service's assigned port but is overridable via
# the ``SLACK_TRIAGE_PORT`` env var so an editing agent can boot a throwaway
# instance on a spare port next to the live one (see the update-service skill).
# Never hardcode the port at the ``run_simple`` call, or the override is bypassed.
PORT = int(os.environ.get("SLACK_TRIAGE_PORT", "8090"))

ASSETS = Path(__file__).parent / "assets"


def create_app(drafter: Drafter = draft_reply) -> Flask:
    """Build the Flask app. ``drafter`` is injectable so tests avoid the LLM."""
    app = Flask("slack_triage", static_folder=None)

    @app.route("/")
    def index() -> Response:
        return Response(
            (ASSETS / "app.html").read_text(encoding="utf-8"),
            mimetype="text/html",
        )

    @app.route("/api/messages")
    def messages() -> Response:
        """The demo inbox: Slack-style messages waiting on a reply."""
        return Response(
            (ASSETS / "messages.json").read_text(encoding="utf-8"),
            mimetype="application/json",
        )

    @app.route("/api/draft", methods=["POST"])
    def draft() -> Response:
        """Draft a reply to one message in the requested stance (yes / no / fu)."""
        payload = request.get_json(silent=True) or {}
        verdict = payload.get("verdict")
        text = payload.get("text")
        if verdict not in VERDICTS or not text:
            return Response(
                '{"error": "verdict must be one of yes/no/fu and text is required"}',
                status=400,
                mimetype="application/json",
            )
        reply = drafter(
            payload.get("name", "someone"),
            payload.get("chan", "DM"),
            text,
            verdict,
        )
        return jsonify({"draft": reply})

    @app.route("/health")
    def health() -> Response:
        return Response('{"status": "ok"}', mimetype="application/json")

    return app


app = create_app()


def main() -> None:
    run_simple(
        "127.0.0.1", PORT, app, threaded=True, use_reloader=False, use_debugger=False
    )


if __name__ == "__main__":
    main()
