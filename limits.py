"""What one sender may cost: how many messages an hour, and how long a voice note may be."""
import re
import subprocess
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable

from whatsapp_wrapper.audio_utilities import get_ffmpeg_path

MESSAGES_PER_HOUR = 30
# How many of one sender's messages are handled at once: more would let one sender hold all of gunicorn's threads.
RUNNING_PER_SENDER_MAX = 2
VOICE_NOTE_MAX_MINUTES = 10
# How many senders the rate limit remembers; the one seen least recently is forgotten first.
SENDERS_KEPT = 5000
HOUR_SECONDS = 3600
MINUTE_SECONDS = 60
VOICE_NOTE_MAX_SECONDS = VOICE_NOTE_MAX_MINUTES * MINUTE_SECONDS
# What RateLimit.check answers: let through and counted, over the limit and to be told so, or already told.
ALLOWED, LIMITED, STILL_LIMITED = 'allowed', 'limited', 'still limited'
FFMPEG_TIMEOUT_SECONDS = 30
# While it decodes, ffmpeg prints how much audio it has decoded so far ('time=00:01:02.34'); the last one is the total.
FFMPEG_DECODED_TIME = re.compile(rb'time=(\d+):(\d{2}):(\d{2}(?:\.\d+)?)')
# Decoding stops this far past the limit: enough to know a voice note is over it, without decoding all of it.
DECODE_MARGIN_SECONDS = 1


class VoiceNoteTooLong(Exception):
    def __init__(self, seconds: float):
        super().__init__(f'{seconds:.0f} s, over {VOICE_NOTE_MAX_MINUTES} min')
        self.seconds = seconds


def audio_seconds(path: str) -> float:
    """How much audio a file holds, measured by decoding it, not by what its header or tags declare, and only up to
    just past VOICE_NOTE_MAX_MINUTES. The same ffmpeg the conversion uses (on PATH, or ffmpeg-downloader's)."""
    decode_at_most = VOICE_NOTE_MAX_SECONDS + DECODE_MARGIN_SECONDS
    result = subprocess.run([get_ffmpeg_path(), '-hide_banner', '-i', path, '-t', str(decode_at_most), '-f', 'null',
                             '-'], capture_output=True, check=False, timeout=FFMPEG_TIMEOUT_SECONDS)
    times = FFMPEG_DECODED_TIME.findall(result.stderr)
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, 'ffmpeg')
    if not times:
        raise ValueError('ffmpeg could not decode the audio')
    hours, minutes, seconds = times[-1]
    return int(hours) * HOUR_SECONDS + int(minutes) * MINUTE_SECONDS + float(seconds)


def check_voice_note_length(seconds: float):
    if seconds > VOICE_NOTE_MAX_SECONDS:
        raise VoiceNoteTooLong(seconds)


class RateLimit:
    """At most `limit` messages per sender in any `window` seconds, safe across gunicorn's threads. A message is
    counted once, however often Meta sends it again; a sender over the limit is told once."""

    def __init__(self, limit: int = MESSAGES_PER_HOUR, window: float = HOUR_SECONDS, senders_kept: int = SENDERS_KEPT,
                 clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window
        self.senders_kept = senders_kept
        self.clock = clock
        # sender -> [(time, message id) of the messages let through within the window, whether they were told]
        self.senders = OrderedDict()
        self.lock = threading.Lock()

    def check(self, sender: str, message_id: str) -> str:
        """ALLOWED (and counted, once per message id); else LIMITED for the one message that tells the sender, then
        STILL_LIMITED. Marked as told here, under the lock, so two messages at once cannot both tell them."""
        now = self.clock()
        with self.lock:
            counted, told = self.senders.pop(sender, None) or [deque(), False]
            while counted and counted[0][0] <= now - self.window:
                counted.popleft()
            if any(counted_id == message_id for _, counted_id in counted):
                state = ALLOWED
            elif len(counted) < self.limit:
                counted.append((now, message_id))
                state, told = ALLOWED, False
            else:
                state, told = (STILL_LIMITED if told else LIMITED), True
            self.senders[sender] = [counted, told]
            while len(self.senders) > self.senders_kept:
                self.senders.popitem(last=False)
            return state

    def untell(self, sender: str):
        """The 'too many messages' answer failed to go out: the next message over the limit tells the sender."""
        with self.lock:
            if sender in self.senders:
                self.senders[sender][1] = False
