from contextlib import contextmanager

# The stages of handling a voice note, in order.
DOWNLOAD, MEASURE, CONVERT, TRANSCRIBE, REPLY = 'download', 'measure', 'convert', 'transcribe', 'reply'


class StageError(Exception):
    """Handling a voice note failed at `stage` (download, measure, convert, transcribe, reply); the cause is chained."""

    def __init__(self, stage: str):
        super().__init__(f'failed at {stage}')
        self.stage = stage


@contextmanager
def stage(name: str):
    """Turns any failure inside into a StageError naming the stage, for the outcome log line."""
    try:
        yield
    except Exception as e:
        raise StageError(name) from e
