import os
import stat


def logical_bytes(root, descriptors=()):
    sizes = {}
    for path in root.rglob('*'):
        try:
            info = path.stat()
        except FileNotFoundError:
            continue
        if stat.S_ISREG(info.st_mode):
            sizes[(info.st_dev, info.st_ino)] = info.st_size
    for descriptor in descriptors:
        info = os.fstat(descriptor)
        if stat.S_ISREG(info.st_mode):
            sizes[(info.st_dev, info.st_ino)] = info.st_size
    return sum(sizes.values())


class SpaceGauge:
    def __init__(self, root):
        self.root = root
        self.descriptors = set()
        self.peak = 0
        self.current = 0

    def observe(self):
        self.current = logical_bytes(self.root, self.descriptors)
        self.peak = max(self.peak, self.current)
        return self.current

    def opened(self, descriptor):
        self.descriptors.add(descriptor)
        self.observe()

    def closed(self, descriptor):
        self.descriptors.remove(descriptor)
        self.observe()
