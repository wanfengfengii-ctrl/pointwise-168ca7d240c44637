from .keys import KeyRange
from .version import VersionChain


class VersionIndex:
    def __init__(self):
        self.chains = {}

    def apply(self, position, rows):
        for key, raw in rows:
            chain = self.chains.get(key)
            if chain is None:
                chain = VersionChain()
                self.chains[key] = chain
            chain.put(position, raw)

    def get(self, key, position):
        chain = self.chains.get(key)
        return None if chain is None else chain.at(position)

    def rows(self, position, bounds=None):
        if bounds is None:
            bounds = KeyRange()
        result = []
        for key in sorted(self.chains):
            if bounds.contains(key):
                raw = self.chains[key].at(position)
                if raw is not None:
                    result.append((key, raw))
        return result

    def keep_latest(self):
        for chain in self.chains.values():
            chain.keep_latest()
