import contextlib
import io
import subprocess
import unittest
from unittest import mock

from openai import BadRequestError, OpenAIError

import actions
from actions import (ACTIONS, FALLBACK_TRANSLATION_LANGUAGE, TRANSLATE, action_from_typed_choice, action_title,
                     build_reply_id, needs_target, parse_reply_id, run_action, translation_languages)
from configs import env_flag, required
from logs import log_outcome, log_statuses, masked, short_id
from stages import (CONVERT, DOWNLOAD, FFMPEG_STOPPED_EXIT, MEASURE, REPLY, TRANSCRIBE, StageError,
                    retry_cannot_help)
from translations import DEFAULT_LANGUAGE, LANGUAGES, get_localized_message, language_for_wa_id
from text_format import bold, titled
from webhook import message_context_id
from whatsapp_messages import sent_message_id, split_text


def openai_refusal() -> BadRequestError:
    """OpenAI's 400 for a file it will never take, as for audio under 0.1 s."""
    return BadRequestError('Audio file is too short', response=mock.Mock(status_code=400), body=None)


def failed_at(name: str, cause: Exception) -> StageError:
    """The StageError that `with stage(name):` raises from `cause`."""
    error = StageError(name)
    error.__cause__ = cause
    return error


class SplitTextTest(unittest.TestCase):
    def test_short_text_is_one_piece(self):
        self.assertEqual(split_text('hello', limit=10), ['hello'])

    def test_cuts_at_a_line_break_in_the_second_half(self):
        self.assertEqual(split_text('aaaaaa\nbbbb', limit=8), ['aaaaaa', 'bbbb'])

    def test_cuts_at_a_space_when_there_is_no_line_break(self):
        self.assertEqual(split_text('aaaaaa bbbb', limit=8), ['aaaaaa', 'bbbb'])

    def test_ignores_a_break_in_the_first_half(self):
        self.assertEqual(split_text('a bbbbbbbbbb', limit=8), ['a bbbbbb', 'bbbb'])

    def test_cuts_hard_without_any_break(self):
        self.assertEqual(split_text('a' * 20, limit=8), ['a' * 8, 'a' * 8, 'a' * 4])

    def test_every_piece_fits_and_nothing_is_lost(self):
        text = ' '.join(f'word{i}' for i in range(2000))
        pieces = split_text(text)
        self.assertTrue(all(len(piece) <= 4096 for piece in pieces))
        self.assertEqual(' '.join(pieces).split(), text.split())


class ActionTitleTest(unittest.TestCase):
    def test_bold_header(self):
        self.assertEqual(action_title('summarize', None, 'it'), f"*{get_localized_message('it', 'summarize_header')}*")

    def test_translation_names_the_language(self):
        self.assertTrue(action_title('translate', 'fr', 'it').endswith(f" ({LANGUAGES['fr'].label})"))


class ParseReplyIdTest(unittest.TestCase):
    def test_button(self):
        self.assertEqual(parse_reply_id('summarize:media1'), ('summarize', None, 'media1'))

    def test_menu_row(self):
        self.assertEqual(parse_reply_id('translate:fr:media1'), ('translate', 'fr', 'media1'))

    def test_button_sent_before_media_ids(self):
        self.assertEqual(parse_reply_id('correct'), ('correct', None, ''))

    def test_unknown_language_is_not_a_target(self):
        self.assertEqual(parse_reply_id('translate:xx:media1'), ('translate', None, 'media1'))

    def test_reads_back_what_build_reply_id_wrote(self):
        self.assertEqual(parse_reply_id(build_reply_id('correct', 'media1')), ('correct', None, 'media1'))
        self.assertEqual(parse_reply_id(build_reply_id('translate', 'media1', 'fr')), ('translate', 'fr', 'media1'))


class SignedMediaIdTest(unittest.TestCase):
    def test_a_media_id_is_used_only_by_the_sender_it_was_sent_to(self):
        signed = actions.signed_media_id('39123', 'media1')
        self.assertEqual(actions.owned_media_id('39123', signed), 'media1')
        self.assertEqual(actions.owned_media_id('39999', signed), '')

    def test_an_unsigned_or_forged_media_id_is_not_used(self):
        self.assertEqual(actions.owned_media_id('39123', 'media1'), '')
        self.assertEqual(actions.owned_media_id('39123', 'media1.0000000000000000'), '')
        self.assertEqual(actions.owned_media_id('39123', 'media1.é'), '')

    def test_a_signed_id_still_parses(self):
        signed = actions.signed_media_id('39123', 'media1')
        self.assertEqual(parse_reply_id(build_reply_id('translate', signed, 'fr')), ('translate', 'fr', signed))


class ActionsTest(unittest.TestCase):
    def test_only_translate_without_a_target_needs_the_menu(self):
        self.assertTrue(needs_target(TRANSLATE, None))
        self.assertFalse(needs_target(TRANSLATE, 'fr'))
        self.assertFalse(needs_target('summarize', None))

    def test_each_action_runs_its_openai_call_on_the_text(self):
        for action, function in (('correct', 'correct_text'), ('summarize', 'summarize_text')):
            with mock.patch.object(actions, function, return_value='done') as call:
                self.assertEqual(run_action(action, 'testo', 'fr'), 'done')
            call.assert_called_once_with('testo')

    def test_translate_passes_the_target_and_the_fallback(self):
        with mock.patch.object(actions, 'translate_text', return_value='done') as call:
            self.assertEqual(run_action(TRANSLATE, 'testo', 'fr'), 'done')
        call.assert_called_once_with('testo', *translation_languages('fr'))

    def test_an_unknown_action_raises(self):
        with self.assertRaises(ValueError):
            run_action('dance', 'testo')

    def test_translates_into_the_language_asked_for_or_away_from_it(self):
        self.assertEqual(translation_languages('fr'), ('French', LANGUAGES[DEFAULT_LANGUAGE].name))
        self.assertEqual(translation_languages(DEFAULT_LANGUAGE),
                         (LANGUAGES[DEFAULT_LANGUAGE].name, LANGUAGES[FALLBACK_TRANSLATION_LANGUAGE].name))


class TextFormatTest(unittest.TestCase):
    def test_a_bold_title_over_a_body(self):
        self.assertEqual(titled(bold('TITLE'), 'body'), '*TITLE*\n\nbody')


class EnvFlagTest(unittest.TestCase):
    def test_reads_true_and_false(self):
        for value, expected in (('true', True), ('YES', True), ('1', True), ('false', False), ('no', False)):
            with mock.patch.dict('os.environ', {'SOME_FLAG': value}):
                self.assertIs(env_flag('SOME_FLAG'), expected, value)

    def test_an_unset_flag_is_false(self):
        with mock.patch.dict('os.environ', {}, clear=True):
            self.assertFalse(env_flag('SOME_FLAG'))


class ActionFromTypedChoiceTest(unittest.TestCase):
    def test_numbers_pick_actions_in_button_order(self):
        for number, action in enumerate(ACTIONS, start=1):
            self.assertEqual(action_from_typed_choice(f' {number} '), action)

    def test_anything_else_picks_nothing(self):
        for text in ('0', str(len(ACTIONS) + 1), 'one', '', '1.5', '¹', '①'):
            self.assertIsNone(action_from_typed_choice(text), text)


class LanguageForWaIdTest(unittest.TestCase):
    def test_longest_calling_code_wins(self):
        self.assertEqual(language_for_wa_id('17875551234'), 'es')
        self.assertEqual(language_for_wa_id('12125551234'), 'en')

    def test_countries(self):
        self.assertEqual(language_for_wa_id('393331234567'), 'it')
        self.assertEqual(language_for_wa_id('5511912345678'), 'pt')
        self.assertEqual(language_for_wa_id('4915112345678'), 'de')

    def test_shared_or_unknown_code_gets_the_default(self):
        self.assertEqual(language_for_wa_id('41791234567'), DEFAULT_LANGUAGE)
        self.assertEqual(language_for_wa_id('81312345678'), DEFAULT_LANGUAGE)


class RequiredTest(unittest.TestCase):
    def test_a_missing_variable_stops_the_app(self):
        with mock.patch.dict('os.environ', {}, clear=True), self.assertRaises(RuntimeError):
            required('GRAPH_API_TOKEN')

    def test_a_set_variable_is_read(self):
        with mock.patch.dict('os.environ', {'GRAPH_API_TOKEN': 'token'}):
            self.assertEqual(required('GRAPH_API_TOKEN'), 'token')


class LogMaskingTest(unittest.TestCase):
    def test_masks_senders_and_ids(self):
        self.assertEqual(masked('393331234567'), '…4567')
        self.assertEqual(short_id('wamid.ABCDEFGHIJKL'), '…EFGHIJKL')
        self.assertEqual(masked(''), '?')
        self.assertEqual(short_id(None), '?')

    def test_a_status_line_lists_meta_s_errors(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            errors = [{'code': 131047, 'title': 'Re-engagement'}, {'code': 131026, 'title': 'Undeliverable'}]
            log_statuses([{'status': 'failed', 'id': 'wamid.ABCDEFGHIJKL', 'errors': errors},
                          {'status': 'read', 'id': 'wamid.ABCDEFGHIJKL'}])
        self.assertEqual(out.getvalue().splitlines(),
                         ['[status] failed …EFGHIJKL 131047 Re-engagement; 131026 Undeliverable',
                          '[status] read …EFGHIJKL'])

    def test_an_outcome_line_keeps_the_text_out(self):
        message = {'from': '393331234567', 'id': 'wamid.ABCDEFGHIJKL', 'text': {'body': 'segreto'}}
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch('time.monotonic', return_value=11.5):
            log_outcome('text', message, 'ok', 10.0, '3 chars')
        self.assertEqual(out.getvalue(), '[text] …4567 …EFGHIJKL ok 1.5s 3 chars\n')


class MetaPayloadTest(unittest.TestCase):
    def test_the_id_of_the_message_a_reply_points_to(self):
        self.assertEqual(message_context_id({'context': {'id': 'wamid.T'}}), 'wamid.T')
        self.assertIsNone(message_context_id({}))

    def test_the_id_of_a_sent_message(self):
        self.assertEqual(sent_message_id({'messages': [{'id': 'wamid.S'}]}), 'wamid.S')


class RetryCannotHelpTest(unittest.TestCase):
    def test_a_file_that_fails_the_same_way_every_time(self):
        for error in (failed_at(MEASURE, ValueError('ffmpeg could not decode the audio')),
                      failed_at(MEASURE, subprocess.CalledProcessError(1, 'ffmpeg')),
                      failed_at(CONVERT, subprocess.CalledProcessError(1, 'ffmpeg')),
                      failed_at(TRANSCRIBE, openai_refusal())):
            self.assertTrue(retry_cannot_help(error), error)

    def test_a_failure_a_retry_may_fix(self):
        no_ffmpeg = RuntimeError('ffmpeg not found')
        for error in (failed_at(DOWNLOAD, openai_refusal()), failed_at(TRANSCRIBE, OpenAIError('down')),
                      failed_at(REPLY, ValueError()), failed_at(MEASURE, no_ffmpeg), failed_at(CONVERT, no_ffmpeg),
                      failed_at(MEASURE, subprocess.TimeoutExpired('ffmpeg', 30))):
            self.assertFalse(retry_cannot_help(error), error)

    def test_an_ffmpeg_a_dyno_restart_stopped_may_pass_next_time(self):
        for name in (MEASURE, CONVERT):
            for code in (FFMPEG_STOPPED_EXIT, -15):
                self.assertFalse(retry_cannot_help(failed_at(name, subprocess.CalledProcessError(code, 'ffmpeg'))))


if __name__ == '__main__':
    unittest.main()
