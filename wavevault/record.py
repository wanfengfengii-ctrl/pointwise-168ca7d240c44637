import struct
from dataclasses import dataclass

from .batch import MAX_BATCH_BODY, decode_rows
from .binary import checksum
from .errors import FormatError

HEADER = struct.Struct('<4sQII')
MAGIC = b'WVL1'


@dataclass(frozen=True)
class Record:
    serial: int
    rows: list


def encode(serial, body):
    if serial <= 0 or len(body) > MAX_BATCH_BODY:
        raise ValueError('invalid journal frame')
    return HEADER.pack(MAGIC, serial, len(body), checksum(body)) + body


def encode_placeholder(body):
    """Frame a segment body with serial 0; the real serial is patched at commit."""
    if len(body) > MAX_BATCH_BODY:
        raise ValueError('invalid journal frame')
    return HEADER.pack(MAGIC, 0, len(body), checksum(body)) + body


def _parse(data):
    if len(data) < HEADER.size:
        raise FormatError('short journal header')
    magic, serial, size, digest = HEADER.unpack_from(data)
    if magic != MAGIC or serial <= 0 or size > MAX_BATCH_BODY or size < 4:
        raise FormatError('invalid journal header')
    if size != len(data) - HEADER.size:
        raise FormatError('journal frame size mismatch')
    body = data[HEADER.size:]
    if checksum(body) != digest:
        raise FormatError('journal body checksum mismatch')
    rows = decode_rows(body)
    if not rows:
        raise FormatError('empty journal batch')
    return Record(serial, rows)


def read_record_bytes(name, data):
    return _parse(data), len(data)


def read_record(disk, fd, offset, file_size):
    header = disk.read(fd, HEADER.size, offset)
    if len(header) != HEADER.size:
        raise FormatError('short journal header')
    magic, serial, size, digest = HEADER.unpack(header)
    if magic != MAGIC or serial <= 0 or size > MAX_BATCH_BODY or size < 4:
        raise FormatError('invalid journal header')
    next_offset = offset + HEADER.size + size
    if next_offset > file_size:
        raise FormatError('short journal body')
    body = disk.read(fd, size, offset + HEADER.size)
    if len(body) != size or checksum(body) != digest:
        raise FormatError('journal body checksum mismatch')
    rows = decode_rows(body)
    if not rows:
        raise FormatError('empty journal batch')
    return Record(serial, rows), next_offset
