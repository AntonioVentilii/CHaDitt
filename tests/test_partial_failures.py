import unittest
from unittest import mock

import requests

import actions
import message_processor as mp
from openai_wrapper import language
from stages import StageError
from whatsapp_errors import MediaGone, MetaError, raise_with_meta_error
from whatsapp_messages import WhatsApp

AUDIO = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}


def sent(message_id: str) -> dict:
    return {'messages': [{'id': message_id}]}


class MediaGoneTest(unittest.TestCase):
    def setUp(self):
        self.whatsapp = WhatsApp()
        self.whatsapp.wa = mock.Mock()

    def test_meta_error_keeps_the_status(self):
        with self.assertRaises(MetaError) as raised:
            raise_with_meta_error(None, mock.Mock(status_code=404, text='gone'), {})
        self.assertEqual(raised.exception.status, 404)

    def test_a_media_id_graph_no_longer_has_is_gone(self):
        self.whatsapp.wa.get_media.side_effect = MetaError('Meta answered 404', 404)
        with self.assertRaises(MediaGone):
            self.whatsapp.download_media('media1')

    def test_any_other_failure_stays_what_it_was(self):
        for error in (MetaError('Meta answered 500', 500), requests.ConnectionError('down')):
            self.whatsapp.wa.get_media.side_effect = error
            with self.assertRaises(type(error)):
                self.whatsapp.download_media('media1')


class PartlySentTranscriptionTest(unittest.TestCase):
    def setUp(self):
        self.whatsapp = WhatsApp()
        self.whatsapp.wa = mock.Mock()

    def test_failed_buttons_after_the_text_are_not_raised(self):
        self.whatsapp.wa.send_text.return_value = sent('wamid.T')
        self.whatsapp.wa.post_request.side_effect = MetaError('Meta answered 500', 500)
        ids, whole = self.whatsapp.send_transcription('39123', 'x' * 2000, 'wamid.1', 'it', 'media1')
        self.assertEqual((ids, whole), (['wamid.T'], False))

    def test_a_later_piece_that_fails_is_reported_not_raised(self):
        self.whatsapp.wa.send_text.side_effect = [sent('wamid.T1'), MetaError('Meta answered 500', 500)]
        ids, whole = self.whatsapp.send_transcription('39123', 'x' * 10500, 'wamid.1', 'it', 'media1')
        self.assertEqual((ids, whole), (['wamid.T1'], False))
        self.whatsapp.wa.post_request.assert_not_called()

    def test_a_transcription_cut_short_is_marked_failed_not_done(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        processor.whatsapp.send_transcription.return_value = (['wamid.T1'], False)
        with mock.patch.object(processor, 'transcribe', return_value='ciao'):
            processor.process_audio(AUDIO, '39123')
        processor.whatsapp.send_reaction.assert_called_with('39123', 'wamid.1', mp.FAILED_REACTION)
        self.assertEqual(processor.get_user_transcription('39123', 'wamid.T1'), ('ciao', 'wamid.T1'))

    def test_an_action_the_bot_never_sent_is_stopped_before_any_cost(self):
        processor = mp.MessageProcessor()
        processor.whatsapp = mock.Mock()
        tap = {'id': 'wamid.B', 'from': '39123', 'type': 'interactive', 'context': {'id': 'wamid.T'}}
        with mock.patch.object(processor, 'transcribe') as transcribe, mock.patch('builtins.print') as printed:
            processor.process_action(tap, '39123', 'dance\n[audio] forged', 'media1')
        transcribe.assert_not_called()
        processor.whatsapp.send_reaction.assert_not_called()
        self.assertNotIn('forged', printed.call_args.args[0])

    def test_a_failure_before_anything_went_out_is_raised(self):
        self.whatsapp.wa.send_text.side_effect = requests.ConnectionError('down')
        with self.assertRaises(requests.ConnectionError):
            self.whatsapp.send_transcription('39123', 'x' * 2000, 'wamid.1', 'it', 'media1')


class RetranscribeTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()
        self.processor.whatsapp = mock.Mock()

    def test_a_voice_note_whatsapp_no_longer_has_reads_as_forgotten(self):
        self.processor.whatsapp.download_media.side_effect = MediaGone('media1')
        self.assertEqual(self.processor.transcribe_again(AUDIO, '39123', 'media1', 'wamid.B'), '')

    def test_a_download_that_may_work_next_time_is_raised(self):
        self.processor.whatsapp.download_media.side_effect = requests.ConnectionError('down')
        with self.assertRaises(StageError):
            self.processor.transcribe_again(AUDIO, '39123', 'media1', 'wamid.B')


class EmptyAnswersTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()
        self.processor.whatsapp = mock.Mock()

    def test_an_empty_action_answer_is_an_error(self):
        with mock.patch.object(actions, 'summarize_text', return_value=''), self.assertRaises(ValueError):
            actions.run_action('summarize', 'testo')

    def test_a_silent_voice_note_is_explained(self):
        with mock.patch.object(self.processor, 'transcribe', return_value=''):
            self.processor.process_audio(AUDIO, '39123')
        self.assertIn('vocale', self.processor.whatsapp.send_text.call_args.args[1])

    def test_no_language_in_the_answer_is_a_failure(self):
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'text', 'text': {'body': 'boh'}}
        with mock.patch.object(language, 'simple_query', return_value=' '), \
                mock.patch.object(self.processor, 'send_failure') as send_failure:
            self.processor.process_text(message, '39123')
        send_failure.assert_called_once()


if __name__ == '__main__':
    unittest.main()
