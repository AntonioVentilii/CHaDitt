import unittest

from translations import (DEFAULT_LANGUAGE, LANGUAGES, check_supported_language, get_localized_message,
                          language_name, localized_messages)


class LanguagesTest(unittest.TestCase):
    def test_every_language_has_messages_and_every_message_block_a_language(self):
        self.assertEqual(set(LANGUAGES), set(localized_messages))

    def test_every_language_has_every_message(self):
        keys = set(localized_messages[DEFAULT_LANGUAGE])
        for iso, messages in localized_messages.items():
            self.assertEqual(set(messages), keys, iso)

    def test_language_name_falls_back_to_the_default_language(self):
        self.assertEqual(language_name('fr'), 'French')
        self.assertEqual(language_name('xx'), LANGUAGES[DEFAULT_LANGUAGE].name)

    def test_changed_language_names_the_language(self):
        self.assertEqual(check_supported_language('en', 'it'),
                         (True, "Your language has been changed to '🇬🇧 English'."))

    def test_unsupported_language_answers_in_the_current_one(self):
        success, reply = check_supported_language('ja', 'it')
        self.assertFalse(success)
        self.assertEqual(reply, get_localized_message('it', 'language_not_supported', language='ja'))


if __name__ == '__main__':
    unittest.main()
