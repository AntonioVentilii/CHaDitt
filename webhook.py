def sender_wa_id(message: dict, contacts: list[dict]) -> str:
    """The WhatsApp id of the contact who sent `message`: Meta's one contact, else the message's `from`."""
    if len(contacts) == 1:
        return contacts[0].get('wa_id', message['from'])
    return message['from']


def message_context_id(message: dict) -> str | None:
    """The id of the message `message` replies to, None when it replies to nothing."""
    return message.get('context', {}).get('id')


def read_webhook(data: dict, mobile_id: str) -> tuple[list[tuple[dict, str]], list[dict], int, int]:
    """The messages (each with its sender's WhatsApp id) and delivery statuses of the changes addressed to
    `mobile_id`, how many changes were for another number, and how many messages came with no `from`. The webhook is
    shared with another app, and Meta can put several entries, changes and messages in one POST. Meta leaves `from`
    out for a sender who uses a WhatsApp username: this bot answers phone numbers only, so those are skipped."""
    messages, statuses, others, no_number = [], [], 0, 0
    for entry in data.get('entry', []):
        for change in entry.get('changes', []):
            value = change.get('value', {})
            if value.get('metadata', {}).get('phone_number_id') != mobile_id:
                others += 1
                continue
            statuses.extend(value.get('statuses', []))
            contacts, received = value.get('contacts', []), value.get('messages', [])
            numbered = [message for message in received if message.get('from')]
            no_number += len(received) - len(numbered)
            messages.extend((message, sender_wa_id(message, contacts)) for message in numbered)
    return messages, statuses, others, no_number
