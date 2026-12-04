"""What a text message triggers: a typed choice of action in reply to a transcription, or a request to change the
sender's language. A part of MessageProcessor, kept apart to keep each file short."""
import time

from openai import OpenAIError

from actions import action_from_typed_choice
from logs import describe, log_outcome
from openai_wrapper.language import NoLanguageCode, get_intended_language_iso
from translations import check_supported_language
from webhook import message_context_id


class TextHandlers:
    """Mixed into MessageProcessor, whose state and replies (whatsapp, get_/set_user_language,
    get_user_transcription, reply_with, send_failure, process_action) these methods use."""

    def process_text(self, message: dict, wa_id: str):
        """A text in reply to a transcription in memory, or a typed 1, 2 or 3 in reply to any message, is a choice of
        action, answered with `choice_not_recognized` when it names none; any other text asks for a language."""
        context_id = message_context_id(message)
        if context_id and (action_from_typed_choice(message['text']['body'])
                           or self.get_user_transcription(wa_id, context_id)[0]):
            self.process_typed_choice(message, wa_id)
        else:
            self.process_language_request(message, wa_id)

    def process_typed_choice(self, message: dict, wa_id: str):
        """A typed 1, 2 or 3 runs that action, which logs the outcome; any other text gets `choice_not_recognized`."""
        started = time.monotonic()
        log_outcome('text', message, 'received', started)
        action = action_from_typed_choice(message['text']['body'])
        if action:
            self.process_action(message, wa_id, action)
            return
        log_outcome('text', message, 'choice not recognized', started)
        self.reply_with(message['from'], message['id'], self.get_user_language(wa_id), 'choice_not_recognized')

    def process_language_request(self, message: dict, wa_id: str):
        """Sets the sender's language to the one their text asks for, if it is supported, and says so."""
        recipient_id = message['from']
        message_id = message['id']
        language = self.get_user_language(wa_id)
        started = time.monotonic()
        log_outcome('text', message, 'received', started)
        try:
            iso_code = get_intended_language_iso(message['text']['body'])
        except (OpenAIError, NoLanguageCode) as e:
            log_outcome('text', message, 'failed at language', started, describe(e))
            self.send_failure(recipient_id, message_id, language)
            return
        success, reply = check_supported_language(iso_code, language)
        if success:
            self.set_user_language(wa_id, iso_code)
        log_outcome('text', message, f'language {iso_code}', started)
        self.whatsapp.send_text(recipient_id, reply, message_id)
