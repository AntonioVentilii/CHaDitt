# Structure

A flat Flask app: fifteen modules at the root and one package. Gunicorn loads `app:app`.

```
app.py                 Flask app and routes, the signature check, testing mode's forwarding, the test route's
                       processor
configs.py             every environment variable but OPENAI_API_KEY, read once (WhatsApp, webhook, testing
                       mode); the OpenAI client reads OPENAI_API_KEY itself
message_processor.py   MessageProcessor: webhook routing, voice notes, buttons, in-memory state
text_handlers.py       TextHandlers, mixed into MessageProcessor: a typed choice of action, a language request
whatsapp_messages.py   WhatsApp: everything the bot sends (text, reactions, buttons, the language menu),
                       its limits, and split_text
actions.py             ACTIONS and their OpenAI calls (ACTION_FUNCTIONS), the button and menu ids (build_reply_id,
                       parse_reply_id) and the media ids they carry, signed per sender (signed_media_id,
                       owned_media_id), run_action, needs_target
text_format.py         WhatsApp's markup: bold, and a title over a body (titled)
logs.py                the log lines: log_outcome, log_statuses, masked, short_id, describe
webhook.py             read_webhook: the messages and statuses of a POST addressed to this bot's number
memory.py              Recent: a capped, thread-safe map (transcriptions, languages); Once: each message id handled
                       once; RunningLimit: how many of one key's messages run at once
limits.py              what one sender may cost: RateLimit (messages an hour), RUNNING_PER_SENDER_MAX, a voice
                       note's length (ffmpeg)
transcription.py       transcribe_voice_note: a voice note to text in stages (download, measure, convert, transcribe)
translations.py        user-facing strings per language, language labels, calling code to language
stages.py              StageError and stage(): a voice note's failure named by its stage; retry_cannot_help
whatsapp_errors.py     what a WhatsApp call raises (MetaError, WHATSAPP_ERRORS) and the wrapper's error handler
openai_wrapper/
  client.py            the one OpenAI client every call shares
  models.py            the OpenAI model names and settings
  prompts.py           long prompts (transcription hint, language detection)
  audio.py             speech_to_text
  chat.py              simple_query and the three text actions (correct, summarize, translate)
  language.py          get_intended_language_iso
scripts/               shell scripts for Heroku testing mode and ngrok, run from inside scripts/
```

## Direction of imports

```
app.py ─┬─▶ configs.py, webhook.py
        └─▶ message_processor.py ─┬─▶ whatsapp_messages.py ─▶ actions.py, configs.py, translations.py,
                                  │                           logs.py, text_format.py, whatsapp_errors.py
                                  ├─▶ actions.py ─▶ configs.py, translations.py, text_format.py, openai_wrapper.chat
                                  ├─▶ text_format.py
                                  ├─▶ text_handlers.py ─▶ actions.py, logs.py, translations.py, webhook.py,
                                  │                       openai_wrapper.language ─▶ openai_wrapper.{client,models,prompts,chat}
                                  ├─▶ logs.py, memory.py, webhook.py, limits.py
                                  ├─▶ transcription.py ─▶ limits.py, stages.py, whatsapp_messages.py, openai_wrapper.audio
                                  ├─▶ stages.py
                                  └─▶ configs.py, translations.py, whatsapp_errors.py
```

- `translations.py`, `configs.py`, `logs.py`, `memory.py`, `limits.py`, `stages.py`, `text_format.py`,
  `webhook.py` and `whatsapp_errors.py` import nothing from the project.
- `openai_wrapper/` knows nothing about WhatsApp or `translations.py`: it takes text and plain
  language names and returns text. Keep it that way, so it can be reused or tested alone.
- `app.py` only wires HTTP to `MessageProcessor`; message logic never goes in a route.
  Its webhook and testing-mode settings, and the test route's `DEBUG_CHAT_IDS`, come from `configs.py`
  too.
- WhatsApp calls go through `WhatsApp` in `whatsapp_messages.py` (`self.whatsapp` on
  `MessageProcessor`), which wraps the `whatsapp-wrapper` package; never through `requests` directly.

## Where new code goes

| New code                                           | Goes in                                                        |
| -------------------------------------------------- | -------------------------------------------------------------- |
| a string a user reads                              | `translations.py`, a key in every language                     |
| a call to OpenAI, or a prompt                      | `openai_wrapper/` (short prompts inline in `chat.py`, long ones in `prompts.py`) |
| a model name or model setting                      | `openai_wrapper/models.py`                                     |
| an environment variable                            | `configs.py`, and `.env.template`                              |
| a new kind of incoming message, or a new button    | `MessageProcessor` in `message_processor.py` (see `workflows/`); what a text triggers, `TextHandlers` in `text_handlers.py` |
| a new message the bot sends, or a WhatsApp limit   | `WhatsApp` in `whatsapp_messages.py`                           |
| a pure helper on button ids or actions             | `actions.py`; on log lines, `logs.py`                          |
| an HTTP route                                      | `app.py`                                                       |

Every Python file stays within `MAX_LINES` (`ci.yml`; the quality gate fails over it): when one gets
close, split it by purpose the way `message_processor.py` was split, in its own pull request. A part of
`MessageProcessor` that needs its state goes in a mixin of its own module, as `TextHandlers` did.
