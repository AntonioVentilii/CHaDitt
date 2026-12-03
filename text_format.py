"""WhatsApp's text markup, written once: a bold line, and a title over a body."""


def bold(text: str) -> str:
    return f'*{text}*'


def titled(title: str, body: str) -> str:
    """A title line, a blank line, then the body: how a transcription and every action's answer start."""
    return f'{title}\n\n{body}'
