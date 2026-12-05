# Testing

Unit tests live in [`tests/`](../../tests/), written with the standard library's `unittest` (no new
dependency), and CI runs them: `python -m unittest discover -s tests -t . -v`. `tests/__init__.py`
sets dummy credentials, so `app` imports without a `.env`. They cover the webhook signature check,
the forwarding to a developer's machine in testing mode and the `/test/webhook` gate
(`test_webhook_signature.py`), which errors are caught where and what the sender is then told, such
as `voice_note_unreadable` for a voice note that can never be transcribed (`test_errors.py`), the stages
of a voice note (`test_stages.py`), how a webhook is read, a text routed and a message handled once
(`test_webhook.py`), what a reply does when it fails partway or comes back empty
(`test_partial_failures.py`), the cost limits (`test_limits.py`), the languages and their messages
(`test_translations.py`), the OpenAI client's limits and an empty answer (`test_openai_wrapper.py`),
and the pure helpers (`test_helpers.py`:
`split_text`, `parse_reply_id`, `action_title`, `action_from_typed_choice`, `language_for_wa_id`,
`masked`, `short_id`, `retry_cannot_help`). A new pure helper gets its tests there, in the same pull
request. `test_helpers.py` also holds the builders other test files import: `openai_refusal` (OpenAI's
400) and `failed_at` (a `StageError` with its cause).

## The CI smoke test

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), job `smoke-test`, runs on every pull
request and on `main`, and Heroku waits for it before deploying:

1. Install the locked requirements on the Python of `.python-version`, with ffmpeg.
2. `import app` with dummy credentials, the way gunicorn loads it.
3. Run the unit tests.
4. Generate an ogg/opus voice note, measure it with `audio_seconds` (the real ffmpeg, which the unit
   tests mock), also one whose tag claims a shorter length, and convert it to mp3 with
   `convert_audio_to_mp3`.

Run the same locally before a pull request:

```bash
GRAPH_API_TOKEN=x MOBILE_ID=x OPENAI_API_KEY=x APP_SECRET=x python -c "import app"
python -m unittest discover -s tests -t .
```

## Checking a change by hand

A change to how messages are handled is checked with a real message before it merges, and the pull
request says what was checked.

- **Pure logic or prompts:** call the function from a Python shell with the real OpenAI key exported, or
  `import configs` first so it loads `.env` (as PR #12 did for language detection and a correction).
- **The webhook flow:** run `flask run`, expose it with `scripts/start_ngrok.sh`, then turn on testing
  mode with `scripts/turn_on_testing.sh` (asks for the ngrok URL; production then forwards to
  `/test/webhook` here, with Meta's signature, only the webhooks for this bot's number whose every
  message and status is about a sender in `DEBUG_CHAT_IDS`; other users' and the other app's never
  leave production). The local `.env` needs the same
  `APP_SECRET` as production and `TEST_WEBHOOK_ENABLED=true`, or the route answers 404 or 401.
  Only senders in `DEBUG_CHAT_IDS` are answered, and everything the bot sends them starts with
  `*DEBUG*: ` (texts, the transcription, the buttons' and the menu's body). Always run `scripts/turn_off_testing.sh` afterwards: testing mode left on in
  production forwards to a dead URL. Both scripts write to the production app, so ask first.
- **After a merge:** `heroku ps -a axtwo-chaditt` shows `web.1: up`, `GET /` answers 200
  `Audio Transcription Running`, and a voice note gets 👂, the transcription, then ✅.
