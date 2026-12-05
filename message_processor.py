import time

from openai import BadRequestError

from actions import ACTIONS, action_title, needs_target, owned_media_id, parse_reply_id, run_action
from configs import MOBILE_ID
from limits import ALLOWED, LIMITED, RUNNING_PER_SENDER_MAX, VOICE_NOTE_MAX_MINUTES, RateLimit, VoiceNoteTooLong
from logs import describe, log_outcome, log_statuses, masked, short_id
from memory import CLAIMED, FINISHED, Once, Recent, RunningLimit
from stages import CONVERT, MEASURE, REPLY, TRANSCRIBE, StageError, stage
from text_format import titled
from transcription import transcribe_voice_note
from text_handlers import TextHandlers
from translations import get_localized_message, language_for_wa_id
from whatsapp_errors import WHATSAPP_ERRORS, MediaGone
from webhook import message_context_id, read_webhook
from whatsapp_messages import WhatsApp

PROCESSING_REACTION = '👂'
# On a tapped button or a picked language while the model works on it.
WORKING_REACTION = '⏳'
DONE_REACTION = '✅'
FAILED_REACTION = '❌'
# Marks every text reply of the processor behind the test route, so a developer tells them from production's.
DEBUG_REPLY_PREFIX = '*DEBUG*: '
# How many transcriptions (by the id of a message that shows them) and handled message ids the process remembers.
TRANSCRIPTIONS_KEPT = 5000
HANDLED_MESSAGES_KEPT = 5000
# How many senders' chosen languages the process remembers; a forgotten one falls back to their number's.
LANGUAGES_KEPT = 5000
# Nothing to answer: a reaction to one of the bot's messages, a notice that a number changed.
IGNORED_TYPES = ('reaction', 'system')


def retry_cannot_help(e: StageError) -> bool:
    """A file that cannot be measured or converted, or that gets an OpenAI refusal (a 400 at TRANSCRIBE, as for
    audio under 0.1 s), fails the same way every time: Meta's retry cannot help."""
    return e.stage in (MEASURE, CONVERT) or (e.stage == TRANSCRIBE and isinstance(e.__cause__, BadRequestError))


class StillHandling(Exception):
    """A message of the POST is still being handled by another thread, whose outcome is not known yet: the webhook
    answers 503 and Meta tries again later."""


class MessageProcessor(TextHandlers):
    """What a webhook triggers: routing, the voice notes, the buttons, and the in-memory state. Texts are handled by
    TextHandlers."""

    def __init__(self, reply_prefix: str = '', only_senders: list[str] | None = None):
        """`reply_prefix` starts every text the bot sends (WhatsApp adds it); `only_senders`, when given, are the only
        senders answered. The test route's processor sets both (app.py), production's neither."""
        self.whatsapp = WhatsApp(reply_prefix)
        self.only_senders = only_senders
        # Kept in this process's memory: the Procfile runs a single gunicorn worker (with threads) so that a button
        # tap reaches the process that sent the transcription. A restart or a deploy still forgets them, and only the
        # most recent are kept; a button on a forgotten transcription has the voice note transcribed again.
        self.user_to_language = Recent(LANGUAGES_KEPT)
        self.transcriptions = Recent(TRANSCRIPTIONS_KEPT)
        self.handled_messages = Once(HANDLED_MESSAGES_KEPT)
        self.rate_limit = RateLimit()
        self.running_per_sender = RunningLimit(RUNNING_PER_SENDER_MAX)

    def set_user_language(self, user_id: str, language: str):
        self.user_to_language.set(user_id, language)

    def get_user_language(self, user_id: str) -> str:
        return self.user_to_language.get(user_id) or language_for_wa_id(user_id)

    def set_user_transcription(self, user_id: str, message_id: str, text: str, transcription_message_id: str):
        """Remembers the transcription a message belongs to and the message that shows it, which answers reply to."""
        self.transcriptions.set((user_id, message_id), (text, transcription_message_id))

    def get_user_transcription(self, user_id: str, message_id: str) -> tuple[str, str | None]:
        return self.transcriptions.get((user_id, message_id), ('', None))

    def process_webhook_post_request(self, data: dict) -> dict:
        messages, statuses, others, no_number = read_webhook(data, MOBILE_ID)
        if others:
            print(f"Ignoring {others} change(s) not addressed to this bot's phone number")
        if no_number:
            print(f"Ignoring {no_number} message(s) from a sender with no phone number (a WhatsApp username)")
        log_statuses(statuses)
        still_running = [message['id'] for message, wa_id in messages if not self.process_message(message, wa_id)]
        if still_running:
            raise StillHandling(still_running)
        return {'success': True}

    def process_message(self, message: dict, wa_id: str) -> bool:
        """Handles one incoming message once; False while another thread is still handling it. Meta sends a message
        again when it got no 200 in time (Heroku's router gives up after 30 s while the thread goes on). A message
        already handled is skipped; one still running makes the webhook answer 503, so Meta tries again later and
        learns of a failure; one whose handling raised is let go, so the retry handles it."""
        sender = message['from']
        if self.only_senders is not None and sender not in self.only_senders:
            print(f"User {masked(sender)} is not among the senders this processor answers. Ignoring message.")
            return True
        if message['type'] in IGNORED_TYPES:
            log_outcome(message['type'], message, 'ignored', time.monotonic())
            return True
        claim = self.handled_messages.claim(message['id'])
        if claim != CLAIMED:
            log_outcome(message['type'], message, f'already {claim}', time.monotonic())
            return claim == FINISHED
        if not self.running_per_sender.enter(wa_id):
            # The sender has as many messages running as allowed: Meta brings this one back after the 503.
            self.handled_messages.release(message['id'])
            log_outcome(message['type'], message, 'sender busy', time.monotonic())
            return False
        try:
            if self.within_rate_limit(message, wa_id):
                self.whatsapp.mark_as_read(message['id'])
                self.dispatch(message, wa_id)
        except Exception:
            self.handled_messages.release(message['id'])
            raise
        finally:
            self.running_per_sender.leave(wa_id)
        self.handled_messages.finish(message['id'])
        return True

    def within_rate_limit(self, message: dict, wa_id: str) -> bool:
        """Whether the sender is within MESSAGES_PER_HOUR. The first message over it is told so, the next ones in
        the hour get nothing: each answer costs, and so would a reply to every one."""
        state = self.rate_limit.check(wa_id, message['id'])
        if state == ALLOWED:
            return True
        log_outcome(message['type'], message, state, time.monotonic())
        if state == LIMITED:
            try:
                self.reply_with(message['from'], message['id'], self.get_user_language(wa_id), 'too_many_messages')
            except WHATSAPP_ERRORS:
                self.rate_limit.untell(wa_id)
                raise
        return False

    def dispatch(self, message: dict, wa_id: str):
        message_type = message['type']
        if message_type == 'audio':
            self.process_audio(message, wa_id)
        elif message_type == 'interactive' and message['interactive'].get('type') in ('button_reply', 'list_reply'):
            interactive = message['interactive']
            action, target, signed = parse_reply_id(interactive[interactive['type']]['id'])
            self.process_action(message, wa_id, action, owned_media_id(message['from'], signed), target)
        elif message_type == 'text':
            self.process_text(message, wa_id)
        else:
            log_outcome(message_type, message, 'unsupported', time.monotonic())
            language = self.get_user_language(wa_id)
            self.reply_with(message['from'], message['id'], language, 'unsupported_content')

    def reply_with(self, to: str, reply_to: str, language: str, key: str, **kwargs):
        """Replies with the message `key` of translations.py, in the sender's language."""
        self.whatsapp.send_text(to, get_localized_message(language, key, **kwargs), reply_to)

    def answer_context_not_found(self, kind: str, message: dict, language: str, started: float):
        """The transcription a reply points to is gone, and so is the voice note: ask for it again."""
        log_outcome(kind, message, 'context not found', started)
        self.reply_with(message['from'], message['id'], language, 'context_not_found')

    def answer_too_long(self, kind: str, message: dict, language: str, started: float, e: VoiceNoteTooLong):
        """A voice note over VOICE_NOTE_MAX_MINUTES, met on a first transcription or a button's retranscription."""
        log_outcome(kind, message, 'too long', started, str(e))
        self.whatsapp.send_reaction(message['from'], message['id'], FAILED_REACTION)
        self.reply_with(message['from'], message['id'], language, 'voice_note_too_long', minutes=VOICE_NOTE_MAX_MINUTES)

    def answer_action_failed(self, kind: str, message: dict, language: str, started: float, e: Exception):
        """A button's action failed: a voice note too long is said so, anything else is `action_failed`."""
        if isinstance(e, VoiceNoteTooLong):
            self.answer_too_long(kind, message, language, started, e)
            return
        log_outcome(kind, message, 'failed', started, describe(e))
        self.whatsapp.send_reaction(message['from'], message['id'], FAILED_REACTION)
        self.send_failure(message['from'], message['id'], language)

    def process_audio(self, message: dict, wa_id: str):
        recipient_id = message['from']
        message_id = message['id']
        language = self.get_user_language(wa_id)
        started = time.monotonic()
        log_outcome('audio', message, 'received', started)
        self.whatsapp.send_reaction(recipient_id, message_id, PROCESSING_REACTION)
        media_id = message['audio']['id']
        try:
            # Kept under the voice note's own id as soon as it exists: Meta's retry of a failed reply reuses it
            # instead of paying for the transcription again.
            transcription, _ = self.get_user_transcription(wa_id, message_id)
            if not transcription:
                transcription = self.transcribe(media_id)
            if not transcription:
                log_outcome('audio', message, 'empty transcription', started)
                self.whatsapp.send_reaction(recipient_id, message_id, FAILED_REACTION)
                self.reply_with(recipient_id, message_id, language, 'empty_transcription')
                return
            self.set_user_transcription(wa_id, message_id, transcription, message_id)
            with stage(REPLY):
                answer_ids, whole = self.whatsapp.send_transcription(recipient_id, transcription,
                                                                     message_id, language, media_id)
        except VoiceNoteTooLong as e:
            self.answer_too_long('audio', message, language, started, e)
            return
        except StageError as e:
            log_outcome('audio', message, str(e), started, describe(e.__cause__))
            self.whatsapp.send_reaction(recipient_id, message_id, FAILED_REACTION)
            if retry_cannot_help(e):  # tell the user
                self.send_failure(recipient_id, message_id, language, 'voice_note_unreadable')
                return
            raise
        for answer_id in answer_ids:
            self.set_user_transcription(wa_id, answer_id, transcription, answer_ids[0])
        # A reply cut short is not raised (a retry would send it again from the start), but it is not ✅ either.
        self.whatsapp.send_reaction(recipient_id, message_id, DONE_REACTION if whole else FAILED_REACTION)
        log_outcome('audio', message, 'ok' if whole else 'sent in part', started,
                    f'{len(transcription)} chars, reply {short_id(answer_ids[-1])}')

    def transcribe(self, media_id: str) -> str:
        return transcribe_voice_note(self.whatsapp, media_id)

    def transcribe_again(self, message: dict, wa_id: str, media_id: str, context_id: str) -> str:
        """The transcription of a voice note whose transcription a restart wiped from memory, '' if WhatsApp
        no longer has the voice note. Any other failure (a download that may work next time, conversion,
        transcription) is raised."""
        started = time.monotonic()
        try:
            transcription = self.transcribe(media_id)
        except StageError as e:
            log_outcome('retranscribe', message, str(e), started, describe(e.__cause__))
            if isinstance(e.__cause__, MediaGone):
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
        context_id = message_context_id(message)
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
        if action not in ACTIONS:  # an id the bot never sent: stop before downloading or paying for anything
            log_outcome('button', message, 'unknown action', started)  # its name came from the sender: not logged
            return
        context_id = message_context_id(message)
        transcription, transcription_message_id = self.get_user_transcription(wa_id, context_id)
        if not transcription and not (media_id and context_id):
            self.answer_context_not_found(action, message, language, started)
            return
        if needs_target(action, target):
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
            self.whatsapp.send_text(recipient_id, titled(title, result), transcription_message_id)
        # The button's boundary: whatever failed (download, ffmpeg, OpenAI, WhatsApp), the user hears about it.
        except Exception as e:  # noqa: BLE001
            self.answer_action_failed(label, message, language, started, e)
            return
        self.whatsapp.send_reaction(recipient_id, message_id, DONE_REACTION)
        log_outcome(label, message, 'ok', started, f'{len(result)} chars')

    def send_failure(self, recipient_id: str, message_id: str, language: str, key: str = 'action_failed'):
        """Best effort: tells the sender something failed (`key`), and only logs it when WhatsApp refuses."""
        try:
            self.reply_with(recipient_id, message_id, language, key)
        except WHATSAPP_ERRORS as e:
            print(f"Failed to tell {masked(recipient_id)} that something went wrong: {describe(e)}")
