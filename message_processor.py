import contextlib
import os
import time

from openai import OpenAIError
from whatsapp_wrapper.audio_utilities import convert_audio_to_mp3

from actions import action_from_typed_choice, action_title, parse_reply_id, run_action
from configs import MOBILE_ID
from logs import describe, log_outcome, log_statuses, masked, short_id
from openai_wrapper.audio import speech_to_text
from openai_wrapper.language import get_intended_language_iso
from stages import StageError, stage
from translations import check_supported_language, get_localized_message, language_for_wa_id
from whatsapp_errors import WHATSAPP_ERRORS
from whatsapp_messages import WhatsApp

PROCESSING_REACTION = '👂'
# On a tapped button or a picked language while the model works on it.
WORKING_REACTION = '⏳'
DONE_REACTION = '✅'
FAILED_REACTION = '❌'
# Marks every text reply of the processor behind the test route, so a developer tells them from production's.
DEBUG_REPLY_PREFIX = '*DEBUG*: '


class MessageProcessor:
    def __init__(self, reply_prefix: str = '', only_senders: list[str] | None = None):
        """`reply_prefix` starts every text reply; `only_senders`, when given, are the only senders answered. The
        test route's processor sets both (app.py), production's neither."""
        self.whatsapp = WhatsApp()
        self.reply_prefix = reply_prefix
        self.only_senders = only_senders
        # Kept in this process's memory: the Procfile runs a single gunicorn worker (with threads) so that a button
        # tap reaches the process that sent the transcription. A restart or a deploy still forgets them.
        self.user_to_language = {}
        self.user_to_transcriptions = {}

    def set_user_language(self, user_id: str, language: str):
        self.user_to_language[user_id] = language

    def get_user_language(self, user_id: str) -> str:
        return self.user_to_language.get(user_id) or language_for_wa_id(user_id)

    def set_user_transcription(self, user_id: str, message_id: str, text: str, transcription_message_id: str):
        """Remembers the transcription a message belongs to and the message that shows it, which answers reply to."""
        if user_id not in self.user_to_transcriptions:
            self.user_to_transcriptions[user_id] = {}
        self.user_to_transcriptions[user_id][message_id] = (text, transcription_message_id)

    def get_user_transcription(self, user_id: str, message_id: str) -> tuple[str, str | None]:
        return self.user_to_transcriptions.get(user_id, {}).get(message_id, ('', None))

    def process_webhook_post_request(self, data) -> dict:
        entry = data['entry'][0]
        changes = entry['changes']
        last_change = changes[0]['value']
        phone_number_id = last_change.get('metadata', {}).get('phone_number_id')
        if phone_number_id != MOBILE_ID:
            print("Ignoring webhook not addressed to this bot's phone number")
            return {'success': True}
        if 'messages' not in last_change:
            log_statuses(last_change.get('statuses', []))
            return {'success': True}
        message = last_change['messages'][0]
        wa_id = last_change['contacts'][0]['wa_id']
        message_type = message['type']
        recipient_id = message['from']
        if self.only_senders is not None and recipient_id not in self.only_senders:
            print(f"User {masked(recipient_id)} is not among the senders this processor answers. Ignoring message.")
            return {'success': True}
        if self.whatsapp.is_banned(recipient_id):
            print(f"User {masked(recipient_id)} is banned. Ignoring message.")
            return {'success': True}
        message_id = message['id']
        self.whatsapp.mark_as_read(message_id)

        if message_type == 'audio':
            self.process_audio(message, wa_id)
        elif message_type == 'interactive' and message['interactive'].get('type') in ('button_reply', 'list_reply'):
            interactive = message['interactive']
            action, target, media_id = parse_reply_id(interactive[interactive['type']]['id'])
            self.process_action(message, wa_id, action, media_id, target)
        elif message_type == 'text':
            self.process_text(message, wa_id)
        else:
            print(f"[{message_type}] {masked(recipient_id)} {short_id(message_id)} unsupported")
            language = self.get_user_language(wa_id)
            self.reply_with(recipient_id, message_id, language, 'unsupported_content', message_type=message_type)
        return {'success': True}

    def prefixed(self, text: str) -> str:
        return f'{self.reply_prefix}{text}'

    def reply_with(self, to: str, reply_to: str, language: str, key: str, **kwargs):
        """Replies with the message `key` of translations.py, in the sender's language."""
        self.whatsapp.send_text(to, self.prefixed(get_localized_message(language, key, **kwargs)), reply_to)

    def answer_context_not_found(self, kind: str, message: dict, language: str, started: float):
        """The transcription a reply points to is gone, and so is the voice note: ask for it again."""
        log_outcome(kind, message, 'context not found', started)
        self.reply_with(message['from'], message['id'], language, 'context_not_found')

    def process_audio(self, message: dict, wa_id: str):
        recipient_id = message['from']
        message_id = message['id']
        language = self.get_user_language(wa_id)
        started = time.monotonic()
        log_outcome('audio', message, 'received', started)
        self.whatsapp.send_reaction(recipient_id, message_id, PROCESSING_REACTION)
        media_id = message['audio']['id']
        try:
            transcription = self.transcribe(media_id)
            if not transcription:
                log_outcome('audio', message, 'empty transcription', started)
                self.whatsapp.send_reaction(recipient_id, message_id, FAILED_REACTION)
                return
            with stage('reply'):
                answer_ids = self.whatsapp.send_transcription(recipient_id, self.prefixed(transcription),
                                                              message_id, language, media_id)
        except StageError as e:
            log_outcome('audio', message, str(e), started, describe(e.__cause__))
            self.whatsapp.send_reaction(recipient_id, message_id, FAILED_REACTION)
            raise
        for answer_id in answer_ids:
            self.set_user_transcription(wa_id, answer_id, transcription, answer_ids[0])
        self.whatsapp.send_reaction(recipient_id, message_id, DONE_REACTION)
        log_outcome('audio', message, 'ok', started,
                    f'{len(transcription)} chars, reply {short_id(answer_ids[-1])}')

    def transcribe(self, media_id: str) -> str:
        """Downloads a voice note from WhatsApp and transcribes it; a failure raises a StageError naming the stage.
        The audio files are deleted once read: a voice note is not kept on the dyno."""
        with stage('download'):
            media_file = self.whatsapp.download_media(media_id)
        files = [media_file]
        try:
            with stage('convert'):
                media_file_mp3 = convert_audio_to_mp3(media_file)
                files.append(media_file_mp3)
            with stage('transcribe'):
                return speech_to_text(media_file_mp3).strip()
        finally:
            for path in files:
                with contextlib.suppress(OSError):
                    os.remove(path)

    def transcribe_again(self, message: dict, wa_id: str, media_id: str, context_id: str) -> str:
        """The transcription of a voice note whose transcription a restart wiped from memory, '' if WhatsApp
        no longer gives the voice note. Any later failure (conversion, transcription) is raised."""
        started = time.monotonic()
        try:
            transcription = self.transcribe(media_id)
        except StageError as e:
            log_outcome('retranscribe', message, str(e), started, describe(e.__cause__))
            if e.stage == 'download':
                return ''
            raise
        log_outcome('retranscribe', message, 'ok', started, f'{len(transcription)} chars')
        if transcription:
            # Answers reply to the buttons, the message that showed the transcription isn't known anymore.
            self.set_user_transcription(wa_id, context_id, transcription, context_id)
        return transcription

    def send_translation_menu(self, message: dict, wa_id: str, media_id: str, language: str):
        """Asks which language to translate into. The menu needs no transcription: its rows carry the media id, and
        picking one finds the transcription again if needed."""
        context_id = message.get('context', {}).get('id')
        transcription, transcription_message_id = self.get_user_transcription(wa_id, context_id)
        menu_reply_to = transcription_message_id or context_id
        menu_id = self.whatsapp.send_language_menu(message['from'], menu_reply_to, language, media_id)
        if transcription:
            self.set_user_transcription(wa_id, menu_id, transcription, transcription_message_id)

    def process_action(self, message: dict, wa_id: str, action: str, media_id: str = '',
                       target: str | None = None):
        """Runs a button's action on the transcription the button belongs to and replies to that transcription.
        Translate without a target language asks for one with a menu."""
        recipient_id = message['from']
        message_id = message['id']
        language = self.get_user_language(wa_id)
        started = time.monotonic()
        context_id = message.get('context', {}).get('id')
        transcription, transcription_message_id = self.get_user_transcription(wa_id, context_id)
        if not transcription and not (media_id and context_id):
            self.answer_context_not_found(action, message, language, started)
            return
        if action == 'translate' and target is None:
            self.send_translation_menu(message, wa_id, media_id, language)
            log_outcome(action, message, 'menu', started)
            return
        self.whatsapp.send_reaction(recipient_id, message_id, WORKING_REACTION)
        label = f'{action} {target}' if target else action
        try:
            if not transcription:
                transcription = self.transcribe_again(message, wa_id, media_id, context_id)
                transcription_message_id = context_id
            if not transcription:
                self.whatsapp.send_reaction(recipient_id, message_id, FAILED_REACTION)
                self.answer_context_not_found(label, message, language, started)
                return
            result = run_action(action, transcription, target or language)
            title = action_title(action, target, language)
            self.whatsapp.send_text(recipient_id, self.prefixed(f'{title}\n\n{result}'), transcription_message_id)
        # The button's boundary: whatever failed (download, ffmpeg, OpenAI, WhatsApp), the user hears about it.
        except Exception as e:  # noqa: BLE001
            log_outcome(label, message, 'failed', started, describe(e))
            self.whatsapp.send_reaction(recipient_id, message_id, FAILED_REACTION)
            self.send_failure(recipient_id, message_id, language)
            return
        self.whatsapp.send_reaction(recipient_id, message_id, DONE_REACTION)
        log_outcome(label, message, 'ok', started, f'{len(result)} chars')

    def process_text(self, message: dict, wa_id: str):
        recipient_id = message['from']
        message_id = message['id']
        language = self.get_user_language(wa_id)
        started = time.monotonic()
        incoming_msg = message['text']['body']
        log_outcome('text', message, 'received', started)
        if message.get('context', {}).get('id'):
            action = action_from_typed_choice(incoming_msg)
            if action:
                self.process_action(message, wa_id, action)
                return
            log_outcome('text', message, 'choice not recognized', started)
            self.reply_with(recipient_id, message_id, language, 'choice_not_recognized')
            return
        try:
            iso_code = get_intended_language_iso(incoming_msg)
        except OpenAIError as e:
            log_outcome('text', message, 'failed at language', started, describe(e))
            self.send_failure(recipient_id, message_id, language)
            return
        success, reply = check_supported_language(iso_code, language)
        if success:
            self.set_user_language(wa_id, iso_code)
        log_outcome('text', message, f'language {iso_code}', started)
        self.whatsapp.send_text(recipient_id, self.prefixed(reply), message_id)

    def send_failure(self, recipient_id: str, message_id: str, language: str):
        try:
            self.reply_with(recipient_id, message_id, language, 'action_failed')
        except WHATSAPP_ERRORS as e:
            print(f"Failed to tell {masked(recipient_id)} that something went wrong: {e}")
