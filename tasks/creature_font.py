"""Build the pixel font Herdr draws agent states with, from `config/herdr-app/creatures.txt`.

A font because it is the one thing a Herdr mod can animate frame by frame: `.frames` cycles an
element's text natively. A **colour** font (COLR), because Herdr draws those in greyscale with their
own colours, where Windows puts ClearType's red and blue fringes on an ordinary glyph. So the colours
are baked in, one set for dark themes and one for light: one letter per appearance, creature, state
and frame. `config/herdr-app/shared/creature.js` computes the same code points.

`fontTools` is imported inside `build`, so importing `tasks` needs no dev dependency.
"""

from io import BytesIO

FAMILY = "Mononoke Spirits"
STATES = ("working", "blocked", "done", "idle")
APPEARANCES = ("dark", "light")
# The map characters each colour layer draws. A layer is stacked on the one before it.
LAYERS = ("B", "S", "H", "WC", "L")
FIRST_CODE_POINT = 0xE000
APPEARANCE_STEP = 0x100

# The state colours of Herdr's own themes: graphite, ink and moss share theirs, paper has others.
# Idle is greyer than the theme's, which all but hides a small sleeping shape.
_STATE_COLOURS = {
    "dark": ("#e5c07b", "#f0705f", "#76a8ff", "#80848c"),
    "light": ("#9a6700", "#c93c2c", "#2f6fe4", "#8a8d93"),
}
# On a pale sidebar the cream and a strong highlight vanish into the background, so both are
# held back there.
_CREAM = {"dark": "#f1ede0", "light": "#b5a47a"}
_LIT = {"dark": 0.5, "light": 0.22}  # how far the lit side goes toward the light
_LEAF = {"dark": "#7fae5e", "light": "#5f8f45"}

_SIZE = 11
_UNIT = 100  # font units per pixel
_BLEED = 3  # overlap, so neighbouring pixels leave no seam
_ASCENT = 900
_Z_LOW = ((1, 7, "BBB"), (2, 8, "B"), (3, 7, "BBB"))
_Z_HIGH = ((0, 8, "BBB"), (1, 9, "B"), (2, 8, "BBB"))
_Z_ROWS, _Z_LEFT = 4, 7  # the corner both take, which an idle pose leaves empty

type Pose = list[str]


def parse(text: str) -> dict[str, Pose]:
    """The maps by title, such as `owl done` or `owl working 2`."""
    poses: dict[str, Pose] = {}
    title = ""
    for line in text.splitlines():
        if line.startswith("== "):
            title = line[3:].strip()
            poses[title] = []
        elif title and line.strip():
            poses[title].append(line.strip())
    for name, rows in poses.items():
        if len(rows) != _SIZE or any(len(row) != _SIZE for row in rows):
            raise ValueError(f"{name}: a map is {_SIZE} rows of {_SIZE} characters")
    return poses


def creatures(poses: dict[str, Pose]) -> list[str]:
    """Creature names in file order, which is their order in the font."""
    return list(dict.fromkeys(title.split()[0] for title in poses))


def _with(rows: Pose, marks: tuple[tuple[int, int, str], ...]) -> Pose:
    out = list(rows)
    for y, x, run in marks:
        out[y] = out[y][:x] + run + out[y][x + len(run) :]
    return out


def frames(poses: dict[str, Pose], creature: str, state: str) -> tuple[Pose, Pose]:
    """The two animation frames of one state."""
    base = poses[f"{creature} {state}"]
    drawn = poses.get(f"{creature} {state} 2")
    if state == "idle":
        if any(row[_Z_LEFT:].strip(".") for row in base[:_Z_ROWS]):
            raise ValueError(f"{creature} idle: the top right is the z's, so leave it empty")
        return _with(base, _Z_LOW), drawn or _with(base, _Z_HIGH)
    if drawn:
        return base, drawn
    if base[0].strip("."):
        raise ValueError(f"{creature} {state}: the top row must be empty, or draw its second frame")
    return base, [*base[1:], "." * _SIZE]


def code_point(appearance: int, creature: int, state: int, frame: int) -> int:
    return FIRST_CODE_POINT + appearance * APPEARANCE_STEP + creature * len(STATES) * 2 + state * 2 + frame


def _mix(colour: str, toward: str, amount: float) -> str:
    pairs = [(int(colour[i : i + 2], 16), int(toward[i : i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in pairs)


def colours(appearance: str, state: int) -> tuple[str, ...]:
    """One colour per layer: body, shade, lit side, cream, leaf. Shade leans cool, light warm."""
    body = _STATE_COLOURS[appearance][state]
    shade, lit = _mix(body, "#151a38", 0.38), _mix(body, "#fff6d6", _LIT[appearance])
    return body, shade, lit, _CREAM[appearance], _LEAF[appearance]


def _glyph(rows: Pose, keys: str):
    """The pixels of `rows` drawn with any of `keys`, as one outline."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen  # noqa: PLC0415 - a dev dependency, see the docstring

    pen = TTGlyphPen(None)
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char not in keys:
                continue
            left, top = x * _UNIT, _ASCENT - y * _UNIT
            right, bottom = left + _UNIT + _BLEED, top - _UNIT - _BLEED
            pen.moveTo((left, bottom))
            pen.lineTo((left, top))
            pen.lineTo((right, top))
            pen.lineTo((right, bottom))
            pen.closePath()
    return pen.glyph()


def _letters(poses: dict[str, Pose]):
    """Every outline, the letter at each code point, each letter's coloured layers and the palette."""
    glyphs = {".notdef": _glyph([], "")}
    cmap: dict[int, str] = {}
    palette: list[str] = []
    stacks: dict[str, list[tuple[str, int]]] = {}
    for c, creature in enumerate(creatures(poses)):
        for s, state in enumerate(STATES):
            for f, rows in enumerate(frames(poses, creature, state)):
                # The layers' outlines are shared by both appearances; only their colours differ.
                used = set("".join(rows))
                drawn = [(i, f"{creature}.{state}.{f}.{i}", keys) for i, keys in enumerate(LAYERS) if used & set(keys)]
                glyphs.update({name: _glyph(rows, keys) for _i, name, keys in drawn})
                for a, appearance in enumerate(APPEARANCES):
                    point = code_point(a, c, s, f)
                    cmap[point] = base = f"uni{point:04X}"
                    # What a renderer without colour support would draw: the whole silhouette.
                    glyphs[base] = _glyph(rows, "".join(LAYERS))
                    stack: list[tuple[str, int]] = []
                    for i, name, _keys in drawn:
                        colour = colours(appearance, s)[i]
                        if colour not in palette:
                            palette.append(colour)
                        stack.append((name, palette.index(colour)))
                    stacks[base] = stack
    return glyphs, cmap, stacks, palette


def build(text: str) -> bytes:
    """The TrueType font, byte for byte the same for the same maps."""
    from fontTools.fontBuilder import FontBuilder  # noqa: PLC0415 - a dev dependency, see the docstring

    glyphs, cmap, stacks, palette = _letters(parse(text))
    width = _SIZE * _UNIT
    descent = _ASCENT - width
    builder = FontBuilder(width, isTTF=True)
    builder.setupGlyphOrder(list(glyphs))
    builder.setupCharacterMap(cmap)
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(dict.fromkeys(glyphs, (width, 0)))
    builder.setupHorizontalHeader(ascent=_ASCENT, descent=descent)
    builder.setupNameTable({"familyName": FAMILY, "styleName": "Regular"})
    builder.setupOS2(sTypoAscender=_ASCENT, sTypoDescender=descent, usWinAscent=_ASCENT, usWinDescent=-descent)
    builder.setupPost()
    builder.setupCOLR(stacks, version=0)
    builder.setupCPAL([[(*(int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)), 1.0) for c in palette]])
    # Fixed times, so an unchanged map gives an unchanged file.
    builder.updateHead(created=0, modified=0)
    builder.font.recalcTimestamp = False
    out = BytesIO()
    builder.save(out)
    return out.getvalue()
