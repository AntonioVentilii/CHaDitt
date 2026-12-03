import unittest
from unittest import mock

import limits
import message_processor as mp
import transcription
from limits import (ALLOWED, LIMITED, MESSAGES_PER_HOUR, STILL_LIMITED, VOICE_NOTE_MAX_MINUTES, RateLimit,
                    VoiceNoteTooLong, check_voice_note_length)
from whatsapp_errors import MetaError


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class RateLimitTest(unittest.TestCase):
    def test_lets_the_limit_through_then_tells_once(self):
        rate_limit = RateLimit(limit=2, window=60, clock=Clock())
        states = [rate_limit.check('39123', f'wamid.{number}') for number in range(4)]
        self.assertEqual(states, [ALLOWED, ALLOWED, LIMITED, STILL_LIMITED])

    def test_a_warning_that_failed_to_go_out_is_given_again(self):
        rate_limit = RateLimit(limit=1, window=60, clock=Clock())
        rate_limit.check('39123', 'wamid.1')
        self.assertEqual(rate_limit.check('39123', 'wamid.2'), LIMITED)
        rate_limit.untell('39123')
        self.assertEqual(rate_limit.check('39123', 'wamid.3'), LIMITED)

    def test_a_message_sent_again_is_counted_once(self):
        rate_limit = RateLimit(limit=1, window=60, clock=Clock())
        self.assertEqual([rate_limit.check('39123', 'wamid.1') for _ in range(3)], [ALLOWED] * 3)
        self.assertEqual(rate_limit.check('39123', 'wamid.2'), LIMITED)

    def test_counts_each_sender_apart(self):
        rate_limit = RateLimit(limit=1, window=60, clock=Clock())
        self.assertEqual([rate_limit.check('a', 'wamid.1'), rate_limit.check('b', 'wamid.2')], [ALLOWED, ALLOWED])

    def test_lets_through_again_once_the_window_moves_on(self):
        clock = Clock()
        rate_limit = RateLimit(limit=1, window=60, clock=clock)
        rate_limit.check('39123', 'wamid.1')
        self.assertEqual(rate_limit.check('39123', 'wamid.2'), LIMITED)
        clock.now = 61
        self.assertEqual(rate_limit.check('39123', 'wamid.2'), ALLOWED)
        self.assertEqual(rate_limit.check('39123', 'wamid.3'), LIMITED)

    def test_remembers_only_the_senders_seen_most_recently(self):
        rate_limit = RateLimit(limit=1, window=60, senders_kept=2, clock=Clock())
        for sender in 'abc':
            rate_limit.check(sender, f'wamid.{sender}')
        self.assertEqual(list(rate_limit.senders), ['b', 'c'])


class VoiceNoteLengthTest(unittest.TestCase):
    def setUp(self):
        ffmpeg_path = mock.patch.object(limits, 'get_ffmpeg_path', return_value='/usr/bin/ffmpeg')
        ffmpeg_path.start()
        self.addCleanup(ffmpeg_path.stop)

    def test_up_to_the_limit_passes(self):
        check_voice_note_length(VOICE_NOTE_MAX_MINUTES * 60)

    def test_over_the_limit_raises(self):
        with self.assertRaises(VoiceNoteTooLong):
            check_voice_note_length(VOICE_NOTE_MAX_MINUTES * 60 + 1)

    def test_reads_ffmpegs_duration(self):
        ffmpeg = mock.Mock(stderr=b"Input #0, ogg, from 'v.ogg':\n  Duration: 00:10:00.52, start: 0.0\n")
        with mock.patch.object(limits.subprocess, 'run', return_value=ffmpeg):
            self.assertAlmostEqual(limits.audio_seconds('v.ogg'), 600.52)

    def test_no_duration_is_an_error(self):
        with mock.patch.object(limits.subprocess, 'run', return_value=mock.Mock(stderr=b'Invalid data')), \
                self.assertRaises(ValueError):
            limits.audio_seconds('v.ogg')


class ProcessorLimitsTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()
        self.processor.whatsapp = mock.Mock()

    def message(self, number: int) -> dict:
        return {'id': f'wamid.{number}', 'from': '39123', 'type': 'text', 'text': {'body': 'hi'}}

    def test_a_sender_over_the_limit_is_told_once_then_ignored(self):
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            for number in range(MESSAGES_PER_HOUR + 2):
                self.processor.process_message(self.message(number), '39123')
        self.assertEqual(dispatch.call_count, MESSAGES_PER_HOUR)
        self.processor.whatsapp.send_text.assert_called_once()
        self.assertEqual(self.processor.whatsapp.send_text.call_args.args[2], f'wamid.{MESSAGES_PER_HOUR}')

    def test_the_limit_follows_the_canonical_wa_id(self):
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            for number in range(MESSAGES_PER_HOUR + 1):
                message = self.message(number)
                message['from'] = f'39123{number}'
                self.processor.process_message(message, '39123')
        self.assertEqual(dispatch.call_count, MESSAGES_PER_HOUR)

    def test_a_warning_that_failed_is_sent_on_the_retry(self):
        with mock.patch.object(self.processor, 'dispatch'):
            for number in range(MESSAGES_PER_HOUR):
                self.processor.process_message(self.message(number), '39123')
            over = self.message(MESSAGES_PER_HOUR)
            self.processor.whatsapp.send_text.side_effect = [MetaError('refused'), None]
            with self.assertRaises(MetaError):
                self.processor.process_message(over, '39123')
            self.processor.process_message(over, '39123')
        self.assertEqual(self.processor.whatsapp.send_text.call_count, 2)

    def test_a_button_on_a_voice_note_too_long_says_so(self):
        message = {'id': 'wamid.B', 'from': '39123', 'type': 'interactive', 'context': {'id': 'wamid.T'}}
        with mock.patch.object(self.processor, 'transcribe', side_effect=VoiceNoteTooLong(900.0)):
            self.processor.process_action(message, '39123', 'summarize', 'media1')
        self.assertIn(str(VOICE_NOTE_MAX_MINUTES), self.processor.whatsapp.send_text.call_args.args[1])

    def test_a_voice_note_too_long_is_answered_without_a_transcription(self):
        message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}
        with mock.patch.object(transcription, 'audio_seconds', return_value=VOICE_NOTE_MAX_MINUTES * 60 + 30), \
                mock.patch.object(transcription, 'speech_to_text') as speech_to_text, \
                mock.patch.object(transcription.os, 'remove'):
            self.processor.process_audio(message, '39123')
        speech_to_text.assert_not_called()
        self.assertIn(str(VOICE_NOTE_MAX_MINUTES), self.processor.whatsapp.send_text.call_args.args[1])
        self.processor.whatsapp.send_reaction.assert_called_with('39123', 'wamid.1', mp.FAILED_REACTION)


if __name__ == '__main__':
    unittest.main()
