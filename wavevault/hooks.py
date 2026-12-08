class StorageEvents:
    def __init__(self, callback=None):
        if callback is not None and not callable(callback):
            raise TypeError('hook must be callable')
        self.callback = callback

    def emit(self, event, tag=''):
        if self.callback is not None:
            self.callback(event, tag)
