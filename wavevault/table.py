import struct

from .batch import encode_rows, decode_rows
from .binary import checksum
from .errors import FormatError

HEADER = struct.Struct('<4sII')
MAGIC = b'WVT1'


def encode(rows):
    ordered = sorted(rows, key=lambda row: row[0])
    body = encode_rows(ordered)
    return HEADER.pack(MAGIC, len(body), checksum(body)) + body


def decode(data):
    if len(data) < HEADER.size:
        raise FormatError('short table header')
    magic, size, digest = HEADER.unpack_from(data)
    body = data[HEADER.size:]
    if magic != MAGIC or size != len(body) or checksum(body) != digest:
        raise FormatError('invalid table')
    result = decode_rows(body)
    keys = [key for key, _ in result]
    if keys != sorted(keys):
        raise FormatError('unordered table')
    return result
