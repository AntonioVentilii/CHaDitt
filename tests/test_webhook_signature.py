import hashlib
import hmac
import json
import threading
import time
import unittest
from unittest import mock

import app

SECRET = 'test-secret'
DEBUG_SENDER = '39999'


def body(*changes) -> bytes:
    return json.dumps({'entry': [{'changes': [{'value': value} for value in changes]}]}).encode()


def change(phone_number_id: str = app.MOBILE_ID, sender: str = DEBUG_SENDER) -> dict:
    return {'metadata': {'phone_number_id': phone_number_id}, 'messages': [{'from': sender, 'id': 'wamid.1'}]}


BODY = body(change())
# A POST of the other app that shares the webhook.
OTHER_BODY = body(change('other'))


def signature(body: bytes, secret: str = SECRET) -> str:
    return 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


class WebhookTestCase(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        patches = [
            mock.patch.object(app, 'APP_SECRET', SECRET),
            mock.patch.object(app, 'IS_TESTING', False),
            mock.patch.object(app, 'DEBUG_CHAT_IDS', [DEBUG_SENDER]),
            mock.patch.object(app.message_processor, 'process_webhook_post_request',
                              return_value={'success': True}),
        ]
        self.process = [p.start() for p in patches][-1]
        for p in patches:
            self.addCleanup(p.stop)

    def post(self, path: str, headers: dict, body: bytes = BODY):
        return self.client.post(path, data=body, content_type='application/json', headers=headers)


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

    def test_a_signature_outside_ascii_is_rejected_not_an_error(self):
        response = self.post('/webhook', {'X-Hub-Signature-256': 'sha256=\u00e9'})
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
        self.assertTrue(response.content_type.startswith('text/plain'))

    def test_the_challenge_goes_back_escaped(self):
        with mock.patch.object(app, 'WEBHOOK_VERIFY_TOKEN', 'token'):
            response = self.client.get('/webhook?hub.mode=subscribe&hub.verify_token=token&hub.challenge=<b>1</b>')
        self.assertEqual(response.data, b'&lt;b&gt;1&lt;/b&gt;')

    def test_verification_fails_with_a_wrong_token(self):
        with mock.patch.object(app, 'WEBHOOK_VERIFY_TOKEN', 'token'):
            response = self.client.get('/webhook?hub.mode=subscribe&hub.verify_token=other&hub.challenge=42')
        self.assertEqual(response.status_code, 403)

    def test_an_unset_token_verifies_nothing(self):
        for token in (None, ''):
            with mock.patch.object(app, 'WEBHOOK_VERIFY_TOKEN', token):
                response = self.client.get('/webhook?hub.mode=subscribe&hub.challenge=42')
            self.assertEqual(response.status_code, 403, token)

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

    def test_another_apps_webhook_is_not_forwarded(self):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app.requests, 'post') as post:
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(OTHER_BODY)}, OTHER_BODY)
        self.assertEqual(response.status_code, 200)
        post.assert_not_called()

    def test_a_post_mixing_the_other_apps_change_is_not_forwarded(self):
        mixed = body(change(), change('other'))
        self.assert_not_forwarded(mixed)

    def test_another_users_message_is_not_forwarded(self):
        self.assert_not_forwarded(body(change(sender='39123')))

    def test_a_message_with_no_phone_number_is_not_forwarded(self):
        username = {'id': 'wamid.2', 'from_user_id': 'IT.123', 'type': 'text', 'text': {'body': 'ciao'}}
        mixed = change()
        mixed['messages'].append(username)
        self.assert_not_forwarded(body(mixed))

    def test_a_status_for_another_user_is_not_forwarded(self):
        statuses = body({'metadata': {'phone_number_id': app.MOBILE_ID},
                         'statuses': [{'id': 'wamid.1', 'status': 'read', 'recipient_id': '39123'}]})
        self.assert_not_forwarded(statuses)

    def assert_not_forwarded(self, data: bytes):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app.requests, 'post') as post:
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(data)}, data)
        self.assertEqual(response.status_code, 200)
        post.assert_not_called()

    def test_a_body_over_the_limit_is_refused_unread(self):
        huge = b'x' * (app.WEBHOOK_MAX_BYTES + 1)
        response = self.post('/webhook', {'X-Hub-Signature-256': signature(huge)}, huge)
        self.assertEqual(response.status_code, 413)
        self.process.assert_not_called()

    def test_a_slow_answer_from_local_dev_counts_as_delivered(self):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app.requests, 'post', side_effect=app.requests.ReadTimeout('slow')) as post:
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(post.call_args.kwargs['timeout'], (app.LOCAL_DEV_TIMEOUT_SECONDS,
                                                            app.LOCAL_DEV_ANSWER_WAIT_SECONDS))
        self.process.assert_called_once()

    def test_unreachable_local_dev_does_not_stop_production(self):
        with mock.patch.object(app, 'IS_TESTING', True), mock.patch.object(app, 'LOCAL_DEV_URL', 'http://dev'), \
                mock.patch.object(app.requests, 'post', side_effect=app.requests.ConnectionError('down')):
            response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        self.process.assert_called_once()


class WebhookAnswerTest(WebhookTestCase):
    def test_a_message_still_being_handled_is_answered_503(self):
        self.process.side_effect = app.StillHandling(['wamid.1'])
        response = self.post('/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 503)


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

    def test_enabled_and_signed_is_processed_by_the_test_processor(self):
        test_processor = mock.Mock()
        test_processor.process_webhook_post_request.return_value = {'success': True}
        with mock.patch.object(app, 'TEST_WEBHOOK_ENABLED', True), \
                mock.patch.object(app, 'test_message_processor', return_value=test_processor):
            response = self.post('/test/webhook', {'X-Hub-Signature-256': signature(BODY)})
        self.assertEqual(response.status_code, 200)
        test_processor.process_webhook_post_request.assert_called_once_with(json.loads(BODY))
        self.process.assert_not_called()

    def test_test_processor_marks_replies_and_answers_only_debug_senders(self):
        test_processor = app.test_message_processor()
        self.assertEqual(test_processor.whatsapp.prefixed('hi'), '*DEBUG*: hi')
        self.assertIs(test_processor.only_senders, app.DEBUG_CHAT_IDS)
        self.assertEqual(app.message_processor.whatsapp.prefixed('hi'), 'hi')
        self.assertIsNone(app.message_processor.only_senders)

    def test_test_processor_marks_the_failure_reply_too(self):
        test_processor = app.test_message_processor()
        with mock.patch.object(test_processor.whatsapp, 'wa') as wa:
            test_processor.send_failure('39123', 'wamid.1', 'it')
        self.assertTrue(wa.send_text.call_args.args[1].startswith('*DEBUG*: '))

    def test_test_processor_marks_the_transcription_and_its_buttons_first(self):
        test_processor = app.test_message_processor()
        with mock.patch.object(test_processor.whatsapp, 'wa') as wa:
            test_processor.whatsapp.send_transcription('39123', 'x' * 5000, 'wamid.1', 'it', 'media1')
        texts = [call.args[1] for call in wa.send_text.call_args_list]
        self.assertTrue(texts[0].startswith('*DEBUG*: *'))
        self.assertGreater(len(texts), 1)
        self.assertTrue(all(text.startswith('*DEBUG*: ') and len(text) <= 4096 for text in texts))
        buttons = wa.post_request.call_args.kwargs['data']['interactive']
        self.assertTrue(buttons['body']['text'].startswith('*DEBUG*: '))

    def test_concurrent_first_calls_build_one_test_processor(self):
        app.build_test_message_processor.cache_clear()
        built = []

        def slow_build(**kwargs):
            time.sleep(0.05)
            built.append(kwargs)
            return mock.Mock()

        with mock.patch.object(app, 'MessageProcessor', side_effect=slow_build):
            threads = [threading.Thread(target=app.test_message_processor) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        app.build_test_message_processor.cache_clear()
        self.assertEqual(len(built), 1)


if __name__ == '__main__':
    unittest.main()
