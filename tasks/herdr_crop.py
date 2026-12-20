"""Cut a part out of a window screenshot and scale it down. Run by `inv herdr.shot` through
`uv run --with pillow`, so the repo needs no imaging dependency."""

# Pillow exists only in that run, so the checkers can't see it.
# pyright: reportMissingImports=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# pyrefly: ignore-errors[missing-import]

import sys

from PIL import Image

# left, top, right and bottom of each region, as fractions of the window in the Estro layout.
REGIONS = {
    "window": (0.0, 0.0, 1.0, 1.0),
    "panel": (0.652, 0.04, 1.0, 0.968),
    "sidebar": (0.0, 0.0, 0.142, 1.0),
    "forest": (0.0, 0.88, 0.142, 0.975),
}


def main(source: str, target: str, region: str, width: int) -> None:
    image = Image.open(source)
    left, top, right, bottom = [float(n) for n in region.split(",")] if "," in region else REGIONS[region]
    box = (left * image.width, top * image.height, right * image.width, bottom * image.height)
    cut = image.crop(tuple(int(edge) for edge in box))
    if cut.width > width:
        cut = cut.resize((width, round(cut.height * width / cut.width)), Image.Resampling.LANCZOS)
    cut.save(target)
    print(f"{target}  {cut.width}x{cut.height}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]))
