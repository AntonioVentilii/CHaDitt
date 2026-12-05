# AGENTS.md

The entry point for every coding agent working in this repository (Claude Code, Cursor, Codex,
Copilot and the rest). It is short on purpose: the detail lives under [`docs/ai/`](./docs/ai/).

## What this repository is

C'Ha Ditt?! is a WhatsApp bot. A Flask app ([`app.py`](./app.py)) receives Meta's WhatsApp Cloud
API webhook, transcribes voice notes with OpenAI and answers with the transcription and three reply
buttons: correct, summarize and translate (a menu of languages). It runs on Heroku as the app
`axtwo-chaditt` ([`scripts/config.sh`](./scripts/config.sh)), Python 3.14
([`.python-version`](./.python-version)), with ffmpeg from a buildpack ([`app.json`](./app.json)).

Things that are not obvious from the code:

- **A merge to `main` is a production deploy.** Heroku deploys `main` once CI is green. There is no
  staging app.
- **State lives in memory, in one process.** Languages, transcriptions and the ids of handled messages
  live on `MessageProcessor`, each capped to the most recent (`memory.py`) ([`message_processor.py:46`](./message_processor.py)); the
  [`Procfile`](./Procfile) runs one gunicorn worker with threads so a button tap reaches the process
  that sent the transcription. Never raise the worker count; a restart forgets everything, and the
  buttons survive it by downloading the voice note again.
- **Each sender has a cost limit.** At most `MESSAGES_PER_HOUR` messages an hour per sender (told once
  when over, then ignored for the rest of the hour), `RUNNING_PER_SENDER_MAX` of them running at once, and voice notes up to `VOICE_NOTE_MAX_MINUTES`,
  measured by decoding it with ffmpeg (never by what the file declares) before the transcription is
  paid for, and each action's answer is capped at `ACTION_ANSWER_MAX_TOKENS` ([`limits.py`](./limits.py),
  [`openai_wrapper/models.py`](./openai_wrapper/models.py)).
- **The webhook is shared.** Meta can deliver messages for other numbers too: anything whose
  `metadata.phone_number_id` is not `MOBILE_ID` is ignored
  ([`webhook.py:22`](./webhook.py)), and testing mode forwards to the developer's
  machine only the POSTs addressed to `MOBILE_ID` whose every message (each with a `from`) and status
  is about a sender in `DEBUG_CHAT_IDS` (`only_about_debug_senders` in `app.py`): other users'
  messages never leave production. The webhook refuses bodies over `WEBHOOK_MAX_BYTES` with 413, unread.

## Commands

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # the lock; ffmpeg must be on PATH for audio
flask run                                # dev server on :5000, reads .env (see .env.template)
gunicorn app:app --workers 1 --threads 8 # what Heroku runs
GRAPH_API_TOKEN=x MOBILE_ID=x OPENAI_API_KEY=x APP_SECRET=x python -c "import app"  # the CI smoke test
python -m unittest discover -s tests -t .  # the unit tests (tests/__init__.py sets dummy credentials)
pip install -r requirements-dev.txt && ruff check . && npx --yes jscpd@5.4.2 .  # the quality gate
uv pip compile requirements.in -o requirements.txt --python-version 3.14 --python-platform x86_64-unknown-linux-gnu
```

The last line regenerates the lock after a change to [`requirements.in`](./requirements.in).

## Layout

| Path                                      | What it holds                                                       |
| ----------------------------------------- | ------------------------------------------------------------------- |
| [`app.py`](./app.py)                      | Flask routes: verification, webhook, test webhook, local forwarding |
| [`configs.py`](./configs.py)              | Every environment variable but `OPENAI_API_KEY`, read once          |
| [`message_processor.py`](./message_processor.py) | What a webhook triggers: routing, voice notes, buttons, state |
| [`text_handlers.py`](./text_handlers.py)  | What a text triggers: a typed choice of action, a language request (mixed into `MessageProcessor`) |
| [`whatsapp_messages.py`](./whatsapp_messages.py) | Everything the bot sends to WhatsApp, and WhatsApp's limits |
| [`actions.py`](./actions.py)              | The three actions, their button and menu ids, and what runs them    |
| [`text_format.py`](./text_format.py)      | WhatsApp's markup: bold, and a title over a body                    |
| [`logs.py`](./logs.py)                    | The log lines: one per outcome, senders masked                      |
| [`webhook.py`](./webhook.py)              | What a webhook POST carries for this bot's number                   |
| [`memory.py`](./memory.py)                | `Recent`, `Once` and `RunningLimit`: the capped, thread-safe memory of transcriptions, languages, handled messages and running ones |
| [`limits.py`](./limits.py)                | What one sender may cost: `MESSAGES_PER_HOUR`, `RUNNING_PER_SENDER_MAX`, `VOICE_NOTE_MAX_MINUTES` |
| [`transcription.py`](./transcription.py)  | A voice note to text, in stages: download, measure, convert, transcribe |
| [`translations.py`](./translations.py)    | Every user-facing string in six languages, language detection by number |
| [`stages.py`](./stages.py)                | A voice note's failure, named by the stage it happened in           |
| [`whatsapp_errors.py`](./whatsapp_errors.py) | What a WhatsApp call raises, and the handler that keeps Meta's answer |
| [`openai_wrapper/`](./openai_wrapper/)    | OpenAI calls: transcription, chat, language detection; models and prompts |
| [`scripts/`](./scripts/)                  | Heroku testing-mode toggles and ngrok, run by hand from `scripts/`  |
| [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) | The CI smoke test that gates the deploy              |

More in [`docs/ai/structure.md`](./docs/ai/structure.md).

## The standard

Every change follows the universal code standard:
https://github.com/AntonioVentilii/officina/blob/main/standards/code.md. It is not repeated here;
cite its rules by number and name ("rule 5, one value, one place"). This repository adds only:

- **Strings for people live in [`translations.py`](./translations.py)**, in all six languages at once
  (rule 5). Prompts for the model live in [`openai_wrapper/`](./openai_wrapper/), in English.
- **Model names live only in [`openai_wrapper/models.py`](./openai_wrapper/models.py)**, with their
  price and retirement date in the comment.
- **WhatsApp limits are named constants** at the top of
  [`whatsapp_messages.py`](./whatsapp_messages.py); never a bare 1024 or 20 elsewhere.
- **One log line per outcome**, through `log_outcome` ([`logs.py:13`](./logs.py)):
  senders masked to four digits, never the text of a message or a transcription.
- **Side calls are best effort** (reactions, read receipts, the failure message): a WhatsApp failure
  (`WHATSAPP_ERRORS`) is logged and the call carries on; a bug still raises. The main answer raises,
  so Meta retries, unless part of it is already out (a retry would send it twice).
- **A change to the webhook flow is checked against a real voice note** before merging: the unit
  tests drive the flow with WhatsApp, OpenAI and ffmpeg mocked, so they cannot show a real voice note
  going through ([`docs/ai/testing.md`](./docs/ai/testing.md)).
- **Every webhook POST is signed.** `/webhook` answers 401 unless `X-Hub-Signature-256` matches
  `APP_SECRET` (the "C'Ha Ditt?!" Meta app's secret); `/test/webhook` exists only with
  `TEST_WEBHOOK_ENABLED=true`, never on Heroku.

## Before you change something, read

| You are about to                                  | Read first                                                                 |
| ------------------------------------------------- | -------------------------------------------------------------------------- |
| change anything                                   | [`docs/ai/governance.md`](./docs/ai/governance.md)                         |
| add a module or move code                         | [`docs/ai/structure.md`](./docs/ai/structure.md)                           |
| write a helper, a constant or a string            | [`docs/ai/reusability.md`](./docs/ai/reusability.md)                       |
| handle a message, log, react or reply             | [`docs/ai/patterns.md`](./docs/ai/patterns.md)                             |
| add or reword a message, or a language            | [`docs/ai/workflows/add-message-or-language.md`](./docs/ai/workflows/add-message-or-language.md) |
| add a reply button or change what one does        | [`docs/ai/workflows/add-action.md`](./docs/ai/workflows/add-action.md)     |
| change an OpenAI model or prompt                  | [`docs/ai/workflows/change-openai-model.md`](./docs/ai/workflows/change-openai-model.md) |
| bump a dependency, Python or the Heroku stack     | [`docs/ai/workflows/update-dependencies.md`](./docs/ai/workflows/update-dependencies.md) |
| test or verify a change                           | [`docs/ai/testing.md`](./docs/ai/testing.md)                               |
| open a pull request                               | [`docs/ai/pr-and-ci.md`](./docs/ai/pr-and-ci.md)                           |

## Truth hierarchy

Highest wins: the code on `main`, then CI, then `CODEOWNERS` (none yet), then `docs/ai/**`, then this
file, then tool layers ([`CLAUDE.md`](./CLAUDE.md) and the like). On a contradiction, stop and ask.

## Keep these docs true

A change that adds a pattern, a shared helper, a constant, a convention or a workflow updates the
matching `docs/ai/` page in the same pull request. Which page covers what:
[`docs/ai/governance.md#meta-update-map`](./docs/ai/governance.md#meta-update-map).
