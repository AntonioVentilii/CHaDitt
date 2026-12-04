import threading
from collections import OrderedDict
from collections.abc import Hashable
from typing import Any


class Recent:
    """A map that keeps only the `size` keys set most recently, safe across gunicorn's threads: the process's memory
    of transcriptions, of the senders' languages and (through Once) of handled message ids, which would otherwise
    grow until the next restart."""

    def __init__(self, size: int):
        self.size = size
        self.items = OrderedDict()
        self.lock = threading.Lock()

    def set(self, key: Hashable, value: Any):
        with self.lock:
            self.items[key] = value
            self.items.move_to_end(key)
            while len(self.items) > self.size:
                self.items.popitem(last=False)

    def get(self, key: Hashable, default: Any = None) -> Any:
        with self.lock:
            return self.items.get(key, default)


# What Once.claim answers: the caller may handle the key now, another thread is handling it, or it was handled.
CLAIMED, RUNNING, FINISHED = 'claimed', 'running', 'finished'


class Once:
    """The keys being handled and the `size` handled most recently, so each is handled by one thread, once. A key
    being handled is never forgotten, however many others come after it; only finished ones are capped."""

    def __init__(self, size: int):
        self.running = set()
        self.finished = Recent(size)
        self.lock = threading.Lock()

    def claim(self, key: Hashable) -> str:
        """CLAIMED for the one caller that may handle `key` now; else RUNNING or FINISHED."""
        with self.lock:
            if key in self.running:
                return RUNNING
            if self.finished.get(key):
                return FINISHED
            self.running.add(key)
            return CLAIMED

    def finish(self, key: Hashable):
        with self.lock:
            self.running.discard(key)
            self.finished.set(key, True)

    def release(self, key: Hashable):
        """Lets `key` go unhandled, so the next claim takes it again."""
        with self.lock:
            self.running.discard(key)


class RunningLimit:
    """At most `limit` keys of each kind being handled at once, safe across gunicorn's threads."""

    def __init__(self, limit: int):
        self.limit = limit
        self.running = {}
        self.lock = threading.Lock()

    def enter(self, key: Hashable) -> bool:
        """Takes one of `key`'s places: False when all `limit` are taken."""
        with self.lock:
            count = self.running.get(key, 0)
            if count >= self.limit:
                return False
            self.running[key] = count + 1
            return True

    def leave(self, key: Hashable):
        with self.lock:
            count = self.running.get(key, 0) - 1
            if count > 0:
                self.running[key] = count
            else:
                self.running.pop(key, None)
