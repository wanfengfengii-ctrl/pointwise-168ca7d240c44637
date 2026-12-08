from dataclasses import dataclass
from typing import Optional

MAX_KEY_BYTES = 1024


def key_bytes(key):
    if not isinstance(key, str) or not key:
        raise ValueError('a key must be a nonempty string')
    result = key.encode('utf-8')
    if len(result) > MAX_KEY_BYTES:
        raise ValueError('key is too long')
    return result


@dataclass(frozen=True)
class KeyRange:
    start: Optional[str] = None
    stop: Optional[str] = None

    def __post_init__(self):
        if self.start is not None:
            key_bytes(self.start)
        if self.stop is not None:
            key_bytes(self.stop)
        if self.start is not None and self.stop is not None:
            if self.start > self.stop:
                raise ValueError('reversed key range')

    def contains(self, key):
        return ((self.start is None or self.start <= key)
                and (self.stop is None or key < self.stop))
