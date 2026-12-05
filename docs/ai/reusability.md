# Reusability catalog

Everything shared that already exists. Search here before writing a helper, a constant or a string
(rule 4 of the standard), and add a line here when you add one.

## Log lines (`logs.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `masked(sender)`             | 4    | Last four digits of a WhatsApp id, for logs |
| `short_id(message_id)`       | 9    | Last eight characters of a message id, for logs |
| `log_outcome(kind, message, ...)` | 13   | The one log line per outcome, with elapsed time |
| `log_statuses(statuses)`     | 19   | One log line per delivery status, with Meta's error codes |
| `describe(e)`                | 25   | `Type: message` of an exception, for logs |

## Actions (`actions.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `ACTION_FUNCTIONS`           | 21   | Each action's OpenAI call, taking the text and the target language; `ACTIONS` is its keys |
| `needs_target(action, target)` | 74 | Whether the action must first ask for a target language (the menu) |
| `signed_media_id(owner, media_id)` | 39 | A media id with a tag that binds it to the sender a reply id is sent to |
| `owned_media_id(owner, signed)` | 44 | The media id a tapped reply id carries if signed for its sender, else '' |
| `build_reply_id(action, media_id, target)` | 52 | The id of a button, or of a translation menu row when `target` is given |
| `parse_reply_id(reply_id)`   | 59   | `(action, target language, media id)` of a button or menu row id |
| `translation_languages(iso)` | 68   | Language name to translate into, and the fallback when already in it |
| `run_action(action, text, target)` | 79   | Runs an action's OpenAI call; an unknown name or an empty answer raises |
| `action_title(action, target, language)` | 89 | The bold first line of an action's answer, with a translation's language |
| `action_from_typed_choice(text)` | 95   | `1`, `2`, `3` typed in reply to a transcription, as an action |

## Sending to WhatsApp (`whatsapp_messages.py`)

| Name                                    | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `sent_message_id(answer)`               | 25   | The id Meta gives a message the bot sent, from its answer |
| `split_text(text, limit)`               | 30   | Cuts a text into WhatsApp-sized pieces at a line break or a space |
| `WhatsApp(reply_prefix)`                | 46   | The bot's number: `self.whatsapp` on `MessageProcessor` |
| `prefixed(text)`                        | 54   | A text with the `reply_prefix` (the test route's) that starts all the bot sends |
| `download_media(media_id)`              | 57   | A voice note to a local file |
| `send_reaction`, `mark_as_read`         | 67   | Best-effort side calls |
| `send_text(to, text, reply_to, sent)`   | 79   | Text reply, split and chained when long; returns the ids, and collects them in `sent` as they go |
| `send_interactive(to, reply_to, interactive)` | 91   | An interactive message (buttons or list); returns its id |
| `send_buttons(...)`                     | 100   | Body with one reply button per action |
| `send_language_menu(...)`               | 112   | List of languages to translate into |
| `send_transcription(...)`               | 128  | Transcription with buttons, split when longer than a button body; returns the ids and whether all went out |

## Reading a webhook (`webhook.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `message_context_id(message)` | 8 | The id of the message a message replies to, None if none |
| `sender_wa_id(message, contacts)` | 1 | The sender's WhatsApp id: Meta's one contact, else the message's `from` |
| `read_webhook(data, mobile_id)` | 13 | The messages and statuses of a POST for this number, how many of its changes were addressed to another phone number, and how many messages had no `from` |

## Memory (`memory.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `Recent(size)`               | 7    | A capped, thread-safe map: `set` and `get`, keeping the `size` most recent keys |
| `Once(size)`                 | 33   | Each key handled by one thread, once: `claim` ('claimed', 'running' or 'finished'), `finish`, `release`; running keys are never forgotten |
| `RunningLimit(limit)`        | 63    | At most `limit` of each key running at once: `enter` (False when full) and `leave` |

## Text markup (`text_format.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `bold(text)`                 | 4    | WhatsApp's bold                                                              |
| `titled(title, body)`        | 8    | A title line, a blank line, then the body                                    |

## Cost limits (`limits.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `VoiceNoteTooLong`           | 29   | A voice note over `VOICE_NOTE_MAX_MINUTES`, with its length                  |
| `audio_seconds(path)`        | 35   | How much audio a file holds, decoded (up to just past the limit) by the ffmpeg the conversion uses |
| `check_voice_note_length(seconds)` | 50 | Raises `VoiceNoteTooLong` over the limit                               |
| `RateLimit(limit, window, senders_kept)` | 55 | Per sender, at most `limit` messages in any `window`, each message id counted once: `check(sender, message_id)` answers `ALLOWED`, `LIMITED` (once, marked under the lock) or `STILL_LIMITED`; `untell(sender)` when the warning failed to go out |

## Transcription (`transcription.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `transcribe_voice_note(whatsapp, media_id)` | 13 | Download, measure, convert to mp3, transcribe; a failure names its stage, deletes the audio files |

## Stages of a voice note (`stages.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `DOWNLOAD`, `MEASURE`, `CONVERT`, `TRANSCRIBE`, `REPLY` | 7 | The stage names, in order                                       |
| `StageError`                 | 10   | A voice note's failure, named by the stage it happened in; the cause chained |
| `stage(name)`                | 19   | Context manager that turns a failure inside into a `StageError`              |
| `FILE_ERRORS`                | 29   | The errors a voice note's own file causes, by stage                          |
| `FFMPEG_STOPPED_EXIT`        | 32   | ffmpeg's exit when a signal stops it (a dyno restart): not the file's fault   |
| `retry_cannot_help(e)`       | 35   | Whether a `StageError` comes from the voice note's own file (`FILE_ERRORS`), so a retry cannot help |

## Errors of WhatsApp calls (`whatsapp_errors.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `MEDIA_GONE_STATUSES`        | 8    | Graph's statuses for a media id it no longer has                             |
| `MetaError`                  | 11    | What `raise_with_meta_error` raises when Meta refuses a call, with its `status` |
| `MediaGone`                  | 19    | `download_media`'s error when WhatsApp no longer has the voice note          |
| `WHATSAPP_ERRORS`            | 24   | What a WhatsApp call raises: `MetaError` or a `requests` error               |
| `raise_with_meta_error`      | 27   | `WhatsAppAPI` error handler that keeps Meta's answer                         |

## Text handlers (`text_handlers.py`, mixed into `MessageProcessor`)

| Method                                  | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `process_text(message, wa_id)`          | 18   | Routes a text: a typed choice, or a language request            |
| `process_typed_choice(message, wa_id)`  | 28   | A typed 1, 2 or 3 as its action; any other text, `choice_not_recognized` |
| `process_language_request(message, wa_id)` | 39 | Sets the sender's language to the one a text asks for |

## `MessageProcessor` methods

| Method                                  | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `get_/set_user_language`                | 56   | A sender's language, defaulting to the one of their number |
| `get_/set_user_transcription`           | 62   | A transcription by the id of a message that shows it |
| `process_message(message, wa_id)`       | 81   | Handles one message once: filters, the retry guard, the rate limit, then `dispatch`; False while another thread still handles it |
| `within_rate_limit(message, wa_id)`     | 114  | Whether the sender is within the hour's limit; tells them once when not |
| `dispatch(message, wa_id)`              | 129   | Hands a message, by type, to its `process_*` method             |
| `transcribe(media_id)`                  | 208  | `transcribe_voice_note` with the processor's `WhatsApp` |
| `answer_too_long(...)`                  | 153  | Logs, reacts ❌ and answers `voice_note_too_long` |
| `answer_action_failed(...)`             | 159  | A button's failure: `answer_too_long` for a voice note too long, else `action_failed` |
| `send_translation_menu(...)`            | 229  | Asks which language to translate into, keeping the transcription |
| `reply_with(to, reply_to, language, key)` | 144   | Replies with one message of `translations.py` |
| `answer_context_not_found(...)`         | 148   | Logs and answers a reply whose transcription and voice note are gone |
| `send_failure(...)`                     | 279  | Best effort: tells the sender something failed (`action_failed` unless another key is given) |
| `transcribe_again(...)`                 | 211  | A wiped transcription from the voice note again; '' when WhatsApp no longer has it |

## Module level of `message_processor.py`

| Name                                    | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `StillHandling`                         | 33   | Raised when a message of the POST is still running elsewhere: the route answers 503 |

## Constants

| Name                                         | Where                                  | Meaning                                   |
| -------------------------------------------- | -------------------------------------- | ----------------------------------------- |
| `PROCESSING_`, `WORKING_`, `DONE_`, `FAILED_REACTION` | `message_processor.py:17`     | The progress emojis                       |
| `BUTTONS_BODY_MAX_CHARS`, `BUTTON_TITLE_MAX_CHARS`, `LIST_ROW_TITLE_MAX_CHARS`, `TEXT_BODY_MAX_CHARS` | `whatsapp_messages.py:12` | WhatsApp limits |
| `META_ERROR_BODY_MAX_CHARS`                  | `whatsapp_errors.py:4`                 | How much of Meta's error to keep          |
| `FALLBACK_TRANSLATION_LANGUAGE`              | `actions.py:11`                         | Target when the text is already in the default language |
| `MESSAGES_ENDPOINT`                          | `whatsapp_messages.py:22`              | Graph API endpoint outgoing messages are posted to |
| `TRANSCRIPTIONS_KEPT`, `HANDLED_MESSAGES_KEPT`, `LANGUAGES_KEPT` | `message_processor.py:25` | How much the process remembers |
| `ALLOWED`, `LIMITED`, `STILL_LIMITED`        | `limits.py:21`                         | What `RateLimit.check` answers            |
| `RUNNING_PER_SENDER_MAX`                     | `limits.py:13`                          | How many of one sender's messages run at once |
| `MESSAGES_PER_HOUR`, `VOICE_NOTE_MAX_MINUTES` | `limits.py:11`                         | What one sender may cost                  |
| `SENDERS_KEPT`, `HOUR_SECONDS`               | `limits.py:16`                         | How many senders the rate limit remembers; its window |
| `MINUTE_SECONDS`, `VOICE_NOTE_MAX_SECONDS`   | `limits.py:18`                         | A minute in seconds, and the voice-note limit in seconds |
| `IGNORED_TYPES`                              | `message_processor.py:30`              | Message types that get no answer          |
| `DEBUG_REPLY_PREFIX`                         | `message_processor.py:23`              | Starts every reply on the test route      |
| `FFMPEG_DECODED_TIME`, `DECODE_MARGIN_SECONDS`, `FFMPEG_TIMEOUT_SECONDS` | `limits.py:22` | Measuring a voice note by decoding it |
| `ACTIONS`                                    | `actions.py:26`                        | The reply buttons, in order               |
| `MEDIA_TAG_SEPARATOR`, `MEDIA_TAG_LENGTH`     | `actions.py:31`                         | How a media id carries its sender's tag   |
| `REPLY_ID_SEPARATOR`                         | `actions.py:27`                        | Between the parts of a button or row id   |
| `MENU_ROW_ID_PARTS`                          | `actions.py:29`                        | How many parts a menu row's id has        |
| `TRANSLATE`                                  | `actions.py:14`                        | The action that asks for a language first |
| `REPLY_BUTTONS_MAX`, `LIST_ROWS_MAX`         | `whatsapp_messages.py:19`              | The most reply buttons and list rows WhatsApp allows on a message (tested against `ACTIONS` and `LANGUAGES`) |
| `CLAIMED`, `RUNNING`, `FINISHED`             | `memory.py:30`                         | What `Once.claim` answers                 |
| `LANGUAGE_ANSWER_MAX_TOKENS`                 | `openai_wrapper/language.py:6`         | Room for the language code in the answer  |
| `WEBHOOK_MAX_BYTES`                          | `app.py:16`                            | The largest webhook body read; a larger one gets 413 |
| `SIGNATURE_HEADER`, `SIGNATURE_PREFIX`       | `app.py:22`                            | Meta's webhook signature header           |
| `TEST_PROCESSOR_LOCK`                        | `app.py:34`                            | Builds the test route's processor once across threads |
| `LOCAL_DEV_TIMEOUT_SECONDS`, `LOCAL_DEV_ANSWER_WAIT_SECONDS` | `app.py:24` | How long a forward to the developer's machine may take to connect and to answer; a late answer counts as delivered |
| `DEFAULT_LANGUAGE`                           | `translations.py:149`                  | `it`                                      |
| `LANGUAGES`                                  | `translations.py:158`                  | Every supported language, in menu order: its English `name` (for prompts) and its `label` (how it names itself, with a flag) |
| `COUNTRY_CALLING_CODE_LANGUAGES`             | `translations.py:172`                  | Calling code to language                  |
| `LONGEST_CALLING_CODE`                       | `translations.py:191`                  | Where `language_for_wa_id` starts looking |
| `TRANSCRIPTION_MODEL`, `CHAT_MODEL`, `CHAT_REASONING_EFFORT` | `openai_wrapper/models.py:6` | OpenAI settings                  |
| `ACTION_ANSWER_MAX_TOKENS`                   | `openai_wrapper/models.py:12`          | The longest answer an action may write    |
| `ISO_CODE_LENGTH`                            | `openai_wrapper/language.py:4`         | Length of an ISO 639-1 code               |
| `TRANSCRIPTION_TIMEOUT_SECONDS`, `TRANSCRIPTION_MAX_RETRIES` | `openai_wrapper/client.py:9` | A transcription's own timeout, sized for the longest voice note, and no retry |
| `OPENAI_TIMEOUT_SECONDS`, `OPENAI_MAX_RETRIES` | `openai_wrapper/client.py:5`         | How long an OpenAI call may take, and its retries |
| `GRAPH_API_TOKEN`, `MOBILE_ID`, `DEBUG_CHAT_IDS` | `configs.py:25`                     | WhatsApp settings                         |
| `WEBHOOK_VERIFY_TOKEN`, `APP_SECRET`         | `configs.py:30`                        | Webhook verification and signature check  |
| `IS_TESTING`, `LOCAL_DEV_URL`, `TEST_WEBHOOK_ENABLED` | `configs.py:36`               | Testing mode                              |
| `TRUE_VALUES`                                | `configs.py:9`                         | What `env_flag` reads as true             |
| `env_flag(name)`                             | `configs.py:12`                        | A true/false environment variable         |
| `required(name)`                             | `configs.py:16`                        | A variable the app cannot start without (`GRAPH_API_TOKEN`, `MOBILE_ID`, `APP_SECRET`) |

## Strings and languages (`translations.py`)

- `localized_messages` (line 3): every user-facing string, keyed by language then by message key.
  Keys: `unsupported_content`, `changed_language`, `language_not_supported`,
  `header`, `actions_prompt`, `<action>_button`, `<action>_header`, `translate_menu_prompt`,
  `translate_menu_button`, `translate_menu_section`, `choice_not_recognized`, `context_not_found`,
  `action_failed`, `empty_transcription`, `voice_note_unreadable`, `too_many_messages`,
  `voice_note_too_long`.
- `language_name(iso)` (line 202): the English name of a language, for a prompt.
- `get_localized_message(iso, key, **kwargs)` (line 207): a string in a language, falling back to
  the default language; raises on an unknown key.
- `language_for_wa_id(wa_id)` (line 194): a sender's language from the longest matching calling code.
- `check_supported_language(iso, current_language)` (line 215): whether a requested language is
  supported, with the reply to send.

## HTTP (`app.py`)

| Name                               | Line | What it does                                                           |
| ---------------------------------- | ---- | ---------------------------------------------------------------------- |
| `build_test_message_processor()`   | 37   | Builds the test route's processor (cached; call `test_message_processor`) |
| `test_message_processor()`         | 42   | The test route's processor, built once on first use, under `TEST_PROCESSOR_LOCK` |
| `only_about_debug_senders(data)`   | 49   | Whether a POST may go to the developer's machine: every change for `MOBILE_ID`, every message from and status to a `DEBUG_CHAT_IDS` sender |
| `forward_to_local_dev(req)`        | 58   | Best-effort forward of a signed POST to the developer's machine        |
| `has_valid_signature(req)`         | 75   | Checks Meta's `X-Hub-Signature-256` against `APP_SECRET`               |
| `require_valid_signature(req)`     | 84   | 401 unless the signature is valid                                      |
| `still_handling(e)`                | 89   | The route's answer to `StillHandling`: 503, so Meta tries again later  |

## OpenAI (`openai_wrapper/`)

| Function                                         | What it does                                     |
| ------------------------------------------------ | ------------------------------------------------ |
| `client` (`client.py:13`)                        | The shared OpenAI client                         |
| `speech_to_text(path)` (`audio.py:6`)            | Transcribes an audio file                        |
| `simple_query(prompt, text, max_completion_tokens)` (`chat.py:5`) | One system prompt plus the text, returns the answer |
| `correct_text`, `summarize_text`, `translate_text` (`chat.py:21`) | The three actions             |
| `get_intended_language_iso(text)` (`language.py:13`) | The ISO code of the language a text asks for; `NoLanguageCode` when the answer has none |
| `NoLanguageCode` (`language.py:9`)               | The model's answer held no language code         |

## From `whatsapp-wrapper`

`WhatsAppAPI` (send text, reaction, mark as read, get media, and `post_request` for
the interactive messages it has no method for), `MessageObject` (the base of every outgoing message) and `audio_utilities.convert_audio_to_mp3` and `get_ffmpeg_path` (ffmpeg). The
package is Antonio's (AntonioVentilii/whatsapp-wrapper): a missing WhatsApp feature is added there
and released, not reimplemented here.
