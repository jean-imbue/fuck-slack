---
title: Fuck Slack
description: A Tinder-style Slack triage web app: judge each message YES / NO / FUCK YOU and get an AI-drafted reply -- the fuck-you option writes a passive-aggressive LinkedIn-corporate brush-off.
thumbnail: inspiration-fuck-slack.svg
format: v1
---

# Fuck Slack

This file is the manifest for the **Fuck Slack** inspiration (slug:
`fuck-slack`). It is the one document a future agent reads to understand,
present, and adapt this inspiration. If you are an agent in a mind that was
created from this inspiration, this file is your script: read all of it, then
follow "How to adapt it" below.

## What it is

A Tinder-style Slack triage web app: judge each message YES / NO / FUCK YOU and get an AI-drafted reply -- the fuck-you option writes a passive-aggressive LinkedIn-corporate brush-off.

Fuck Slack turns the chore of clearing a Slack backlog into a fast, card-swipe
game. The user opens a "fuck slack" tab and sees one waiting message at a time,
rendered as a card with the sender, channel, and message text. Under each card
are three verdict buttons -- **Yes**, **No**, and **Fuck you** -- and picking
one is the only decision the user makes. The app then drafts the actual reply
for them: **Yes** produces a warm, helpful affirmative, **No** a gracious
decline, and **Fuck you** a polished-on-the-surface, passive-aggressive
"LinkedIn influencer" brush-off stuffed with corporate buzzwords that never
actually commits to anything. The draft is written live by an LLM and appears
inline on the card (a verdict "stamp" thunks down, then fades as the reply text
streams in). The card then auto-"sends" and flies off the deck, leaving a small
"Sent to <name> ✓" toast with an Undo button, and the next message slides up. In
this snapshot the inbox is bundled demo data and "sending" is simulated, so it
runs end-to-end with no Slack account attached -- the point is the triage-plus-
drafting interaction, ready to be pointed at a real Slack.

## How it works

The snapshot includes these paths (each is a repo-root-relative path copied
from the original mind onto a clean default-workspace-template base):

- `libs/slack_triage`

- `libs/slack_triage` -- the entire web service, a small Flask app packaged as
  the `slack-triage` workspace member. Its `runner.py` builds the Flask app and
  exposes four routes: `GET /` serves the single self-contained frontend
  (`assets/app.html`), `GET /api/messages` returns the demo inbox
  (`assets/messages.json`, eight Slack-style messages), `POST /api/draft` drafts
  one reply, and `GET /health` is a liveness probe. `drafting.py` holds the LLM
  call: `draft_reply(sender, channel, text, verdict)` builds a stance-specific
  prompt (the three stances live in `_GUIDANCE`) and shells out to the local
  `claude -p` CLI (`--output-format json`, tools disabled, run from a throwaway
  cwd) with model `claude-sonnet-4-6`, returning just the reply text. The drafter
  is dependency-injected into `create_app`, so the unit tests exercise the routes
  with a stub instead of the real model. `assets/app.html` is the whole frontend
  (HTML + CSS + vanilla JS, no build step): it fetches the inbox, renders the
  card deck, wires the three verdict buttons, calls `/api/draft`, animates the
  stamp/draft/auto-send, and shows the Undo toast.

At runtime the service is a supervisord program named `slack-triage` (see
`supervisord.conf`). It runs `uv run slack-triage`, which binds Werkzeug's
threaded server on port **8090** (overridable via `SLACK_TRIAGE_PORT`). The same
supervisord command first runs `scripts/forward_port.py --url
http://localhost:8090 --name slack-triage`, which registers the port with the
system_interface proxy so the app is reachable at `/service/slack-triage/`; the
frontend serves from `/` and works behind that prefix because the proxy installs
a scoped service worker. Persistent state (unused by the demo) would live under
`runtime/slack-triage/` (overridable via `SLACK_TRIAGE_DATA_DIR`). The service is
registered as a workspace member and dependency in the root `pyproject.toml`.

## Prerequisites

Activation requirements: what the adopting agent must SET UP -- and must
INITIATE ITSELF during setup, before asking how to adapt -- for this
inspiration to run against the new user's own accounts/data. One line per
requirement, in this machine-readable form (greppable by `requires_`):

No prerequisites -- runs with no external permissions or secrets. Drafting uses
the local `claude -p` CLI, which is already configured in every mind, and the
inbox is bundled demo data, so the app boots and works end-to-end with nothing
to approve or configure. (Connecting it to a real Slack is an adaptation, not an
activation requirement -- see "Holes" below.)

## How to adapt it

Instructions for the NEXT agent -- the one adapting this inspiration into a
new mind. This is the `use-inspiration` skill's template path; in short:

1. Read this entire file first, especially "Prerequisites" and "Holes"
   below -- Prerequisites are your SETUP agenda, Holes are your ADAPTATION
   agenda.
2. Present the inspiration to the user in plain, non-technical language: what
   it is, what it does, and what it needs from them (name the Prerequisites).
3. Ask whether they want to use the same connectors (e.g. their own Slack).
   If YES: ACTIVATE FIRST -- initiate every `requires_permission` line NOW
   via a latchkey permission request (see the `latchkey` skill; the request
   opens the approval/login flow in the minds app), wire up any
   `requires_secret` values, start the services, and get the app showing
   THE USER'S OWN DATA. Done for a data-backed app means the user can open it
   and see their own data -- NOT that a service starts or an endpoint returns
   200. Then tell them it is live and to take a look.
4. Only AFTER that (or immediately, if they chose different connectors -- the
   swap is then the first adaptation) ask: "How do you want to adapt it?"
5. Work through each hole interactively, one at a time. Translate each into
   plain language, ask for a decision only when you genuinely need one, and
   resolve the obvious ones yourself.
6. When done, append a dated entry to "Adaptation history" below (never
   rewrite earlier entries) and commit.

## Holes

- **The inbox is synthetic demo data.** `GET /api/messages` just returns the
  eight bundled messages in `assets/messages.json`. To triage a real backlog,
  replace that route so it pulls the user's actual unanswered Slack messages
  (e.g. via a latchkey `slack-api` grant / `slack-read-all` scope, reading DMs
  and mentions), mapping each into the `{name, handle, chan, time, text}` shape
  the frontend expects. Preserve and persist the raw Slack records (including a
  link back to each message) rather than fetching and discarding them.
- **"Send" is simulated.** After the draft appears, the frontend only animates
  the card away and shows an Undo toast -- nothing is posted. To actually send,
  add a route that posts the drafted reply back to Slack (latchkey `slack-api` /
  `slack-chat-write`, i.e. `chat.postMessage` to the message's channel/thread),
  and have the Undo button delete or retract it within the toast window.
- **The reply model and stance prompts are tunable.** The model
  (`claude-sonnet-4-6`) and the three stance instructions live in `drafting.py`
  (`MODEL`, `_SYSTEM`, and `_GUIDANCE`). Adjust tone, length, buzzword density,
  or the emoji policy there; you can also add or rename verdicts (keep
  `VERDICTS`, the frontend buttons, and `_GUIDANCE` in sync).

## Adaptation history

Each mind that adapts this inspiration appends one dated entry below. Earlier
entries are never rewritten.
