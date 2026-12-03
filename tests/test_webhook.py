import unittest
from unittest import mock

import message_processor as mp
from memory import Recent
from webhook import read_webhook


def change(phone_number_id, messages=(), statuses=(), contacts=None):
    value = {'metadata': {'phone_number_id': phone_number_id}, 'messages': list(messages), 'statuses': list(statuses)}
    if contacts is not None:
        value['contacts'] = contacts
    return {'value': value}


class ReadWebhookTest(unittest.TestCase):
    def test_skips_and_counts_another_numbers_changes(self):
        data = {'entry': [{'changes': [change('other', [{'id': 'm1', 'from': '39123'}])]}]}
        self.assertEqual(read_webhook(data, 'bot'), ([], [], 1))

    def test_reads_every_entry_change_and_message(self):
        one, two, three = ({'id': f'm{i}', 'from': '39123'} for i in range(3))
        data = {'entry': [{'changes': [change('bot', [one, two], contacts=[{'wa_id': '39123'}])]},
                          {'changes': [change('bot', [three], statuses=[{'id': 's1'}])]}]}
        messages, statuses, others = read_webhook(data, 'bot')
        self.assertEqual(messages, [(one, '39123'), (two, '39123'), (three, '39123')])
        self.assertEqual(statuses, [{'id': 's1'}])
        self.assertEqual(others, 0)

    def test_the_contacts_wa_id_wins_over_from(self):
        message = {'id': 'm1', 'from': '5511987654321'}
        data = {'entry': [{'changes': [change('bot', [message], contacts=[{'wa_id': '551187654321'}])]}]}
        self.assertEqual(read_webhook(data, 'bot')[0], [(message, '551187654321')])

    def test_an_empty_post_reads_as_nothing(self):
        self.assertEqual(read_webhook({}, 'bot'), ([], [], 0))


class RecentTest(unittest.TestCase):
    def test_keeps_only_the_most_recent(self):
        recent = Recent(2)
        for key in 'abc':
            recent.set(key, key.upper())
        self.assertIsNone(recent.get('a'))
        self.assertEqual((recent.get('b'), recent.get('c')), ('B', 'C'))

    def test_a_key_is_claimed_once_until_released(self):
        recent = Recent(10)
        self.assertTrue(recent.claim('m1'))
        self.assertFalse(recent.claim('m1'))
        recent.release('m1')
        self.assertTrue(recent.claim('m1'))


class ProcessMessageTest(unittest.TestCase):
    def setUp(self):
        self.processor = mp.MessageProcessor()
        self.processor.whatsapp = mock.Mock()
        self.processor.whatsapp.is_banned.return_value = False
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


if __name__ == '__main__':
    unittest.main()
