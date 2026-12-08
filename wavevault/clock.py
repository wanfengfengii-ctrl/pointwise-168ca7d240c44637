class TicketClock:
    def __init__(self, current=0):
        if current < 0:
            raise ValueError('negative record position')
        self.current = current

    def reserve(self):
        if self.current >= (1 << 64) - 1:
            raise OverflowError('record position exhausted')
        self.current += 1
        return self.current

    def observe(self, serial):
        self.current = max(self.current, serial)
