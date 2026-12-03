import unittest
from unittest import mock

import requests
from openai import OpenAIError

import message_processor as mp
from whatsapp_errors import MetaError, raise_with_meta_error


class MetaErrorTest(unittest.TestCase):
    def test_keeps_meta_answer(self):
        response = mock.Mock(status_code=400, text='{"error": "bad"}')
        with self.assertRaisesRegex(MetaError, 'Meta answered 400: {"error": "bad"}'):
            raise_with_meta_error(None, response, {})


class SideCallsTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()
        self.whatsapp = self.processor.whatsapp
        self.whatsapp.wa = mock.Mock()

    def test_whatsapp_errors_are_logged_not_raised(self):
        for error in (MetaError('refused'), requests.ConnectionError('down')):
            self.whatsapp.wa.send_reaction.side_effect = error
            self.whatsapp.wa.mark_as_read.side_effect = error
            self.whatsapp.wa.send_text.side_effect = error
            self.whatsapp.send_reaction('39123', 'wamid.1', mp.DONE_REACTION)
            self.whatsapp.mark_as_read('wamid.1')
            self.processor.send_failure('39123', 'wamid.1', 'it')

    def test_a_bug_is_not_swallowed(self):
        self.whatsapp.wa.send_reaction.side_effect = TypeError('bug')
        with self.assertRaises(TypeError):
            self.whatsapp.send_reaction('39123', 'wamid.1', mp.DONE_REACTION)


class LanguageDetectionFailureTest(unittest.TestCase):
    def test_openai_failure_tells_the_sender(self):
        processor = mp.MessageProcessor()
        message = {'from': '39123', 'id': 'wamid.1', 'text': {'body': 'english please'}}
        with mock.patch.object(mp, 'get_intended_language_iso', side_effect=OpenAIError('down')), \
                mock.patch.object(processor, 'send_failure') as send_failure:
            processor.process_text(message, '39123')
        send_failure.assert_called_once_with('39123', 'wamid.1', 'it')


if __name__ == '__main__':
    unittest.main()
