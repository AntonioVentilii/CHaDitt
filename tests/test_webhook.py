import unittest
from unittest import mock

import message_processor as mp
from memory import Once, Recent, RunningLimit
from webhook import read_webhook


def change(phone_number_id, messages=(), statuses=(), contacts=None):
    value = {'metadata': {'phone_number_id': phone_number_id}, 'messages': list(messages), 'statuses': list(statuses)}
    if contacts is not None:
        value['contacts'] = contacts
    return {'value': value}


class ReadWebhookTest(unittest.TestCase):
    def test_skips_and_counts_another_numbers_changes(self):
        data = {'entry': [{'changes': [change('other', [{'id': 'm1', 'from': '39123'}])]}]}
        self.assertEqual(read_webhook(data, 'bot'), ([], [], 1, 0))

    def test_reads_every_entry_change_and_message(self):
        one, two, three = ({'id': f'm{i}', 'from': '39123'} for i in range(3))
        data = {'entry': [{'changes': [change('bot', [one, two], contacts=[{'wa_id': '39123'}])]},
                          {'changes': [change('bot', [three], statuses=[{'id': 's1'}])]}]}
        messages, statuses, others, no_number = read_webhook(data, 'bot')
        self.assertEqual(messages, [(one, '39123'), (two, '39123'), (three, '39123')])
        self.assertEqual(statuses, [{'id': 's1'}])
        self.assertEqual((others, no_number), (0, 0))

    def test_the_contacts_wa_id_wins_over_from(self):
        message = {'id': 'm1', 'from': '5511987654321'}
        data = {'entry': [{'changes': [change('bot', [message], contacts=[{'wa_id': '551187654321'}])]}]}
        self.assertEqual(read_webhook(data, 'bot')[0], [(message, '551187654321')])

    def test_an_empty_post_reads_as_nothing(self):
        self.assertEqual(read_webhook({}, 'bot'), ([], [], 0, 0))

    def test_skips_and_counts_a_message_with_no_phone_number(self):
        username = {'id': 'm1', 'from_user_id': 'IT.123', 'type': 'text', 'text': {'body': 'ciao'}}
        data = {'entry': [{'changes': [change('bot', [username], contacts=[{'user_id': 'IT.123'}])]}]}
        self.assertEqual(read_webhook(data, 'bot'), ([], [], 0, 1))


class RecentTest(unittest.TestCase):
    def test_keeps_only_the_most_recent(self):
        recent = Recent(2)
        for key in 'abc':
            recent.set(key, key.upper())
        self.assertIsNone(recent.get('a'))
        self.assertEqual((recent.get('b'), recent.get('c')), ('B', 'C'))


class OnceTest(unittest.TestCase):
    def test_a_key_is_claimed_once_until_released(self):
        once = Once(10)
        self.assertEqual(once.claim('m1'), 'claimed')
        self.assertEqual(once.claim('m1'), 'running')
        once.release('m1')
        self.assertEqual(once.claim('m1'), 'claimed')
        once.finish('m1')
        self.assertEqual(once.claim('m1'), 'finished')

    def test_a_running_key_is_never_forgotten(self):
        once = Once(2)
        once.claim('m1')
        for key in 'abcde':
            once.claim(key)
            once.finish(key)
        self.assertEqual(once.claim('m1'), 'running')
        self.assertEqual(once.claim('a'), 'claimed')


class RunningLimitTest(unittest.TestCase):
    def test_takes_at_most_limit_places_per_key(self):
        running = RunningLimit(2)
        self.assertEqual([running.enter('a'), running.enter('a'), running.enter('a'), running.enter('b')],
                         [True, True, False, True])
        running.leave('a')
        self.assertTrue(running.enter('a'))


class ProcessMessageTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()
        self.processor.whatsapp = mock.Mock()
        self.message = {'id': 'wamid.1', 'from': '39123', 'type': 'audio', 'audio': {'id': 'media1'}}

    def test_a_message_sent_again_is_handled_once(self):
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            self.processor.process_message(self.message, '39123')
            self.processor.process_message(self.message, '39123')
        dispatch.assert_called_once()

    def test_a_failed_message_is_handled_again_on_retry(self):
        with mock.patch.object(self.processor, 'dispatch', side_effect=[RuntimeError('down'), None]) as dispatch:
            with self.assertRaises(RuntimeError):
                self.processor.process_message(self.message, '39123')
            self.processor.process_message(self.message, '39123')
        self.assertEqual(dispatch.call_count, 2)

    def test_a_retry_while_the_first_runs_is_answered_503_until_it_ends(self):
        self.processor.handled_messages.claim(self.message['id'])
        data = {'entry': [{'changes': [{'value': {'metadata': {'phone_number_id': mp.MOBILE_ID},
                                                  'messages': [self.message]}}]}]}
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            with self.assertRaises(mp.StillHandling):
                self.processor.process_webhook_post_request(data)
            self.processor.handled_messages.release(self.message['id'])
            self.assertEqual(self.processor.process_webhook_post_request(data), {'success': True})
        dispatch.assert_called_once()

    def test_a_sender_with_too_many_messages_running_is_asked_to_come_back(self):
        for _ in range(mp.RUNNING_PER_SENDER_MAX):
            self.processor.running_per_sender.enter('39123')
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            self.assertFalse(self.processor.process_message(self.message, '39123'))
        dispatch.assert_not_called()
        self.processor.running_per_sender.leave('39123')
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            self.assertTrue(self.processor.process_message(self.message, '39123'))
        dispatch.assert_called_once()

    def test_a_reaction_gets_no_answer(self):
        reaction = {'id': 'wamid.2', 'from': '39123', 'type': 'reaction', 'reaction': {'emoji': '👍'}}
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            self.processor.process_message(reaction, '39123')
        dispatch.assert_not_called()
        self.processor.whatsapp.send_text.assert_not_called()

    def test_a_sender_outside_only_senders_is_ignored(self):
        self.processor.only_senders = ['39999']
        with mock.patch.object(self.processor, 'dispatch') as dispatch:
            self.processor.process_message(self.message, '39123')
        dispatch.assert_not_called()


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


if __name__ == '__main__':
    unittest.main()
