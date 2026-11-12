from collections import defaultdict


class EventBus:
    """Tiny pub/sub. VN scripts `emit` events; gameplay systems subscribe."""

    def __init__(self):
        self._handlers = defaultdict(list)

    def on(self, name, handler):
        self._handlers[name].append(handler)
        return handler

    def off(self, name, handler):
        if handler in self._handlers[name]:
            self._handlers[name].remove(handler)

    def emit(self, name, *args):
        for handler in list(self._handlers[name]):
            handler(*args)
