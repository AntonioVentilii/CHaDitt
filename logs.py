import time


def masked(sender: str) -> str:
    """Last digits of a WhatsApp id, enough to tell senders apart in the logs."""
    return f'…{sender[-4:]}' if sender else '?'


def short_id(message_id: str) -> str:
    return f'…{message_id[-8:]}' if message_id else '?'


def log_outcome(kind: str, sender: str, message_id: str, outcome: str, started: float, detail: str = ''):  # noqa: PLR0913
    elapsed = time.monotonic() - started
    print(f"[{kind}] {masked(sender)} {short_id(message_id)} {outcome} {elapsed:.1f}s {detail}".rstrip())


def log_statuses(statuses: list):
    for status in statuses:
        errors = '; '.join(f"{e.get('code')} {e.get('title')}" for e in status.get('errors', []))
        print(f"[status] {status.get('status')} {short_id(status.get('id'))} {errors}".rstrip())


def describe(e: Exception) -> str:
    return f'{type(e).__name__}: {e}'
