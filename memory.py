import threading
from collections import OrderedDict


class Recent:
    """A map that keeps only the `size` keys set most recently, safe across gunicorn's threads: the process's memory
    of transcriptions and of handled messages, which would otherwise grow until the next restart."""

    def __init__(self, size: int):
        self.size = size
        self.items = OrderedDict()
        self.lock = threading.Lock()

    def _put(self, key, value):
        self.items[key] = value
        self.items.move_to_end(key)
        while len(self.items) > self.size:
            self.items.popitem(last=False)

    def set(self, key, value):
        with self.lock:
            self._put(key, value)

    def get(self, key, default=None):
        with self.lock:
            return self.items.get(key, default)

    def claim(self, key) -> bool:
        """Takes `key` if no thread holds it yet: True for the one caller that got it."""
        with self.lock:
            if key in self.items:
                return False
            self._put(key, True)
            return True

    def release(self, key):
        with self.lock:
            self.items.pop(key, None)
