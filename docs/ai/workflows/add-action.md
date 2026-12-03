# Add a reply button or change what one does

The buttons under a transcription are `ACTIONS` in
[`actions.py`](../../../actions.py), the keys of `ACTION_FUNCTIONS` in display order. WhatsApp allows at
most `REPLY_BUTTONS_MAX` reply buttons (`tests/test_translations.py` checks it), so a fourth action needs a
different design (a list): ask first.

To change what an action does, change its function in
[`openai_wrapper/chat.py`](../../../openai_wrapper/chat.py) and stop there.

To add or replace one (PR #13 added the buttons, PR #10 the translation menu):

1. Write the OpenAI function in `openai_wrapper/chat.py` on top of `simple_query`, with a prompt that
   keeps the text's language and asks for the result only.
2. Add it to `ACTION_FUNCTIONS` ([`actions.py:21`](../../../actions.py)), in the place its button goes:
   `ACTIONS` and `run_action` follow.
3. Add `<action>_button` and `<action>_header` to every language in `translations.py`
   ([add-message-or-language.md](./add-message-or-language.md)).
4. Ids stay `'<action>:<media id>'`, built by `build_reply_id` with a `signed_media_id`; if the action needs a parameter, add it
   the way translate does (`build_reply_id`, `parse_reply_id` and a menu), keeping old ids readable
   since buttons already sent keep working.
5. The typed replies `1`, `2`, `3` follow `ACTIONS` order through `action_from_typed_choice`: a
   reorder changes what they pick.
6. Check by hand on the test route ([`testing.md`](../testing.md)): tap the button on a fresh
   transcription and on one sent before a restart (the retranscribe path).
7. Update [`reusability.md`](../reusability.md) and, if the flow changed, [`patterns.md`](../patterns.md).
