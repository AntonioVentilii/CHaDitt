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
FILE_ERRORS = {MEASURE: (ValueError, subprocess.CalledProcessError), CONVERT: subprocess.CalledProcessError,
               TRANSCRIBE: BadRequestError}
# ffmpeg's exit when a signal stops it, as Heroku's SIGTERM does on every restart: the dyno's doing, not the file's.
FFMPEG_STOPPED_EXIT = 255


def retry_cannot_help(e: StageError) -> bool:
    """Whether a voice note failed on its own file (FILE_ERRORS), which fails the same way every time: Meta's retry
    cannot help. Any other failure, an ffmpeg stopped by a signal included, may pass on a retry."""
    cause = e.__cause__
    if isinstance(cause, subprocess.CalledProcessError) and (cause.returncode < 0
                                                             or cause.returncode == FFMPEG_STOPPED_EXIT):
        return False
    return isinstance(cause, FILE_ERRORS.get(e.stage, ()))
