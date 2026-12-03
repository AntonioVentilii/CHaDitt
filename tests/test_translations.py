import unittest

from actions import ACTIONS
from translations import (DEFAULT_LANGUAGE, LANGUAGES, check_supported_language, get_localized_message,
                          language_name, localized_messages)
from whatsapp_messages import BUTTON_TITLE_MAX_CHARS, LIST_ROW_TITLE_MAX_CHARS, LIST_ROWS_MAX, REPLY_BUTTONS_MAX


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

    def test_button_and_menu_titles_fit_whatsapp(self):
        # WhatsApp refuses a longer title. The menu titles are also cut at send time; the button titles are not.
        for iso, messages in localized_messages.items():
            for key in [f'{action}_button' for action in ACTIONS] + ['translate_menu_button']:
                self.assertLessEqual(len(messages[key]), BUTTON_TITLE_MAX_CHARS, (iso, key))
            self.assertLessEqual(len(messages['translate_menu_section']), LIST_ROW_TITLE_MAX_CHARS, iso)
        for iso, language in LANGUAGES.items():
            self.assertLessEqual(len(language.label), LIST_ROW_TITLE_MAX_CHARS, iso)

    def test_buttons_and_menu_rows_fit_whatsapp(self):
        # One reply button per action and one menu row per language: WhatsApp refuses more.
        self.assertLessEqual(len(ACTIONS), REPLY_BUTTONS_MAX)
        self.assertLessEqual(len(LANGUAGES), LIST_ROWS_MAX)

    def test_an_unknown_language_gets_the_default_ones_message(self):
        self.assertEqual(get_localized_message('xx', 'header'), get_localized_message(DEFAULT_LANGUAGE, 'header'))

    def test_an_unknown_key_raises(self):
        with self.assertRaises(ValueError):
            get_localized_message('en', 'no_such_key')

    def test_unsupported_language_answers_in_the_current_one(self):
        success, reply = check_supported_language('ja', 'it')
        self.assertFalse(success)
        self.assertEqual(reply, get_localized_message('it', 'language_not_supported', language='ja'))


if __name__ == '__main__':
    unittest.main()
