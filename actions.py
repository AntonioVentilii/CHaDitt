import hashlib
import hmac

from configs import APP_SECRET
from openai_wrapper.chat import correct_text, summarize_text, translate_text
from text_format import bold
from translations import DEFAULT_LANGUAGE, LANGUAGES, get_localized_message, language_name

# A text already in the language asked for is translated into the default language instead, or into this one when
# the default language is the one asked for.
FALLBACK_TRANSLATION_LANGUAGE = 'en'

# The one action that needs a target language, asked for with a menu.
TRANSLATE = 'translate'
# What a transcription can be turned into: each action's OpenAI call, in the order of its buttons, every one taking
# the text and the target language. A button's title is the '<action>_button' message, its answer starts with the
# '<action>_header' message, and a typed reply of 1, 2 or 3 to a transcription picks the same action. Its id
# (build_reply_id) carries the voice note's media id, signed for its sender (signed_media_id): when a restart wiped
# the transcription a button points to, the voice note is downloaded and transcribed again, for as long as Meta
# keeps it.
ACTION_FUNCTIONS = {
    'correct': lambda text, _target: correct_text(text),
    'summarize': lambda text, _target: summarize_text(text),
    TRANSLATE: lambda text, target: translate_text(text, *translation_languages(target)),
}
ACTIONS = tuple(ACTION_FUNCTIONS)
REPLY_ID_SEPARATOR = ':'
# How many parts a translation menu row's id has: 'translate', the iso code, the media id.
MENU_ROW_ID_PARTS = 3
# A media id in a reply id carries a tag that binds it to the sender it was sent to: '<media id>.<tag>'.
MEDIA_TAG_SEPARATOR = '.'
MEDIA_TAG_LENGTH = 16


def media_tag(owner: str, media_id: str) -> str:
    return hmac.new(APP_SECRET.encode(), f'{owner}:{media_id}'.encode(), hashlib.sha256).hexdigest()[:MEDIA_TAG_LENGTH]


def signed_media_id(owner: str, media_id: str) -> str:
    """The media id as a reply id sent to `owner` carries it; '' stays '' (a menu with no voice note behind it)."""
    return f'{media_id}{MEDIA_TAG_SEPARATOR}{media_tag(owner, media_id)}' if media_id else ''


def owned_media_id(owner: str, signed: str) -> str:
    """The media id a reply id carries when it was signed for `owner`, else '': a forged id, another sender's, or one
    sent before ids were signed. Without it a button can still use a transcription in memory, never download one."""
    media_id, _, tag = signed.partition(MEDIA_TAG_SEPARATOR)
    # Bytes, not str: compare_digest raises on a str with a character outside ASCII, which a tapped id can carry.
    return media_id if tag and hmac.compare_digest(tag.encode(), media_tag(owner, media_id).encode()) else ''


def build_reply_id(action: str, media_id: str, target: str | None = None) -> str:
    """The id of a button ('<action>:<media id>') or of a translation menu row ('translate:<iso code>:<media id>'),
    which parse_reply_id reads back."""
    parts = (action, target, media_id) if target else (action, media_id)
    return REPLY_ID_SEPARATOR.join(parts)


def parse_reply_id(reply_id: str) -> tuple[str, str | None, str]:
    """(action, target language, media id) of a tapped button or a picked menu row. The target language is None
    but for a row of the translation menu, the media id is '' on buttons sent before it was added."""
    parts = reply_id.split(REPLY_ID_SEPARATOR)
    media_id = parts[-1] if len(parts) > 1 else ''
    target = parts[1] if len(parts) == MENU_ROW_ID_PARTS and parts[1] in LANGUAGES else None
    return parts[0], target, media_id


def translation_languages(language: str) -> tuple[str, str]:
    """The language to translate into and the one to use when the text is already in it."""
    fallback = DEFAULT_LANGUAGE if language != DEFAULT_LANGUAGE else FALLBACK_TRANSLATION_LANGUAGE
    return language_name(language), language_name(fallback)


def needs_target(action: str, target: str | None) -> bool:
    """Whether an action must ask for its target language (the menu) before it can run."""
    return action == TRANSLATE and target is None


def run_action(action: str, text: str, target: str | None = None) -> str:
    """The action's answer; an empty one is an error, so the user is told it failed rather than sent a bare title."""
    if action not in ACTION_FUNCTIONS:
        raise ValueError(f"Unknown action '{action}'")
    result = ACTION_FUNCTIONS[action](text, target)
    if not result:
        raise ValueError(f"The model answered nothing for '{action}'")
    return result


def action_title(action: str, target: str | None, language: str) -> str:
    """The bold first line of an action's answer, naming the language a translation went into."""
    title = bold(get_localized_message(language, f'{action}_header'))
    return f'{title} ({LANGUAGES[target].label})' if target else title


def action_from_typed_choice(text: str) -> str | None:
    choice = text.strip()
    # isdecimal, not isdigit: a superscript or circled 1 is a digit that int() refuses.
    if choice.isdecimal() and 1 <= int(choice) <= len(ACTIONS):
        return ACTIONS[int(choice) - 1]
    return None
