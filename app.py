import functools
import hashlib
import hmac
import os
import threading

import requests
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request

from configs import DEBUG_CHAT_IDS
from message_processor import DEBUG_REPLY_PREFIX, MessageProcessor

app = Flask(__name__)

load_dotenv()

WEBHOOK_VERIFY_TOKEN = os.getenv('WEBHOOK_VERIFY_TOKEN')
# Meta signs every webhook POST with the app secret: X-Hub-Signature-256 = 'sha256=' + HMAC-SHA256(body).
APP_SECRET = os.getenv('APP_SECRET', '')
SIGNATURE_HEADER = 'X-Hub-Signature-256'
SIGNATURE_PREFIX = 'sha256='

TRUE_VALUES = ['true', '1', 't', 'y', 'yes']
IS_TESTING = os.getenv('IS_TESTING', 'false').lower() in TRUE_VALUES
# The debug route that a testing deploy forwards to; set only on a developer's machine, never on Heroku.
TEST_WEBHOOK_ENABLED = os.getenv('TEST_WEBHOOK_ENABLED', 'false').lower() in TRUE_VALUES
LOCAL_DEV_URL = os.getenv('LOCAL_DEV_URL', '').strip()
LOCAL_DEV_TIMEOUT_SECONDS = 5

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


def forward_to_local_dev(req) -> None:
    """Best effort: copies a signed webhook to the developer's machine and logs how it went; production answers Meta
    whatever happens here. The caller checks that LOCAL_DEV_URL is set."""
    local_dev_url = f'{LOCAL_DEV_URL}/test/webhook'
    headers = {'Content-Type': 'application/json', SIGNATURE_HEADER: req.headers.get(SIGNATURE_HEADER, '')}
    try:
        response = requests.post(local_dev_url, headers=headers, data=req.data, timeout=LOCAL_DEV_TIMEOUT_SECONDS)
    except requests.RequestException as e:
        print(f"Failed to forward to local dev url {local_dev_url}: {e}")
    else:
        print(f"Forwarded to local dev url {local_dev_url} with status code: {response.status_code}")


def has_valid_signature(req) -> bool:
    if not APP_SECRET:
        print("APP_SECRET is not set: rejecting the webhook")
        return False
    expected = SIGNATURE_PREFIX + hmac.new(APP_SECRET.encode(), req.get_data(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, req.headers.get(SIGNATURE_HEADER, ''))


def require_valid_signature(req):
    if not has_valid_signature(req):
        abort(401)


@app.route('/')
def home():
    return "Audio Transcription Running", 200


@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        mode = request.args.get('hub.mode')
        verify_token = request.args.get('hub.verify_token')
        challenge = request.args.get('hub.challenge')

        if mode == 'subscribe' and verify_token == WEBHOOK_VERIFY_TOKEN:
            print('Webhook verified')
            return challenge, 200
        return 'Webhook verification failed', 403

    elif request.method == 'POST':
        require_valid_signature(request)
        if IS_TESTING and LOCAL_DEV_URL:
            forward_to_local_dev(request)
        data = request.json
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
    app.run(debug=True)
