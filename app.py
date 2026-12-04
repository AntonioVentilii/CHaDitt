import functools
import hashlib
import hmac
import html
import threading

import requests
from flask import Flask, Request, abort, jsonify, request

from configs import (APP_SECRET, DEBUG_CHAT_IDS, IS_TESTING, LOCAL_DEV_URL, MOBILE_ID, TEST_WEBHOOK_ENABLED,
                     WEBHOOK_VERIFY_TOKEN)
from message_processor import DEBUG_REPLY_PREFIX, MessageProcessor, StillHandling
from webhook import read_webhook

# Meta's webhook POSTs are a few KB; anything far larger is refused (413) before the signature check reads it.
WEBHOOK_MAX_BYTES = 1024 * 1024

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = WEBHOOK_MAX_BYTES

# Meta signs every webhook POST with the app secret: X-Hub-Signature-256 = 'sha256=' + HMAC-SHA256(body).
SIGNATURE_HEADER = 'X-Hub-Signature-256'
SIGNATURE_PREFIX = 'sha256='
LOCAL_DEV_TIMEOUT_SECONDS = 5
# The test route answers only once it has handled the message (a voice note takes long): production waits this long
# for that answer, then carries on, the webhook delivered.
LOCAL_DEV_ANSWER_WAIT_SECONDS = 1

message_processor = MessageProcessor()


# functools.cache alone can build twice when two first test webhooks arrive together (gunicorn runs threads), and
# the second processor would not know the first one's transcriptions: the lock makes the first call build it alone.
TEST_PROCESSOR_LOCK = threading.Lock()


@functools.cache
def build_test_message_processor() -> MessageProcessor:
    return MessageProcessor(reply_prefix=DEBUG_REPLY_PREFIX, only_senders=DEBUG_CHAT_IDS)


def test_message_processor() -> MessageProcessor:
    """The test route's processor: it answers only DEBUG_CHAT_IDS and marks its replies. Built on the first test
    webhook, so production never builds it; it keeps its own memory, apart from production's."""
    with TEST_PROCESSOR_LOCK:
        return build_test_message_processor()


def only_about_debug_senders(data: dict) -> bool:
    """Whether a webhook POST may go to the developer's machine: every change is for this bot's number (the webhook
    is shared with another app), and every message comes from, and every status goes to, one of DEBUG_CHAT_IDS.
    Other users' messages never leave production."""
    messages, statuses, others, no_number = read_webhook(data, MOBILE_ID)
    people = [message['from'] for message, _ in messages] + [status.get('recipient_id') for status in statuses]
    return not others and not no_number and bool(people) and all(person in DEBUG_CHAT_IDS for person in people)


def forward_to_local_dev(req: Request) -> None:
    """Best effort: copies a signed webhook to the developer's machine and logs how it went; production answers Meta
    whatever happens here. The caller checks that LOCAL_DEV_URL is set and that the POST is only about debug senders.
    The log lines leave the URL out: it reaches the developer's machine."""
    local_dev_url = f'{LOCAL_DEV_URL}/test/webhook'
    headers = {'Content-Type': 'application/json', SIGNATURE_HEADER: req.headers.get(SIGNATURE_HEADER, '')}
    try:
        response = requests.post(local_dev_url, headers=headers, data=req.data,
                                 timeout=(LOCAL_DEV_TIMEOUT_SECONDS, LOCAL_DEV_ANSWER_WAIT_SECONDS))
    except requests.ReadTimeout:
        print("Forwarded to the developer's machine, which is still handling it")
    except requests.RequestException as e:
        print(f"Failed to forward to the developer's machine: {type(e).__name__}")
    else:
        print(f"Forwarded to the developer's machine: status {response.status_code}")


def has_valid_signature(req: Request) -> bool:
    if not APP_SECRET:
        print("APP_SECRET is not set: rejecting the webhook")
        return False
    expected = SIGNATURE_PREFIX + hmac.new(APP_SECRET.encode(), req.get_data(), hashlib.sha256).hexdigest()
    # Bytes, not str: compare_digest raises on a str with a character outside ASCII, which anyone can send.
    return hmac.compare_digest(expected.encode(), req.headers.get(SIGNATURE_HEADER, '').encode())


def require_valid_signature(req: Request):
    if not has_valid_signature(req):
        abort(401)


@app.errorhandler(StillHandling)
def still_handling(e: StillHandling):
    # Not a 200: if the thread still handling the message fails, Meta's next try handles it.
    return f'Still handling {len(e.args[0])} message(s)', 503


@app.route('/')
def home():
    return "Audio Transcription Running", 200


@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        mode = request.args.get('hub.mode')
        verify_token = request.args.get('hub.verify_token', '')
        challenge = request.args.get('hub.challenge', '')
        # An unset token verifies nothing, and the challenge (Meta sends a number) goes back escaped, as plain text,
        # never as a page.
        if mode == 'subscribe' and WEBHOOK_VERIFY_TOKEN and hmac.compare_digest(
                verify_token.encode(), WEBHOOK_VERIFY_TOKEN.encode()):
            print('Webhook verified')
            return html.escape(challenge), 200, {'Content-Type': 'text/plain; charset=utf-8'}
        return 'Webhook verification failed', 403

    # The route takes GET and POST only, so this is a POST.
    require_valid_signature(request)
    data = request.json
    if IS_TESTING and LOCAL_DEV_URL and only_about_debug_senders(data):
        forward_to_local_dev(request)
    result = message_processor.process_webhook_post_request(data)
    return jsonify(result)


@app.route('/test/webhook', methods=['POST'])
def test():
    if not TEST_WEBHOOK_ENABLED:
        abort(404)
    require_valid_signature(request)
    data = request.json
    result = test_message_processor().process_webhook_post_request(data)
    return jsonify(result)


if __name__ == '__main__':
    app.run()
