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
from tests.test_helpers import failed_at, openai_refusal
from translations import get_localized_message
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
        undecodable = failed_at('measure', ValueError('ffmpeg could not decode the audio'))
        with mock.patch.object(processor, 'transcribe', side_effect=undecodable):
            processor.process_audio(message, '39123')
        self.assert_unreadable(processor)

    def test_a_file_openai_refuses_is_answered_not_retried(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}
        with mock.patch.object(processor, 'transcribe', side_effect=failed_at('transcribe', openai_refusal())):
            processor.process_audio(message, '39123')
        self.assert_unreadable(processor)

    def test_a_failure_a_retry_may_fix_is_raised(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}
        for down in (failed_at('transcribe', OpenAIError('down')), failed_at('download', openai_refusal())):
            with mock.patch.object(processor, 'transcribe', side_effect=down), self.assertRaises(StageError):
                processor.process_audio(message, '39123')

    def assert_unreadable(self, processor: mp.MessageProcessor):
        """The sender is asked to record the voice note again, not to retry it."""
        unreadable = get_localized_message('it', 'voice_note_unreadable')
        processor.whatsapp.send_text.assert_called_once_with('39123', unreadable, 'wamid.1')


if __name__ == '__main__':
    unittest.main()
