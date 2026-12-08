from collections.abc import Mapping

from .binary import Cursor, ENTRY, U32
from .errors import FormatError
from .keys import key_bytes
from .samples import validate_samples

MAX_BATCH_BODY = 128 * 1024 * 1024


def normalize(mapping):
    if not isinstance(mapping, Mapping) or not mapping:
        raise ValueError('a write requires a nonempty mapping')
    rows = []
    for key, raw in mapping.items():
        key_bytes(key)
        validate_samples(raw)
        rows.append((key, raw))
    rows.sort(key=lambda row: row[0])
    return rows


def encode_rows(rows):
    parts = [U32.pack(len(rows))]
    for key, raw in rows:
        encoded = key_bytes(key)
        validate_samples(raw)
        parts.extend((ENTRY.pack(len(encoded), len(raw)), encoded, raw))
    return b''.join(parts)


def encode_batch(rows):
    body = encode_rows(rows)
    if len(body) > MAX_BATCH_BODY:
        raise ValueError('batch body exceeds format limit')
    return body


def decode_rows(body):
    cursor = Cursor(body)
    (count,) = cursor.unpack(U32)
    if count > cursor.remaining // 7:
        raise FormatError('impossible row count')
    rows = []
    seen = set()
    for _ in range(count):
        key_size, value_size = cursor.unpack(ENTRY)
        try:
            key = cursor.take(key_size).decode('utf-8')
            raw = cursor.take(value_size)
            key_bytes(key)
            validate_samples(raw)
        except ValueError as exc:
            raise FormatError('invalid row') from exc
        if key in seen:
            raise FormatError('duplicate key')
        seen.add(key)
        rows.append((key, raw))
    cursor.finish()
    return rows
