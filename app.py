import hashlib
import hmac

import requests
from flask import Flask, abort, jsonify, request

from configs import APP_SECRET, IS_TESTING, LOCAL_DEV_URL, TEST_WEBHOOK_ENABLED, WEBHOOK_VERIFY_TOKEN
from message_processor import MessageProcessor

app = Flask(__name__)

# Meta signs every webhook POST with the app secret: X-Hub-Signature-256 = 'sha256=' + HMAC-SHA256(body).
SIGNATURE_HEADER = 'X-Hub-Signature-256'
SIGNATURE_PREFIX = 'sha256='
LOCAL_DEV_TIMEOUT_SECONDS = 5

message_processor = MessageProcessor()


def forward_to_local_dev(req):
    if not LOCAL_DEV_URL:
        return "LOCAL_DEV_URL is not set", 500
    local_dev_url = f'{LOCAL_DEV_URL}/test/webhook'
    headers = {'Content-Type': 'application/json', SIGNATURE_HEADER: req.headers.get(SIGNATURE_HEADER, '')}
    try:
        response = requests.post(local_dev_url, headers=headers, data=req.data, timeout=LOCAL_DEV_TIMEOUT_SECONDS)
    except requests.RequestException as e:
        print(f"Failed to forward to local dev url {local_dev_url}: {e}")
        return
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
    result = message_processor.process_webhook_post_request(data, debug=True)
    return jsonify(result)


if __name__ == '__main__':
    app.run(debug=True)
