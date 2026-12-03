from openai_wrapper.chat import simple_query
from openai_wrapper.prompts import language_prompt

ISO_CODE_LENGTH = 2
# The answer is a two-letter code: one or two tokens, with room for a stray space or newline.
LANGUAGE_ANSWER_MAX_TOKENS = 5


class NoLanguageCode(Exception):
    """The model's answer held no language code."""


def get_intended_language_iso(text: str) -> str:
    answer = simple_query(language_prompt, text, max_completion_tokens=LANGUAGE_ANSWER_MAX_TOKENS)
    iso_code = answer.strip().lower()[:ISO_CODE_LENGTH]
    if not iso_code:
        raise NoLanguageCode
    return iso_code
