# Patterns

The patterns the code uses today, with an example of each. Follow them; the anti-patterns at the
end are in the code but must not be copied.

## Handling a webhook

- One entry point, `MessageProcessor.process_webhook_post_request`
  ([`message_processor.py:69`](../../message_processor.py)). `read_webhook`
  ([`webhook.py:13`](../../webhook.py)) reads every entry, change and message of the POST and drops
  the changes for other phone numbers, and the messages with no `from`: Meta leaves it out for a sender who
  uses a WhatsApp username, and the bot answers phone numbers only. Delivery statuses are logged.
- Each message goes through `process_message`: senders outside `only_senders` (the
  test route's) and the types in `IGNORED_TYPES` (reactions, system notices) get nothing. Meta resends
  a message it got no 200 for in time, and Heroku's router gives up after 30 s while the thread goes
  on: a message already handled is skipped, and one another thread is still handling makes the route
  answer 503 (`StillHandling`), so Meta tries again later and a failure of that thread is not lost.
  At most `RUNNING_PER_SENDER_MAX` of one sender's messages run at once (`RunningLimit`): one more is
  let go with a 503, so no sender can hold every thread.
  A sender (their canonical `wa_id`) over `MESSAGES_PER_HOUR` is told once (`too_many_messages`) and
  then gets nothing for the rest of the hour (`within_rate_limit`); a message Meta sends again is
  counted once, and a warning that failed to go out is sent again on the retry. Then the message is
  marked read and `dispatch` hands it, by `message['type']`, to one `process_*` method.
- Each `process_*` method reads `recipient_id`, `message_id` and the sender's language at its top,
  starts a timer, and ends in one outcome log line. Example: `process_audio`
  ([`message_processor.py:168`](../../message_processor.py)). One exception, `process_typed_choice`
  ([`text_handlers.py:28`](../../text_handlers.py)): a typed reply that names an action
  leaves its outcome to `process_action`. `process_text` only routes a text: to
  `process_typed_choice` when it replies to a transcription (one in memory, or any message when the text
  is a 1, 2 or 3), else to `process_language_request`, quoting another message or not.
- A title over a body (a transcription, an action's answer) is `titled(bold(...), body)` of
  [`text_format.py`](../../text_format.py); never write the markup by hand.
- The route always answers `{'success': True}` when the handler returns. An exception becomes a 500,
  which makes Meta retry: raise only when a retry could help (the transcription), not for side calls.
  A message whose handling raised is let go, so the retry handles it again.

## Replies

- Every answer is a reply to a message (`reply_to`), so the chat shows what it answers.
- Text goes through `send_text` ([`whatsapp_messages.py:79`](../../whatsapp_messages.py)), which
  splits at WhatsApp's `TEXT_BODY_MAX_CHARS` and chains the pieces as replies. A reply that is one message
  of `translations.py` goes through `reply_with(to, reply_to, language, key)`
  ([`message_processor.py:144`](../../message_processor.py)).
- Interactive messages (buttons, list) go through `send_interactive`
  ([`whatsapp_messages.py:91`](../../whatsapp_messages.py)), which wraps an `interactive` dict in
  `MessageObject(...).base_data` and posts it with the wrapper's public `post_request`:
  `send_buttons` ([`whatsapp_messages.py:100`](../../whatsapp_messages.py)),
  `send_language_menu` ([`whatsapp_messages.py:112`](../../whatsapp_messages.py)). Every title is
  checked against the named limits by `tests/test_translations.py`; the menu's are also cut at send time.
- A button id encodes what is needed to act without memory: `'<action>:<media id>'`, and for a menu
  row `'translate:<iso>:<media id>'`. `build_reply_id` ([`actions.py:52`](../../actions.py)) writes
  both and `parse_reply_id` ([`actions.py:59`](../../actions.py)) reads them back; never format an
  id by hand. The media id is signed for the sender it is sent to (`signed_media_id`), and a tap uses it
  only when the signature matches its sender (`owned_media_id`): a forged or another sender's id can
  read a transcription still in memory, never download a voice note. The signature is keyed with
  `APP_SECRET`: rotating Meta's app secret leaves every button already sent unsigned, so after the next
  restart those taps answer `context_not_found`.
- Every text the bot sends starts with the `reply_prefix` of its `WhatsApp`
  ([`whatsapp_messages.py:46`](../../whatsapp_messages.py)): `send_text` adds it to every piece of a
  split text and `send_interactive` to the body, so it comes before the transcription's header and on
  the buttons and the menu too. It is empty in production and `*DEBUG*: ` on the test route.
- The test route has its own `MessageProcessor`, built on first use by `test_message_processor`
  ([`app.py:42`](../../app.py)) with a reply prefix and `DEBUG_CHAT_IDS` as its only senders. A
  difference between the two routes is a setting of the processor, never a flag passed down the calls.

## Progress feedback

Reactions on the user's message, never extra text: 👂 while transcribing, ⏳ while a button's action
runs, ✅ when done, ❌ on failure (`*_REACTION` constants,
[`message_processor.py:17`](../../message_processor.py)).

## State

On `MessageProcessor` ([`message_processor.py:38`](../../message_processor.py)): three capped,
thread-safe maps of `memory.py`, the senders' chosen languages and the transcriptions (`Recent`) and
the handled message ids (`Once`), plus the `RateLimit` of `limits.py`, which keeps each sender's last
hour of messages for the most recent senders, and `running_per_sender` (`RunningLimit` of `memory.py`),
which lets at most `RUNNING_PER_SENDER_MAX` of one sender's messages run at once. Languages and
transcriptions are read and written only through `get_/set_user_language` and
`get_/set_user_transcription`. Transcriptions are keyed by the id of every message a reply can point
to (the transcription, the buttons, the menu), and by the voice note's own id as soon as it is
transcribed, so Meta's retry of a failed reply reuses it.
When a lookup misses, the voice note is downloaded and transcribed again (`transcribe_again`,
[`message_processor.py:211`](../../message_processor.py)); only when WhatsApp no longer has it
(`MediaGone`: Graph answers 400 or 404 for its media id) is the user asked to send it again, and any
other download failure is `action_failed`, since a second tap may work. No database, no files.

## Errors

- Side calls are best effort: `send_reaction`, `mark_as_read`
  ([`whatsapp_messages.py:67`](../../whatsapp_messages.py)) and `send_failure`
  ([`message_processor.py:279`](../../message_processor.py)) catch `WHATSAPP_ERRORS`, print and carry
  on. A bug (any other exception) still raises.
- WhatsApp errors keep Meta's answer through `raise_with_meta_error`
  ([`whatsapp_errors.py:27`](../../whatsapp_errors.py)), which raises `MetaError`.
- No WhatsApp call waits forever: `whatsapp-wrapper` (0.1.8 and later) gives up after its
  `REQUEST_TIMEOUT_SECONDS` without an answer and raises `requests.Timeout`, one of
  `WHATSAPP_ERRORS`, so a stalled download frees its thread and Meta's retry handles the message.
- Catch the narrowest type that can happen: `WHATSAPP_ERRORS` around a WhatsApp call, `OpenAIError`
  around an OpenAI one. A voice note's failure arrives as a `StageError`, whatever its
  stage raised; only the outer catch of a button takes `Exception`, because a failed download in
  `whatsapp-wrapper` raises a bare `Exception` and the user must hear of any failure, and it says so
  in a comment.
- A failure in a button's action reacts ❌ and tells the user with `action_failed`, then returns. An
  empty answer from the model is such a failure (`run_action` raises), never a bare title.
- Once part of a reply is out, its failure is not raised: Meta's retry would send it again. A long
  transcription whose later piece or buttons fail keeps what it sent (`send_transcription`, through
  `send_text`'s `sent`, says it is not whole): the voice note gets ❌, not ✅, the outcome is
  `sent in part`, and a typed 1, 2 or 3 still works on what was sent.
- A tap whose action the bot never sent is dropped (`unknown action`) before anything is downloaded
  or paid for.
- An empty transcription gets ❌ and `empty_transcription`; a language answer with no code raises
  `NoLanguageCode` and gets `action_failed`.
- A voice note that fails on its own file (`FILE_ERRORS`: ffmpeg cannot decode it at `MEASURE` or
  refuses it at `CONVERT`, or OpenAI refuses it at `TRANSCRIBE` with a 400, as for audio under 0.1 s)
  gets ❌ and `voice_note_unreadable` (record it again) instead of a raise: the same file fails the same
  way, so Meta's retry cannot help (`retry_cannot_help`). Other failures still raise, a missing ffmpeg,
  an ffmpeg timeout and an ffmpeg stopped by a signal (`FFMPEG_STOPPED_EXIT`, as on a dyno restart)
  included: those are the dyno's, and a retry may pass.
- Errors are described for logs with `describe(e)` ([`logs.py:25`](../../logs.py)).
- A voice note over `VOICE_NOTE_MAX_MINUTES` is measured right after the download and answered with
  `voice_note_too_long` and ❌, before it is converted or paid for (`VoiceNoteTooLong`, `limits.py`).
  It is measured by decoding it, up to just past the limit: a header or a tag can claim any length.
- Only a transcription that has words is kept: an empty one is never reused by a retry.
- Handling a voice note runs in stages (`DOWNLOAD`, `MEASURE`, `CONVERT`, `TRANSCRIBE`, `REPLY`, named once in
  `stages.py`), each inside `with stage(name):` ([`stages.py:19`](../../stages.py)), which turns any
  failure into a `StageError` naming the stage; the outcome line is `failed at <stage>`.

## Logs

`print`, one line per outcome, through `log_outcome`
([`logs.py:13`](../../logs.py)):
`[kind] …1234 …abcdef12 outcome 1.2s detail`. The kind is `audio`, `text`, `retranscribe`, an action
name, `button` for a tap on an action the bot never sent, `status`, or the message's type for a message filtered before its handler (`[reaction] … ignored`,
`[image] … unsupported`). A `received` line with no outcome line after it means a hang. Senders go through
`masked`, message ids through `short_id`; message text never reaches the logs. On Heroku the lines
end up in `heroku logs` and the Papertrail add-on.

## OpenAI

- Text actions go through `simple_query` ([`openai_wrapper/chat.py:5`](../../openai_wrapper/chat.py)):
  a system prompt plus the text, with the model and reasoning effort from `models.py`.
- Prompts ask the model to keep the text's language and to reply with the result only.
- Every call uses the one `client` of [`openai_wrapper/client.py`](../../openai_wrapper/client.py);
  never build another `OpenAI()`. Chat calls time out after `OPENAI_TIMEOUT_SECONDS` and retry once, so
  a stuck call cannot hold a gunicorn thread for long. A transcription takes `client.with_options` with
  `TRANSCRIPTION_TIMEOUT_SECONDS`, sized for the longest voice note, and `TRANSCRIPTION_MAX_RETRIES`
  (none): Meta's redelivery is the retry, and an SDK retry would pay for the same audio twice.
- An empty answer (`content` is `None`) comes back as `''`, never as an exception.

## Anti-patterns in the code (do not copy)

- None known. The quality gate ([`pr-and-ci.md`](./pr-and-ci.md#the-quality-gate)) keeps the
  limits; add here what it cannot catch.
