import struct
import zlib

from .errors import FormatError

U32 = struct.Struct('<I')
ENTRY = struct.Struct('<HI')


def checksum(body):
    return zlib.crc32(body) & 0xffffffff


class Cursor:
    def __init__(self, data):
        self.data = memoryview(data)
        self.offset = 0

    @property
    def remaining(self):
        return len(self.data) - self.offset

    def take(self, size):
        if size < 0 or size > self.remaining:
            raise FormatError('truncated binary field')
        start = self.offset
        self.offset += size
        return bytes(self.data[start:self.offset])

    def unpack(self, codec):
        if codec.size > self.remaining:
            raise FormatError('truncated binary integer')
        values = codec.unpack_from(self.data, self.offset)
        self.offset += codec.size
        return values

    def finish(self):
        if self.remaining:
            raise FormatError('trailing binary content')
