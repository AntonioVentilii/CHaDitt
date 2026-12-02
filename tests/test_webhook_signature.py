import hashlib
import hmac
import json
import os
import unittest
from unittest import mock

for name in ('GRAPH_API_TOKEN', 'MOBILE_ID', 'OPENAI_API_KEY'):
    os.environ.setdefault(name, 'dummy')

import app  # noqa: E402

SECRET = 'test-secret'
BODY = json.dumps({'entry': [{'changes': [{'value': {}}]}]}).encode()


def signature(body: bytes, secret: str = SECRET) -> str:
    return 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


class WebhookTestCase(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        patches = [
            mock.patch.object(app, 'APP_SECRET', SECRET),
            mock.patch.object(app, 'IS_TESTING', False),
            mock.patch.object(app.message_processor, 'process_webhook_post_request',
                              return_value={'success': True}),
        ]
        self.process = [p.start() for p in patches][-1]
        for p in patches:
            self.addCleanup(p.stop)

    def post(self, path: str, headers: dict):
        return self.client.post(path, data=BODY, content_type='application/json', headers=headers)


class WebhookSignatureTest(WebhookTestCase):
    def test_valid_signature_is_processed(self):
        response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        self.process.assert_called_once()

    def test_missing_signature_is_rejected(self):
        response = self.post('/webhook', {})
        self.assertEqual(response.status_code, 401)
        self.process.assert_not_called()

    def test_wrong_secret_is_rejected(self):
        response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY, 'other-secret')})
        self.assertEqual(response.status_code, 401)
        self.process.assert_not_called()

    def test_tampered_body_is_rejected(self):
        response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY + b' ')})
        self.assertEqual(response.status_code, 401)
        self.process.assert_not_called()

    def test_unset_secret_rejects_everything(self):
        with mock.patch.object(app, 'APP_SECRET', ''):
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY, '')})
        self.assertEqual(response.status_code, 401)
        self.process.assert_not_called()

    def test_get_verification_needs_no_signature(self):
        with mock.patch.object(app, 'WEBHOOK_VERIFY_TOKEN', 'token'):
            response = self.client.get('/webhook?hub.mode=subscribe&hub.verify_token=token&hub.challenge=42')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b'42')

    def test_unsigned_webhook_is_not_forwarded(self):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app, 'forward_to_local_dev') as forward:
            response = self.post('/webhook', {})
        self.assertEqual(response.status_code, 401)
        forward.assert_not_called()

    def test_signed_webhook_is_forwarded_with_its_signature(self):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app.requests, 'post') as post:
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        post.assert_called_once()
        self.assertEqual(post.call_args.args, ('http://dev/test/webhook',))
        self.assertEqual(post.call_args.kwargs['headers']['X-Hub-Signature-256'], signature(BODY))
        self.process.assert_called_once()

    def test_unreachable_local_dev_does_not_stop_production(self):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app.requests, 'post', side_effect=app.requests.ConnectionError('down')):
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        self.process.assert_called_once()


class TestWebhookRouteTest(WebhookTestCase):
    def test_closed_unless_enabled(self):
        with mock.patch.object(app, 'TEST_WEBHOOK_ENABLED', False):
            response = self.post('/test/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 404)
        self.process.assert_not_called()

    def test_enabled_still_needs_a_signature(self):
        with mock.patch.object(app, 'TEST_WEBHOOK_ENABLED', True):
            response = self.post('/test/webhook', {})
        self.assertEqual(response.status_code, 401)
        self.process.assert_not_called()

    def test_enabled_and_signed_is_processed_in_debug(self):
        with mock.patch.object(app, 'TEST_WEBHOOK_ENABLED', True):
            response = self.post('/test/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        self.process.assert_called_once_with(json.loads(BODY), debug=True)


if __name__ == '__main__':
    unittest.main()
