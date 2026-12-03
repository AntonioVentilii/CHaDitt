# Reusability catalog

Everything shared that already exists. Search here before writing a helper, a constant or a string
(rule 4 of the standard), and add a line here when you add one.

## Helpers in `message_processor.py`

| Name                         | Line | What it does                                                                 |
| ---------------------------- | ---- | ---------------------------------------------------------------------------- |
| `masked(sender)`             | 42   | Last four digits of a WhatsApp id, for logs                                  |
| `short_id(message_id)`       | 47   | Last eight characters of a message id, for logs                              |
| `raise_with_meta_error`      | 51   | `WhatsAppAPI` error handler that keeps Meta's answer                         |
| `log_outcome(kind, ...)`     | 56   | The one log line per outcome, with elapsed time                              |
| `log_statuses(statuses)`     | 61   | One log line per delivery status, with Meta's error codes                    |
| `describe(e)`                | 67   | `Type: message` of an exception, for logs                                    |
| `split_text(text, limit)`    | 71   | Cuts a text into WhatsApp-sized pieces at a line break or a space            |
| `parse_reply_id(reply_id)`   | 87   | `(action, target language, media id)` of a button or menu row id             |
| `translation_languages(iso)` | 96   | Language name to translate into, and the fallback when already in it         |
| `run_action(action, text, target)` | 102 | Dispatches an action name to its OpenAI function                         |
| `action_from_typed_choice(text)` | 112 | `1`, `2`, `3` typed in reply to a transcription, as an action            |

## `MessageProcessor` methods

| Method                                  | Line | What it does                                                    |
| --------------------------------------- | ---- | --------------------------------------------------------------- |
| `get_/set_user_language`                | 131  | A sender's language, defaulting to the one of their number      |
| `get_/set_user_transcription`           | 137  | A transcription by the id of a message that shows it            |
| `send_reaction`, `mark_as_read`         | 146  | Best-effort side calls                                          |
| `send_text(to, text, reply_to)`         | 158  | Text reply, split and chained when long; returns the ids        |
| `send_interactive(to, reply_to, interactive)` | 168 | An interactive message (buttons or list); returns its id |
| `send_buttons(...)`                     | 177  | Body with one reply button per action                           |
| `send_language_menu(...)`               | 189  | List of languages to translate into                             |
| `send_transcription(...)`               | 204  | Transcription with buttons, split when longer than a button body |
| `transcribe(media_id, progress)`        | 290  | Download, convert to mp3, transcribe; records the stage reached |
| `prefixed(text)`                        | 257  | A text reply with the processor's `reply_prefix` (the test route's) |
| `send_failure(...)`                     | 395  | Best-effort "something went wrong" in the sender's language     |

## Constants

| Name                                         | Where                                  | Meaning                                   |
| -------------------------------------------- | -------------------------------------- | ----------------------------------------- |
| `PROCESSING_`, `WORKING_`, `DONE_`, `FAILED_REACTION` | `message_processor.py:14`     | The progress emojis                       |
| `BUTTONS_BODY_MAX_CHARS`, `BUTTON_TITLE_MAX_CHARS`, `LIST_ROW_TITLE_MAX_CHARS`, `TEXT_BODY_MAX_CHARS` | `message_processor.py:21` | WhatsApp limits |
| `META_ERROR_BODY_MAX_CHARS`                  | `message_processor.py:19`              | How much of Meta's error to keep          |
| `FALLBACK_TRANSLATION_LANGUAGE`              | `message_processor.py:27`              | Target when the text is already in the default language |
| `MESSAGES_ENDPOINT`                          | `message_processor.py:29`              | Graph API endpoint outgoing messages are posted to |
| `DEBUG_REPLY_PREFIX`                         | `message_processor.py:31`              | Starts every reply on the test route      |
| `ACTIONS`                                    | `message_processor.py:39`              | The reply buttons, in order               |
| `DEFAULT_LANGUAGE`                           | `translations.py:128`                  | `it`                                      |
| `LANGUAGES`                                  | `translations.py:137`                  | Every supported language, in menu order: its English `name` (for prompts) and its `label` (how it names itself, with a flag) |
| `COUNTRY_CALLING_CODE_LANGUAGES`             | `translations.py:151`                  | Calling code to language                  |
| `TRANSCRIPTION_MODEL`, `CHAT_MODEL`, `CHAT_REASONING_EFFORT` | `openai_wrapper/models.py:6` | OpenAI settings                  |
| `ISO_CODE_LENGTH`                            | `openai_wrapper/language.py:4`         | Length of an ISO 639-1 code               |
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
- `check_supported_language(iso, language)` (line 194): whether a requested language is supported,
  with the reply to send.

## OpenAI (`openai_wrapper/`)

| Function                                         | What it does                                     |
| ------------------------------------------------ | ------------------------------------------------ |
| `speech_to_text(path)` (`audio.py:7`)            | Transcribes an audio file                        |
| `simple_query(prompt, text, max_completion_tokens)` (`chat.py:8`) | One system prompt plus the text, returns the answer |
| `correct_text`, `summarize_text`, `translate_text` (`chat.py:23`) | The three actions             |
| `get_intended_language_iso(text)` (`language.py:7`) | The ISO code of the language a text asks for  |

## From `whatsapp-wrapper`

`WhatsAppAPI` (send text, reaction, mark as read, get media, `banned_users`, and `post_request` for
the interactive messages it has no method for), `MessageObject` (the base of every outgoing message) and `audio_utilities.convert_audio_to_mp3` (ffmpeg). The
package is Antonio's (AntonioVentilii/whatsapp-wrapper): a missing WhatsApp feature is added there
and released, not reimplemented here.
