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
| `ACTION_FUNCTIONS`           | 18   | Each action's OpenAI call, taking the text and the target language; `ACTIONS` is its keys |
| `needs_target(action, target)` | 49 | Whether the action must first ask for a target language (the menu) |
| `build_reply_id(action, media_id, target)` | 27 | The id of a button, or of a translation menu row when `target` is given |
| `parse_reply_id(reply_id)`   | 34   | `(action, target language, media id)` of a button or menu row id |
| `translation_languages(iso)` | 43   | Language name to translate into, and the fallback when already in it |
| `run_action(action, text, target)` | 54   | Runs an action's OpenAI call; an unknown name raises |
| `action_title(action, target, language)` | 60 | The bold first line of an action's answer, with a translation's language |
| `action_from_typed_choice(text)` | 66   | `1`, `2`, `3` typed in reply to a transcription, as an action |

## Sending to WhatsApp (`whatsapp_messages.py`)

| Name                                    | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `split_text(text, limit)`               | 25   | Cuts a text into WhatsApp-sized pieces at a line break or a space |
| `WhatsApp(reply_prefix)`                | 41   | The bot's number: `self.whatsapp` on `MessageProcessor` |
| `prefixed(text)`                        | 49   | A text with the `reply_prefix` (the test route's) that starts all the bot sends |
| `is_banned(sender)`                     | 52   | Whether the wrapper's ban list has the sender |
| `download_media(media_id)`              | 55   | A voice note to a local file |
| `send_reaction`, `mark_as_read`         | 59   | Best-effort side calls |
| `send_text(to, text, reply_to)`         | 71   | Text reply, split and chained when long; returns the ids |
| `send_interactive(to, reply_to, interactive)` | 82   | An interactive message (buttons or list); returns its id |
| `send_buttons(...)`                     | 91   | Body with one reply button per action |
| `send_language_menu(...)`               | 103   | List of languages to translate into |
| `send_transcription(...)`               | 119  | Transcription with buttons, split when longer than a button body |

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

## Text markup (`text_format.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `bold(text)`                 | 4    | WhatsApp's bold                                                              |
| `titled(title, body)`        | 8    | A title line, a blank line, then the body                                    |

## Stages of a voice note (`stages.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `DOWNLOAD`, `CONVERT`, `TRANSCRIBE`, `REPLY` | 4 | The stage names, in order                                       |
| `StageError`                 | 7    | A voice note's failure, named by the stage it happened in; the cause chained |
| `stage(name)`                | 16   | Context manager that turns a failure inside into a `StageError`              |

## Errors of WhatsApp calls (`whatsapp_errors.py`)

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `MetaError`                  | 7    | What `raise_with_meta_error` raises when Meta refuses a call                 |
| `WHATSAPP_ERRORS`            | 12   | What a WhatsApp call raises: `MetaError` or a `requests` error               |
| `raise_with_meta_error`      | 15   | `WhatsAppAPI` error handler that keeps Meta's answer                         |

## `MessageProcessor` methods

| Method                                  | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `get_/set_user_language`                | 53   | A sender's language, defaulting to the one of their number |
| `get_/set_user_transcription`           | 59   | A transcription by the id of a message that shows it |
| `process_message(message, wa_id)`       | 76   | Handles one message once: filters, the retry guard, then `dispatch`; False while another thread still handles it |
| `StillHandling`                         | 35   | Raised when a message of the POST is still running elsewhere: the route answers 503 |
| `dispatch(message, wa_id)`              | 104   | Hands a message, by type, to its `process_*` method             |
| `transcribe(media_id)`                  | 160  | Download, convert to mp3, transcribe; a failure names its stage |
| `transcribe_again(...)`                 | 177  | A wiped transcription from the voice note again; '' when WhatsApp no longer has it |
| `process_typed_choice(message, wa_id)`  | 250  | A typed 1, 2 or 3 in reply to a transcription, as its action |
| `process_language_request(message, wa_id)` | 261 | Sets the sender's language to the one a text asks for |
| `send_translation_menu(...)`            | 194  | Asks which language to translate into, keeping the transcription |
| `reply_with(to, reply_to, language, key)` | 119   | Replies with one message of `translations.py` |
| `answer_context_not_found(...)`         | 123   | Logs and answers a reply whose transcription and voice note are gone |
| `send_failure(...)`                     | 280  | Best-effort "something went wrong" in the sender's language |

## Constants

| Name                                         | Where                                  | Meaning                                   |
| -------------------------------------------- | -------------------------------------- | ----------------------------------------- |
| `PROCESSING_`, `WORKING_`, `DONE_`, `FAILED_REACTION` | `message_processor.py:21`     | The progress emojis                       |
| `BUTTONS_BODY_MAX_CHARS`, `BUTTON_TITLE_MAX_CHARS`, `LIST_ROW_TITLE_MAX_CHARS`, `TEXT_BODY_MAX_CHARS` | `whatsapp_messages.py:12` | WhatsApp limits |
| `META_ERROR_BODY_MAX_CHARS`                  | `whatsapp_errors.py:4`                 | How much of Meta's error to keep          |
| `FALLBACK_TRANSLATION_LANGUAGE`              | `actions.py:7`                         | Target when the text is already in the default language |
| `MESSAGES_ENDPOINT`                          | `whatsapp_messages.py:22`              | Graph API endpoint outgoing messages are posted to |
| `TRANSCRIPTIONS_KEPT`, `HANDLED_MESSAGES_KEPT` | `message_processor.py:29`            | How much the process remembers           |
| `IGNORED_TYPES`                              | `message_processor.py:32`              | Message types that get no answer          |
| `DEBUG_REPLY_PREFIX`                         | `message_processor.py:27`              | Starts every reply on the test route      |
| `ACTIONS`                                    | `actions.py:23`                        | The reply buttons, in order               |
| `TRANSLATE`                                  | `actions.py:16`                        | The action that asks for a language first |
| `REPLY_BUTTONS_MAX`, `LIST_ROWS_MAX`         | `whatsapp_messages.py:19`              | WhatsApp's 3 reply buttons and 10 list rows (tested against `ACTIONS` and `LANGUAGES`) |
| `CLAIMED`, `RUNNING`, `FINISHED`             | `memory.py:27`                         | What `Once.claim` answers                 |
| `LANGUAGE_ANSWER_MAX_TOKENS`                 | `openai_wrapper/language.py:6`         | Room for the language code in the answer  |
| `REPLY_ID_SEPARATOR`                         | `actions.py:24`                        | Between the parts of a button or row id   |
| `SIGNATURE_HEADER`, `SIGNATURE_PREFIX`       | `app.py:21`                            | Meta's webhook signature header           |
| `LOCAL_DEV_TIMEOUT_SECONDS`                  | `app.py:23`                            | How long a forward to the developer's machine may take |
| `DEFAULT_LANGUAGE`                           | `translations.py:128`                  | `it`                                      |
| `LANGUAGES`                                  | `translations.py:137`                  | Every supported language, in menu order: its English `name` (for prompts) and its `label` (how it names itself, with a flag) |
| `COUNTRY_CALLING_CODE_LANGUAGES`             | `translations.py:151`                  | Calling code to language                  |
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
  `action_failed`.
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
| `correct_text`, `summarize_text`, `translate_text` (`chat.py:21`) | The three actions             |
| `get_intended_language_iso(text)` (`language.py:7`) | The ISO code of the language a text asks for  |

## From `whatsapp-wrapper`

`WhatsAppAPI` (send text, reaction, mark as read, get media, `banned_users`, and `post_request` for
the interactive messages it has no method for), `MessageObject` (the base of every outgoing message) and `audio_utilities.convert_audio_to_mp3` (ffmpeg). The
package is Antonio's (AntonioVentilii/whatsapp-wrapper): a missing WhatsApp feature is added there
and released, not reimplemented here.
