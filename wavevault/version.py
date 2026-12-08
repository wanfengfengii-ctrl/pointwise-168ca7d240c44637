from bisect import bisect_left, bisect_right


class VersionChain:
    def __init__(self):
        self.positions = []
        self.values = []

    def put(self, position, raw):
        index = bisect_left(self.positions, position)
        if index < len(self.positions) and self.positions[index] == position:
            self.values[index] = raw
        else:
            self.positions.insert(index, position)
            self.values.insert(index, raw)

    def at(self, position):
        index = bisect_right(self.positions, position) - 1
        if index < 0:
            return None
        return self.values[index]

    def keep_latest(self):
        if self.positions:
            self.positions[:] = self.positions[-1:]
            self.values[:] = self.values[-1:]
