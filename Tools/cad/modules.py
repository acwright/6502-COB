"""A module's 3D model, from its data file: a part that plugs into a DIP socket in place of a chip (the pico9918, the
ARMSID, the DS1511Y), which KiCad's library has no model for. Needs build123d: Tools/work/venv; forge runs it there.

  make(ctx)                  forge: Models/<name>.step, from Models/<name>.json
  modules.py DATA.json OUT   the same, by hand

The data file is the module as it is built, in KiCad's DIP model's frame, so it goes into a socket exactly as KiCad's own
chip does (cad/chips.py puts it there): pin 1 at the origin, pins 1 to N/2 down −y at 2.54, the rest back up the row
at x = row; z 0 the seating plane, which sits on the socket's top. A module is one of two kinds:

  - a board on pin headers: each run of fitted pins has a strip of header plastic under the board, the board is its
    outline extruded, and its parts and its name sit on its top face;
  - a body on leads: one block, its leads under it, as KiCad draws a chip's.

Every solid has a colour from the data's palette, so KiCad's renders and the board's STEP show it. A name is written in
Bebas Neue, the project's own font, never copied from another project's artwork: the numbers in a data file are
measurements, from the maker's published files where there are some, from the owner's module where there aren't.

The model's bytes are kept by what they're made from (Tools/forge/kicad.py), and a model made again that is the same
STEP in all but OpenCASCADE's order is kept as it was (Tools/forge/same.py), so its bytes stay the same in every
repository that carries it.
"""
import base64, hashlib, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
FONT = os.path.join(TOOLS, 'logos', 'BebasNeue-Regular.woff2')
CAP = 0.7          # Bebas Neue's capitals stand 0.7 of its em
SILK = 0.03        # a silkscreen's thickness on the board, enough to render


def _ttf():
    """Bebas Neue as a TrueType file, which build123d's text needs (the repository keeps the woff2)."""
    path = os.path.join(tempfile.gettempdir(), 'forge-BebasNeue-' + hashlib.sha1(open(FONT, 'rb').read()).hexdigest()[:12] + '.ttf')
    if not os.path.exists(path):
        from fontTools.ttLib import TTFont
        f = TTFont(FONT)
        f.flavor = None
        tmp = f'{path}.{os.getpid()}'
        f.save(tmp)
        os.replace(tmp, path)
    return path


def pin_xy(n, count, row, pitch=2.54):
    """Where pin n is, in KiCad's DIP frame."""
    half = count // 2
    return (0.0, -(n - 1) * pitch) if n <= half else (row, -(count - n) * pitch)


def runs(pins, count):
    """The fitted pins in runs that are next to each other in a row: [(first, last)]."""
    out = []
    for n in sorted(pins):
        if out and n == out[-1][1] + 1 and n != count // 2 + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def _solids(d):
    """[(colour name, label, solid)] of the whole module."""
    from build123d import (Align, Box, BuildPart, BuildSketch, Cylinder, Location, Locations, Polygon, Pos,
                           RectangleRounded, Text, extrude)
    out = []
    P = d['pins']
    count, row = P['count'], P['row']
    fitted = P.get('fitted') or list(range(1, count + 1))

    def box(x0, y0, z0, x1, y1, z1):
        return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))

    # the pins
    w, t = P['size']
    pins = None
    for n in fitted:
        x, y = pin_xy(n, count, row)
        p = box(x - w / 2, y - t / 2, -P['below'], x + w / 2, y + t / 2, P['above'])
        pins = p if pins is None else pins + p
    out.append((P['colour'], 'pins', pins))

    if 'body' in d:                                        # a body on leads
        B = d['body']
        x0, y0, x1, y1 = B['box']
        with BuildPart() as body:
            with BuildSketch():
                with Locations(((x0 + x1) / 2, (y0 + y1) / 2)):
                    RectangleRounded(x1 - x0, y1 - y0, B.get('radius', 0.01))
            extrude(amount=B['z'][1] - B['z'][0])
        out.append((B['colour'], 'body', Pos(0, 0, B['z'][0]) * body.part))
    else:                                                  # a board on pin headers
        H, BD = d['headers'], d['board']
        plastic = None
        for a, b in runs(fitted, count):
            (xa, ya), (xb, yb) = pin_xy(a, count, row), pin_xy(b, count, row)
            s = box(xa - 1.27, max(ya, yb) + 1.27, 0, xa + 1.27, min(ya, yb) - 1.27, H['height'])
            plastic = s if plastic is None else plastic + s
        out.append((H['colour'], 'header plastic', plastic))
        z0, z1 = BD['z'], BD['z'] + BD['thickness']
        with BuildPart() as board:
            with BuildSketch():
                Polygon(*[tuple(p) for p in BD['outline']], align=None)
            extrude(amount=BD['thickness'])
        out.append((BD['colour'], 'board', Pos(0, 0, z0) * board.part - pins))
        for part in d.get('parts', []):
            x0, y0, x1, y1 = part['box']
            h = part['z']
            s = box(x0, y0, z1 + h[0], x1, y1, z1 + h[1])
            for c in part.get('cuts', []):
                cx0, cy0, cx1, cy1 = c['box']
                s = s - box(cx0, cy0, z1 + c['z'][0], cx1, cy1, z1 + c['z'][1])
            if part.get('round'):
                s = Pos((x0 + x1) / 2, (y0 + y1) / 2, z1 + (h[0] + h[1]) / 2) * Cylinder(abs(x1 - x0) / 2, h[1] - h[0])
            out.append((part['colour'], part['what'], s))
        for tx in d.get('text', []):
            with BuildPart() as words:
                with BuildSketch():
                    with Locations(Location(tuple(tx['at']), tx.get('angle', 0))):
                        Text(tx['text'], tx['height'] / CAP, font_path=_ttf(), align=(Align.CENTER, Align.CENTER))
                extrude(amount=SILK)
            out.append((tx['colour'], tx['text'], Pos(0, 0, z1) * words.part))
    return out


def _step(d):
    from build123d import Color, Compound, export_step
    pal = d['colours']
    kids = []
    for colour, label, s in _solids(d):
        s.color = Color(*pal[colour])
        s.label = label
        kids.append(s)
    whole = Compound(children=kids)
    whole.label = d['name']
    with tempfile.TemporaryDirectory() as tmp:
        export_step(whole, f'{tmp}/m.step')
        return open(f'{tmp}/m.step', 'rb').read()


def step(d):
    """The STEP's bytes, kept by what it's made from: the data, this script, the font and build123d's version."""
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import kicad
    data = hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()
    return base64.b64decode(kicad.kept('module-step', [os.path.abspath(__file__), FONT], (data, version('build123d')),
                                       lambda: base64.b64encode(_step(d)).decode()))


def make(ctx):
    """forge: the module's STEP beside its data, the one there kept if it's the same model."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    rel = ctx.spec['outputs'][0].format(**ctx.values)
    return {rel: same.keep(ctx, rel, step(ctx.data), same.step_same)}


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    b = step(json.load(open(sys.argv[1])))
    open(sys.argv[2], 'wb').write(b)
