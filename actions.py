from openai_wrapper.chat import correct_text, summarize_text, translate_text
from text_format import bold
from translations import DEFAULT_LANGUAGE, LANGUAGES, get_localized_message, language_name

# A text already in the language asked for is translated into the default language instead, or into this one when
# the default language is the one asked for.
FALLBACK_TRANSLATION_LANGUAGE = 'en'

# What a transcription can be turned into, in the order of its buttons. The button id is '<action>:<media id>',
# with the WhatsApp id of the voice note, its title is the '<action>_button' message and the answer starts with the
# '<action>_header' message. A typed reply of 1, 2 or 3 to a transcription picks the same action.
# Translate opens a menu of languages; a row's id is 'translate:<iso code>:<media id>'.
# Transcriptions live in memory only: when a restart wiped the one a button points to, the voice note is downloaded
# from WhatsApp again and transcribed again, for as long as Meta keeps it.
# The one action that needs a target language, asked for with a menu.
TRANSLATE = 'translate'
# Each action's OpenAI call, in the order of the buttons; every one takes the text and the target language.
ACTION_FUNCTIONS = {
    'correct': lambda text, _target: correct_text(text),
    'summarize': lambda text, _target: summarize_text(text),
    TRANSLATE: lambda text, target: translate_text(text, *translation_languages(target)),
}
ACTIONS = tuple(ACTION_FUNCTIONS)


def parse_reply_id(reply_id: str) -> tuple[str, str | None, str]:
    """(action, target language, media id) of a tapped button or a picked menu row. The target language is None
    but for a row of the translation menu, the media id is '' on buttons sent before it was added."""
    parts = reply_id.split(':')
    if len(parts) == 3 and parts[1] in LANGUAGES:
        return parts[0], parts[1], parts[2]
    return parts[0], None, parts[1] if len(parts) > 1 else ''


def translation_languages(language: str) -> tuple[str, str]:
    """The language to translate into and the one to use when the text is already in it."""
    fallback = DEFAULT_LANGUAGE if language != DEFAULT_LANGUAGE else FALLBACK_TRANSLATION_LANGUAGE
    return language_name(language), language_name(fallback)


def needs_target(action: str, target: str | None) -> bool:
    """Whether an action must ask for its target language (the menu) before it can run."""
    return action == TRANSLATE and target is None


def run_action(action: str, text: str, target: str | None = None) -> str:
    if action not in ACTION_FUNCTIONS:
        raise ValueError(f"Unknown action '{action}'")
    return ACTION_FUNCTIONS[action](text, target)


def action_title(action: str, target: str | None, language: str) -> str:
    """The bold first line of an action's answer, naming the language a translation went into."""
    title = bold(get_localized_message(language, f'{action}_header'))
    return f'{title} ({LANGUAGES[target].label})' if target else title


def action_from_typed_choice(text: str) -> str | None:
    choice = text.strip()
    if choice.isdigit() and 1 <= int(choice) <= len(ACTIONS):
        return ACTIONS[int(choice) - 1]
    return None
