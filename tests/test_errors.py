import os
import tempfile
import unittest
from unittest import mock

import requests
from openai import OpenAIError

import message_processor as mp
import text_handlers
import transcription
from stages import StageError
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
        with mock.patch.object(text_handlers, 'get_intended_language_iso', side_effect=OpenAIError('down')), \
                mock.patch.object(processor, 'send_failure') as send_failure:
            processor.process_text(message, '39123')
        send_failure.assert_called_once_with('39123', 'wamid.1', 'it')



class TextRoutingTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()

    def route(self, body: str) -> str:
        message = {'from': '39123', 'id': 'wamid.2', 'context': {'id': 'wamid.Q'}, 'text': {'body': body}}
        with mock.patch.object(self.processor, 'process_typed_choice') as typed, \
                mock.patch.object(self.processor, 'process_language_request') as language_request:
            self.processor.process_text(message, '39123')
        return 'choice' if typed.called else 'language' if language_request.called else 'none'

    def test_a_language_request_quoting_another_message_is_a_language_request(self):
        self.assertEqual(self.route('English please'), 'language')

    def test_a_reply_to_a_transcription_in_memory_is_a_choice(self):
        self.processor.set_user_transcription('39123', 'wamid.Q', 'ciao', 'wamid.Q')
        self.assertEqual(self.route('English please'), 'choice')

    def test_a_typed_number_is_a_choice_even_when_the_transcription_is_gone(self):
        self.assertEqual(self.route('2'), 'choice')

class TranscribeTest(unittest.TestCase):
    def test_the_audio_files_are_deleted_once_read(self):
        with tempfile.TemporaryDirectory() as folder:
            ogg, mp3 = os.path.join(folder, 'v.ogg'), os.path.join(folder, 'v.mp3')
            for path in (ogg, mp3):
                open(path, 'w').close()
            processor = mp.MessageProcessor()
            processor.whatsapp = mock.Mock()
            processor.whatsapp.download_media.return_value = ogg
            with mock.patch.object(transcription, 'audio_seconds', return_value=5.0), \
                    mock.patch.object(transcription, 'convert_audio_to_mp3', return_value=mp3), \
                    mock.patch.object(transcription, 'speech_to_text', side_effect=OpenAIError('down')), \
                    self.assertRaises(StageError):
                processor.transcribe('media1')
            self.assertEqual(os.listdir(folder), [])

    def test_a_retry_after_a_failed_reply_reuses_the_transcription(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        processor.whatsapp.send_transcription.side_effect = [MetaError('refused'), (['wamid.T'], True)]
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}
        with mock.patch.object(processor, 'transcribe', return_value='ciao') as transcribe:
            with self.assertRaises(StageError):
                processor.process_audio(message, '39123')
            processor.process_audio(message, '39123')
        transcribe.assert_called_once()
        self.assertEqual(processor.get_user_transcription('39123', 'wamid.T'), ('ciao', 'wamid.T'))

    def test_an_empty_transcription_is_not_kept(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}
        with mock.patch.object(processor, 'transcribe', return_value=''):
            processor.process_audio(message, '39123')
        self.assertIsNone(processor.transcriptions.get(('39123', 'wamid.1')))

    def test_a_file_that_cannot_be_measured_is_answered_not_retried(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}
        with mock.patch.object(processor, 'transcribe', side_effect=StageError('measure')), \
                mock.patch.object(processor, 'send_failure') as send_failure:
            processor.process_audio(message, '39123')
        send_failure.assert_called_once()


if __name__ == '__main__':
    unittest.main()
