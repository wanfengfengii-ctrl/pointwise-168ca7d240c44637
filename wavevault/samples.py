import struct


_SAMPLE = struct.Struct('<h')


def encode_samples(values):
    result = bytearray()
    for value in values:
        result.extend(_SAMPLE.pack(value))
    return bytes(result)


def validate_samples(raw):
    if not isinstance(raw, bytes):
        raise ValueError('sample value must be bytes')
    if len(raw) % _SAMPLE.size:
        raise ValueError('incomplete sample')


def summarize_samples(raw):
    validate_samples(raw)
    values = iter(struct.iter_unpack('<h', raw))
    first = next(values, None)
    if first is None:
        return 0, None
    smallest = largest = first[0]
    for (value,) in values:
        if value < smallest:
            smallest = value
        if value > largest:
            largest = value
    return len(raw) // _SAMPLE.size, largest - smallest
