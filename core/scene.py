class Scene:
    """A screen or mode (title, gameplay, dialogue...). Only the top scene updates.

    transparent=True means the scene below is still drawn underneath (overlays).
    """

    transparent = False

    def __init__(self):
        self.game = None

    def on_enter(self):
        pass

    def on_exit(self):
        pass

    def update(self, dt: float):
        pass

    def draw(self, gfx):
        pass


class SceneStack:
    def __init__(self, game):
        self.game = game
        self._stack: list[Scene] = []

    @property
    def top(self):
        return self._stack[-1] if self._stack else None

    def push(self, scene: Scene):
        scene.game = self.game
        self._stack.append(scene)
        scene.on_enter()

    def pop(self):
        scene = self._stack.pop()
        scene.on_exit()
        return scene

    def replace(self, scene: Scene):
        while self._stack:
            self.pop()
        self.push(scene)

    def update(self, dt):
        if self.top:
            self.top.update(dt)

    def draw(self, gfx):
        first = len(self._stack) - 1
        while first > 0 and self._stack[first].transparent:
            first -= 1
        for scene in self._stack[max(first, 0):]:
            scene.draw(gfx)

    def __len__(self):
        return len(self._stack)
