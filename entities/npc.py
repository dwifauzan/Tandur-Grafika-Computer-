from dataclasses import dataclass

from entities.character import Character


class NPC(Character):
    def __init__(self, entry: dict):
        super().__init__(entry["sprite"], entry["x"], entry["y"], entry.get("facing", "down"))
        self.id = entry["id"]
        self.name = entry.get("name", entry["id"])
        self.script = entry["script"]
        self.prompt = entry.get("prompt", "Bicara")
        self.anim_t = (hash(self.id) % 100) / 50.0   # desynchronize idle animations

    def update(self, dt):
        self.tick_animation(dt)


@dataclass
class Interactable:
    """Anything the player can press E on: an NPC or a map object (sign, well...)."""
    id: str
    gx: float
    gy: float
    script: str
    prompt: str
    npc: "NPC | None" = None
    lift: float = 40.0       # how high above the feet the prompt bubble floats (art px)
