"""Regenerate every sprite in assets/sprites from code, painted with PyCairo.

    python tools/gen_assets.py                 # write PNGs + meta.json
    python tools/gen_assets.py --preview X.png # also write a contact sheet to inspect the art

The output is deterministic, so regenerating never produces noisy diffs. Replace any
PNG by hand-drawn art later: the game only cares about file names and meta.json anchors.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from art import backgrounds, characters, crops, fishing, gifts, objects, terrain, tiles, ui, village  # noqa: E402
from art.common import SpriteSink  # noqa: E402


def contact_sheet(sprite_dir: Path, out: Path, scale: int = 3) -> None:
    from PIL import Image  # preview only; the sprites themselves are drawn by Cairo

    names = sorted(p for p in sprite_dir.glob("*.png") if not p.stem.startswith("bg_"))
    imgs = [Image.open(p).convert("RGBA") for p in names]
    cell_w = max(i.width for i in imgs) * scale + 8
    cell_h = max(i.height for i in imgs) * scale + 8
    cols = max(1, 1600 // cell_w)
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (88, 150, 72, 255))
    for n, img in enumerate(imgs):
        big = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
        sheet.alpha_composite(big, ((n % cols) * cell_w + 4, (n // cols) * cell_h + 4))
    sheet.save(out)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", type=Path, default=None)
    args = parser.parse_args()

    out_dir = ROOT / "assets" / "sprites"
    sink = SpriteSink(out_dir)  # overwrites same-named files; never deletes anything
    for module in (tiles, objects, crops, fishing, gifts, characters, backgrounds, ui, terrain, village):
        module.generate(sink)
    sink.write_meta()
    print(f"PyCairo: wrote {len(sink.meta)} sprites to {out_dir}")
    if args.preview:
        contact_sheet(out_dir, args.preview)
        print("preview:", args.preview)


if __name__ == "__main__":
    main()
