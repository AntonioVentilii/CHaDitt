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
| `build_reply_id(action, media_id, target)` | 18 | The id of a button, or of a translation menu row when `target` is given |
| `parse_reply_id(reply_id)`   | 25   | `(action, target language, media id)` of a button or menu row id |
| `translation_languages(iso)` | 34   | Language name to translate into, and the fallback when already in it |
| `run_action(action, text, target)` | 40   | Dispatches an action name to its OpenAI function; an empty answer raises |
| `action_title(action, target, language)` | 55 | The bold first line of an action's answer, with a translation's language |
| `action_from_typed_choice(text)` | 61   | `1`, `2`, `3` typed in reply to a transcription, as an action |

## Sending to WhatsApp (`whatsapp_messages.py`)

| Name                                    | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `split_text(text, limit)`               | 21   | Cuts a text into WhatsApp-sized pieces at a line break or a space |
| `WhatsApp(reply_prefix)`                | 37   | The bot's number: `self.whatsapp` on `MessageProcessor` |
| `prefixed(text)`                        | 45   | A text with the `reply_prefix` (the test route's) that starts all the bot sends |
| `is_banned(sender)`                     | 48   | Whether the wrapper's ban list has the sender |
| `download_media(media_id)`              | 51   | A voice note to a local file |
| `send_reaction`, `mark_as_read`         | 61   | Best-effort side calls |
| `send_text(to, text, reply_to, sent)`   | 73   | Text reply, split and chained when long; returns the ids, and collects them in `sent` as they go |
| `send_interactive(to, reply_to, interactive)` | 85   | An interactive message (buttons or list); returns its id |
| `send_buttons(...)`                     | 94   | Body with one reply button per action |
| `send_language_menu(...)`               | 106   | List of languages to translate into |
| `send_transcription(...)`               | 122  | Transcription with buttons, split when longer than a button body |

## Reading a webhook (`webhook.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `sender_wa_id(message, contacts)` | 1 | The sender's WhatsApp id: Meta's one contact, else the message's `from` |
| `read_webhook(data, mobile_id)` | 8 | The messages and statuses of a POST for this number, and how many of its changes were addressed to another phone number |

## Memory (`memory.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `Recent(size)`               | 5    | A capped, thread-safe map: `set` and `get`, keeping the `size` most recent keys |
| `Once(size)`                 | 26   | Each key handled by one thread, once: `claim` ('claimed', 'running' or 'finished'), `finish`, `release`; running keys are never forgotten |

## Cost limits (`limits.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `VoiceNoteTooLong`           | 18   | A voice note over `VOICE_NOTE_MAX_MINUTES`, with its length                  |
| `audio_seconds(path)`        | 24   | How long an audio file plays, read from the ffmpeg the conversion uses (`get_ffmpeg_path`) |
| `check_voice_note_length(seconds)` | 35 | Raises `VoiceNoteTooLong` over the limit                               |
| `RateLimit(limit, window, senders_kept)` | 40 | Per sender, at most `limit` messages in any `window`, each message id counted once: `check(sender, message_id)` says 'allowed', 'limited' or 'still limited'; `told(sender)` once the sender was warned |

## Transcription (`transcription.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `transcribe_voice_note(whatsapp, media_id)` | 12 | Download, measure, convert to mp3, transcribe; a failure names its stage, deletes the audio files |

## Stages of a voice note (`stages.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `DOWNLOAD`, `MEASURE`, `CONVERT`, `TRANSCRIBE`, `REPLY` | 4 | The stage names, in order                                       |
| `StageError`                 | 7    | A voice note's failure, named by the stage it happened in; the cause chained |
| `stage(name)`                | 16   | Context manager that turns a failure inside into a `StageError`              |

## Errors of WhatsApp calls (`whatsapp_errors.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `MEDIA_GONE_STATUSES`        | 8    | Graph's statuses for a media id it no longer has                             |
| `MetaError`                  | 11    | What `raise_with_meta_error` raises when Meta refuses a call, with its `status` |
| `MediaGone`                  | 19    | `download_media`'s error when WhatsApp no longer has the voice note          |
| `WHATSAPP_ERRORS`            | 24   | What a WhatsApp call raises: `MetaError` or a `requests` error               |
| `raise_with_meta_error`      | 27   | `WhatsAppAPI` error handler that keeps Meta's answer                         |

## `MessageProcessor` methods

| Method                                  | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `get_/set_user_language`                | 51   | A sender's language, defaulting to the one of their number |
| `get_/set_user_transcription`           | 57   | A transcription by the id of a message that shows it |
| `process_message(message, wa_id)`       | 74   | Handles one message once: filters, the retry guard, the rate limit, then `dispatch`; False while another thread still handles it |
| `within_rate_limit(message, wa_id)`     | 103  | Whether the sender is within the hour's limit; tells them once when not |
| `StillHandling`                         | 32   | Raised when a message of the POST is still running elsewhere: the route answers 503 |
| `dispatch(message, wa_id)`              | 115   | Hands a message, by type, to its `process_*` method             |
| `transcribe(media_id)`                  | 190  | `transcribe_voice_note` with the processor's `WhatsApp` |
| `answer_too_long(...)`                  | 139  | Logs, reacts ❌ and answers `voice_note_too_long` |
| `answer_action_failed(...)`             | 145  | A button's failure: `answer_too_long` for a voice note too long, else `action_failed` |
| `send_translation_menu(...)`            | 211  | Asks which language to translate into, keeping the transcription |
| `reply_with(to, reply_to, language, key)` | 130   | Replies with one message of `translations.py` |
| `answer_context_not_found(...)`         | 134   | Logs and answers a reply whose transcription and voice note are gone |
| `send_failure(...)`                     | 289  | Best-effort "something went wrong" in the sender's language |

## Constants

| Name                                         | Where                                  | Meaning                                   |
| -------------------------------------------- | -------------------------------------- | ----------------------------------------- |
| `PROCESSING_`, `WORKING_`, `DONE_`, `FAILED_REACTION` | `message_processor.py:21`     | The progress emojis                       |
| `BUTTONS_BODY_MAX_CHARS`, `BUTTON_TITLE_MAX_CHARS`, `LIST_ROW_TITLE_MAX_CHARS`, `TEXT_BODY_MAX_CHARS` | `whatsapp_messages.py:11` | WhatsApp limits |
| `META_ERROR_BODY_MAX_CHARS`                  | `whatsapp_errors.py:4`                 | How much of Meta's error to keep          |
| `FALLBACK_TRANSLATION_LANGUAGE`              | `actions.py:6`                         | Target when the text is already in the default language |
| `MESSAGES_ENDPOINT`                          | `whatsapp_messages.py:18`              | Graph API endpoint outgoing messages are posted to |
| `TRANSCRIPTIONS_KEPT`, `HANDLED_MESSAGES_KEPT` | `message_processor.py:26`            | How much the process remembers           |
| `MESSAGES_PER_HOUR`, `VOICE_NOTE_MAX_MINUTES` | `limits.py:10`                         | What one sender may cost                  |
| `SENDERS_KEPT`, `HOUR_SECONDS`               | `limits.py:13`                         | How many senders the rate limit remembers; its window |
| `FFMPEG_DURATION`, `FFMPEG_TIMEOUT_SECONDS`  | `limits.py:15`                         | Reading a duration from ffmpeg            |
| `IGNORED_TYPES`                              | `message_processor.py:29`              | Message types that get no answer          |
| `DEBUG_REPLY_PREFIX`                         | `message_processor.py:24`              | Starts every reply on the test route      |
| `ACTIONS`                                    | `actions.py:14`                        | The reply buttons, in order               |
| `REPLY_ID_SEPARATOR`                         | `actions.py:15`                        | Between the parts of a button or row id   |
| `SIGNATURE_HEADER`, `SIGNATURE_PREFIX`       | `app.py:21`                            | Meta's webhook signature header           |
| `LOCAL_DEV_TIMEOUT_SECONDS`                  | `app.py:23`                            | How long a forward to the developer's machine may take |
| `DEFAULT_LANGUAGE`                           | `translations.py:149`                  | `it`                                      |
| `LANGUAGES`                                  | `translations.py:158`                  | Every supported language, in menu order: its English `name` (for prompts) and its `label` (how it names itself, with a flag) |
| `COUNTRY_CALLING_CODE_LANGUAGES`             | `translations.py:172`                  | Calling code to language                  |
| `TRANSCRIPTION_MODEL`, `CHAT_MODEL`, `CHAT_REASONING_EFFORT` | `openai_wrapper/models.py:6` | OpenAI settings                  |
| `ISO_CODE_LENGTH`                            | `openai_wrapper/language.py:4`         | Length of an ISO 639-1 code               |
| `OPENAI_TIMEOUT_SECONDS`, `OPENAI_MAX_RETRIES` | `openai_wrapper/client.py:6`         | How long an OpenAI call may take, and its retries |
| `GRAPH_API_TOKEN`, `MOBILE_ID`, `DEBUG_CHAT_IDS` | `configs.py:16`                     | WhatsApp settings                         |
| `WEBHOOK_VERIFY_TOKEN`, `APP_SECRET`         | `configs.py:21`                        | Webhook verification and signature check  |
| `IS_TESTING`, `LOCAL_DEV_URL`, `TEST_WEBHOOK_ENABLED` | `configs.py:26`               | Testing mode                              |
| `env_flag(name)`                             | `configs.py:11`                        | A true/false environment variable         |

## Strings and languages (`translations.py`)

- `localized_messages` (line 3): every user-facing string, keyed by language then by message key.
  Keys: `unsupported_content`, `changed_language`, `language_not_supported`,
  `header`, `actions_prompt`, `<action>_button`, `<action>_header`, `translate_menu_prompt`,
  `translate_menu_button`, `translate_menu_section`, `choice_not_recognized`, `context_not_found`,
  `action_failed`, `too_many_messages`, `voice_note_too_long`.
- `language_name(iso)` (line 181): the English name of a language, for a prompt.
- `get_localized_message(iso, key, **kwargs)` (line 186): a string in a language, falling back to
  the default language; raises on an unknown key.
- `language_for_wa_id(wa_id)` (line 173): a sender's language from the longest matching calling code.
- `check_supported_language(iso, current_language)` (line 194): whether a requested language is
  supported, with the reply to send.

## HTTP (`app.py`)

| Name                               | Line | What it does                                                           |
| ---------------------------------- | ---- | ---------------------------------------------------------------------- |
| `test_message_processor()`         | 33   | The test route's processor, built once on first use                    |
| `addressed_only_to_this_bot(data)` | 40   | Whether every change of a POST is for `MOBILE_ID`, so it may be forwarded |
| `forward_to_local_dev(req)`        | 48   | Best-effort forward of a signed POST to the developer's machine        |
| `has_valid_signature(req)`         | 62   | Checks Meta's `X-Hub-Signature-256` against `APP_SECRET`               |
| `require_valid_signature(req)`     | 70   | 401 unless the signature is valid                                      |

## OpenAI (`openai_wrapper/`)

| Function                                         | What it does                                     |
| ------------------------------------------------ | ------------------------------------------------ |
| `client` (`client.py:10`)                        | The shared OpenAI client                         |
| `speech_to_text(path)` (`audio.py:6`)            | Transcribes an audio file                        |
| `simple_query(prompt, text, max_completion_tokens)` (`chat.py:5`) | One system prompt plus the text, returns the answer |
| `correct_text`, `summarize_text`, `translate_text` (`chat.py:20`) | The three actions             |
| `get_intended_language_iso(text)` (`language.py:7`) | The ISO code of the language a text asks for  |

## From `whatsapp-wrapper`

`WhatsAppAPI` (send text, reaction, mark as read, get media, `banned_users`, and `post_request` for
the interactive messages it has no method for), `MessageObject` (the base of every outgoing message) and `audio_utilities.convert_audio_to_mp3` and `get_ffmpeg_path` (ffmpeg). The
package is Antonio's (AntonioVentilii/whatsapp-wrapper): a missing WhatsApp feature is added there
and released, not reimplemented here.
