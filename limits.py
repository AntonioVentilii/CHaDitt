"""What one sender may cost: how many messages an hour, and how long a voice note may be."""
import re
import subprocess
import threading
import time
from collections import OrderedDict, deque

from whatsapp_wrapper.audio_utilities import get_ffmpeg_path

MESSAGES_PER_HOUR = 30
VOICE_NOTE_MAX_MINUTES = 10
# How many senders the rate limit remembers; the one seen least recently is forgotten first.
SENDERS_KEPT = 5000
HOUR_SECONDS = 3600
FFMPEG_TIMEOUT_SECONDS = 30
# ffmpeg prints 'Duration: 00:01:02.34' for any audio it can read.
FFMPEG_DURATION = re.compile(rb'Duration: (\d+):(\d{2}):(\d{2}(?:\.\d+)?)')


class VoiceNoteTooLong(Exception):
    def __init__(self, seconds: float):
        super().__init__(f'{seconds:.0f} s, over {VOICE_NOTE_MAX_MINUTES} min')
        self.seconds = seconds


def audio_seconds(path: str) -> float:
    """How long an audio file plays, as ffmpeg reads it: the same ffmpeg the conversion uses (on PATH, or the one
    ffmpeg-downloader installed)."""
    result = subprocess.run([get_ffmpeg_path(), '-hide_banner', '-i', path], capture_output=True, check=False,
                            timeout=FFMPEG_TIMEOUT_SECONDS)
    match = FFMPEG_DURATION.search(result.stderr)
    if not match:
        raise ValueError('ffmpeg reports no duration')
    hours, minutes, seconds = match.groups()
    return int(hours) * HOUR_SECONDS + int(minutes) * 60 + float(seconds)


def check_voice_note_length(seconds: float):
    if seconds > VOICE_NOTE_MAX_MINUTES * 60:
        raise VoiceNoteTooLong(seconds)


class RateLimit:
    """At most `limit` messages per sender in any `window` seconds, safe across gunicorn's threads. A message is
    counted once, however often Meta sends it again; a sender over the limit is told once."""

    def __init__(self, limit: int = MESSAGES_PER_HOUR, window: float = HOUR_SECONDS, senders_kept: int = SENDERS_KEPT,
                 clock=time.monotonic):
        self.limit = limit
        self.window = window
        self.senders_kept = senders_kept
        self.clock = clock
        # sender -> [(time, message id) of the messages let through within the window, whether they were told]
        self.senders = OrderedDict()
        self.lock = threading.Lock()

    def check(self, sender: str, message_id: str) -> str:
        """'allowed' (and counted, once per message id); else 'limited' until the sender is told, then
        'still limited'."""
        now = self.clock()
        with self.lock:
            counted, told = self.senders.pop(sender, None) or [deque(), False]
            while counted and counted[0][0] <= now - self.window:
                counted.popleft()
            if any(counted_id == message_id for _, counted_id in counted):
                state = 'allowed'
            elif len(counted) < self.limit:
                counted.append((now, message_id))
                state, told = 'allowed', False
            else:
                state = 'still limited' if told else 'limited'
            self.senders[sender] = [counted, told]
            while len(self.senders) > self.senders_kept:
                self.senders.popitem(last=False)
            return state

    def told(self, sender: str):
        """The sender got the 'too many messages' answer: the next messages over the limit get nothing."""
        with self.lock:
            if sender in self.senders:
                self.senders[sender][1] = True
