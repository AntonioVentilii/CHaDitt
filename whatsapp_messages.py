from whatsapp_wrapper import WhatsAppAPI
from whatsapp_wrapper.message_object import MessageObject

from actions import ACTIONS, TRANSLATE, build_reply_id, signed_media_id
from configs import GRAPH_API_TOKEN, MOBILE_ID
from text_format import bold, titled
from translations import LANGUAGES, get_localized_message
from logs import describe, short_id
from whatsapp_errors import MEDIA_GONE_STATUSES, WHATSAPP_ERRORS, MediaGone, MetaError, raise_with_meta_error

# WhatsApp allows at most 1024 characters in the body of a message with reply buttons.
BUTTONS_BODY_MAX_CHARS = 1024
# And at most 20 characters in a button's title, 24 in a list row's.
BUTTON_TITLE_MAX_CHARS = 20
LIST_ROW_TITLE_MAX_CHARS = 24
# And at most 4096 in a text message: a longer one goes out in several.
TEXT_BODY_MAX_CHARS = 4096
# And at most 3 reply buttons on a message (one per action), 10 rows in a list (one per language).
REPLY_BUTTONS_MAX = 3
LIST_ROWS_MAX = 10
# The Graph API endpoint, under the bot's number, that every outgoing message is posted to.
MESSAGES_ENDPOINT = 'messages'


def sent_message_id(answer: dict) -> str:
    """The id Meta gives a message the bot sent, from its answer to the send."""
    return answer['messages'][0]['id']


def split_text(text: str, limit: int = TEXT_BODY_MAX_CHARS) -> list[str]:
    """Cuts a text WhatsApp would refuse as too long into pieces, at a line break or a space when there is one."""
    pieces = []
    while len(text) > limit:
        # Only a break in the second half of the piece, so the pieces stay about as long as WhatsApp allows.
        cut = text.rfind('\n', limit // 2, limit + 1)
        if cut == -1:
            cut = text.rfind(' ', limit // 2, limit + 1)
        if cut == -1:
            cut = limit
        pieces.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    pieces.append(text)
    return pieces


class WhatsApp:
    """The bot's number: every message it sends, built here and sent through whatsapp-wrapper."""

    def __init__(self, reply_prefix: str = ''):
        """`reply_prefix` starts every text the bot sends, buttons' and menus' included: the test route's marks them."""
        self.wa = WhatsAppAPI(mobile_id=MOBILE_ID, api_token=GRAPH_API_TOKEN, error_handler=raise_with_meta_error)
        self.reply_prefix = reply_prefix

    def prefixed(self, text: str) -> str:
        return f'{self.reply_prefix}{text}'

    def download_media(self, media_id: str) -> str:
        """Downloads a voice note or other media to a local file and returns its path; MediaGone when WhatsApp no
        longer has it, any other failure as it came."""
        try:
            return self.wa.get_media(media_id)
        except MetaError as e:
            if e.status in MEDIA_GONE_STATUSES:
                raise MediaGone(media_id) from e
            raise

    def send_reaction(self, recipient_id: str, message_id: str, emoji: str):
        try:
            self.wa.send_reaction(recipient_id, message_id, emoji, save_to_db=False)
        except WHATSAPP_ERRORS as e:
            print(f"Failed to send reaction {emoji} to message {short_id(message_id)}: {describe(e)}")

    def mark_as_read(self, message_id: str):
        try:
            self.wa.mark_as_read(message_id)
        except WHATSAPP_ERRORS as e:
            print(f"Failed to mark message {short_id(message_id)} as read: {describe(e)}")

    def send_text(self, to: str, text: str, reply_to: str, sent: list[str] | None = None) -> list[str]:
        """Sends text, in several messages each replying to the previous one if it is too long; returns their ids.
        Every piece starts with the reply prefix, with room left for it. `sent`, when given, collects the ids as they
        go out, so a caller knows what was sent before a failure."""
        ids = sent if sent is not None else []
        for piece in split_text(text, TEXT_BODY_MAX_CHARS - len(self.reply_prefix)):
            # Not saved to the wrapper's database: without one it would warn with the whole message in the logs.
            ret = self.wa.send_text(to, self.prefixed(piece), reply_to_message_id=reply_to, save_to_db=False)
            reply_to = sent_message_id(ret)
            ids.append(reply_to)
        return ids

    def send_interactive(self, to: str, reply_to: str, interactive: dict) -> str:
        """Sends an interactive message (reply buttons or a list) and returns its id. whatsapp-wrapper has no method
        for these yet, so the message goes through its public POST, which keeps the error handler."""
        data = MessageObject(to, reply_to_message_id=reply_to).base_data
        data['type'] = 'interactive'
        data['interactive'] = {**interactive, 'body': {'text': self.prefixed(interactive['body']['text'])}}
        response = self.wa.post_request(MESSAGES_ENDPOINT, data=data, base_url=self.wa.mobile_url)
        return sent_message_id(response.json())

    def send_buttons(self, to: str, body: str, reply_to: str, language: str, media_id: str) -> str:
        """Sends body with one reply button per action and returns the id of the message."""
        return self.send_interactive(to, reply_to, {
            'type': 'button',
            'body': {'text': body},
            'action': {'buttons': [
                {'type': 'reply', 'reply': {'id': build_reply_id(action, signed_media_id(to, media_id)),
                                            'title': get_localized_message(language, f'{action}_button')}}
                for action in ACTIONS
            ]},
        })

    def send_language_menu(self, to: str, reply_to: str, language: str, media_id: str) -> str:
        """Sends the list of languages to translate into and returns the id of the message."""
        return self.send_interactive(to, reply_to, {
            'type': 'list',
            'body': {'text': get_localized_message(language, 'translate_menu_prompt')},
            'action': {
                'button': get_localized_message(language, 'translate_menu_button')[:BUTTON_TITLE_MAX_CHARS],
                'sections': [{
                    'title': get_localized_message(language, 'translate_menu_section')[:LIST_ROW_TITLE_MAX_CHARS],
                    'rows': [{'id': build_reply_id(TRANSLATE, signed_media_id(to, media_id), iso),
                              'title': option.label[:LIST_ROW_TITLE_MAX_CHARS]}
                             for iso, option in LANGUAGES.items()],
                }],
            },
        })

    def send_transcription(self, to: str, transcription: str, reply_to: str, language: str,
                           media_id: str) -> tuple[list[str], bool]:
        """Sends the transcription with the action buttons. Returns the ids a reply can point to, the message that
        shows the transcription first, and whether all of it went out (False: a later piece or the buttons failed)."""
        header = get_localized_message(language, 'header')
        text = titled(bold(header), transcription)
        if len(self.prefixed(text)) <= BUTTONS_BODY_MAX_CHARS:
            return [self.send_buttons(to, text, reply_to, language, media_id)], True
        # Once a piece is out, a failure is not raised: Meta's retry would send the whole transcription again.
        ids = []
        try:
            self.send_text(to, text, reply_to, sent=ids)
            ids.append(self.send_buttons(to, get_localized_message(language, 'actions_prompt'), ids[-1], language,
                                         media_id))
        except WHATSAPP_ERRORS as e:
            if not ids:
                raise
            print(f"Sent the transcription in part, up to {short_id(ids[-1])}: {describe(e)}")
            return ids, False
        return ids, True
