import unittest
from unittest import mock

from openai_wrapper import chat
from openai_wrapper.client import OPENAI_MAX_RETRIES, OPENAI_TIMEOUT_SECONDS, client
from openai_wrapper.models import ACTION_ANSWER_MAX_TOKENS


class ClientTest(unittest.TestCase):
    def test_calls_time_out_and_retry_once(self):
        self.assertEqual(client.timeout, OPENAI_TIMEOUT_SECONDS)
        self.assertEqual(client.max_retries, OPENAI_MAX_RETRIES)


class SimpleQueryTest(unittest.TestCase):
    def answer(self, content):
        response = mock.Mock()
        response.choices = [mock.Mock(message=mock.Mock(content=content))]
        return mock.patch.object(chat.client.chat.completions, 'create', return_value=response)

    def test_strips_the_answer(self):
        with self.answer('  ciao \n'):
            self.assertEqual(chat.simple_query('prompt', 'text'), 'ciao')

    def test_no_content_is_an_empty_answer(self):
        with self.answer(None):
            self.assertEqual(chat.simple_query('prompt', 'text'), '')


class ActionAnswerCapTest(unittest.TestCase):
    def test_every_action_caps_its_answer(self):
        calls = ((chat.correct_text, ('testo',)), (chat.summarize_text, ('testo',)),
                 (chat.translate_text, ('testo', 'French', 'English')))
        for function, args in calls:
            with mock.patch.object(chat, 'simple_query', return_value='ok') as query:
                function(*args)
            self.assertEqual(query.call_args.args[2], ACTION_ANSWER_MAX_TOKENS, function.__name__)


if __name__ == '__main__':
    unittest.main()
