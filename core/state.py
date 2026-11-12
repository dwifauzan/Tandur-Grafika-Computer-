class GameState:
    """Story flags and counters shared by gameplay and the VN system.

    Plain data only, so save/load (M8) is just to_dict()/from_dict().
    """

    def __init__(self, initial=None):
        self.vars = {"player_name": "Nak"}
        if initial:
            self.vars.update(initial)

    def get(self, name, default=False):
        return self.vars.get(name, default)

    def set(self, name, value):
        self.vars[name] = value

    def add(self, name, amount):
        self.vars[name] = self.vars.get(name, 0) + amount
        return self.vars[name]

    def to_dict(self):
        return dict(self.vars)

    @classmethod
    def from_dict(cls, data):
        state = cls()
        state.vars.update(data)
        return state
