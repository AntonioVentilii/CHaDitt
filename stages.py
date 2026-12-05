import subprocess
from contextlib import contextmanager

from openai import BadRequestError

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


# The errors a voice note's own file causes, by stage: ffmpeg cannot decode it, ffmpeg refuses to convert it, OpenAI
# refuses it (a 400, as for audio under 0.1 s). A missing ffmpeg or a timeout is the dyno's, not the file's.
FILE_ERRORS = {MEASURE: ValueError, CONVERT: subprocess.CalledProcessError, TRANSCRIBE: BadRequestError}


def retry_cannot_help(e: StageError) -> bool:
    """Whether a voice note failed on its own file (FILE_ERRORS), which fails the same way every time: Meta's retry
    cannot help. Any other failure may pass on a retry."""
    return isinstance(e.__cause__, FILE_ERRORS.get(e.stage, ()))
