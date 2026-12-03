"""The keycaps in 3D: a keycap's model on every key switch, its legend the one the keycap sheet prints (cad/keycaps.py).

  make(ctx)                              forge: Models/Keycap *.stpZ, every cap and legend the repository's sheets' boards use
  keycaps3d.py REPO "Board" REV          put a cap and its legend on every key switch of a board's PCB, and report
  keycaps3d.py REPO "Board" REV --dry    report only
  keycaps3d.py REPO "Board" REV --remove take them off again

Two models stand on each switch, as the chips stand in their sockets (cad/chips.py): the cap, one for each width and
colour (Keycap 1u White, Keycap 2.25u Black …), and its legend, one for each printed legend (Keycap Legend 1u A, …), a
thin print on the cap's top. The cap's shape and colours are in keycaps.json's "model"; a character key is white with a
black legend, any other key black with a white one, as the sheet prints them, and the space bar, which has no legend,
white (the made ACE's). The legend is drawn by the sheet's own code, so the two can't disagree. Each model is a
gzipped STEP (.stpZ), which KiCad reads as it reads a STEP: a legend's outline makes a STEP of hundreds of kilobytes,
a tenth of that gzipped, and a keyboard has some seventy of them.

A cap stands centred on its switch, its skirt's foot at the model's seat above the board, the height KiCad's Cherry MX
model needs it at. Only the footprints' model lists change, as text: the production files, the BOM and the drawings
don't, and a made revision may take them too. Then forge make (the models), forge measure the board, forge make and
forge check.
"""
import base64, gzip, hashlib, json, os, re, sys, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
import keycaps  # noqa: E402
from common import repo_dir  # noqa: E402

M = keycaps.STD['model']
MX = re.compile(r'SW_Cherry_MX_([\d.]+)u')
NAMES = {'▲': 'Up Arrow', '▼': 'Down Arrow', '◀': 'Left Arrow', '▶': 'Right Arrow', '←': 'Back Arrow', '↵': 'Enter Arrow'}
PATH = '${KIPRJMOD}/../../../Models/'


def units(u):
    return f'{u:g}u'


def white(k):
    """A white cap: a character key, or the space bar, which has no legend."""
    return not keycaps.dark(k) or not k.legend


def cap_name(k):
    return f'Keycap {units(k.u)} {"White" if white(k) else "Black"}'


def _word(s):
    """A legend's characters as a file name may hold them."""
    if s in NAMES:
        return NAMES[s]
    if re.fullmatch(r'[A-Za-z0-9 ]+', s):
        return s
    return ' '.join(unicodedata.name(c).title() for c in s)


def legend_name(k, shifted):
    """None for a key with no legend."""
    if not k.legend:
        return None
    up = shifted.get(k.legend, k.legend)
    word = _word(k.legend) if up == k.legend or keycaps.dark(k) else f'{_word(up)} Over {_word(k.legend)}'
    return f'Keycap Legend {units(k.u)} {word}'


# ---------------------------------------------------------------------------------------------------------------------
# the shapes

def _size(k):
    """The cap's base and top, (w, d) each."""
    p = keycaps.U
    b = (k.u * p - 2 * M['inset'], p - 2 * M['inset'])
    t = (b[0] - 2 * M['taper'], b[1] - 2 * M['taper'])
    return b, t


def _glyph_polys(s, cap, cx, base, maxw):
    """The text's outline as shapely geometry, in the sheet's frame (y down)."""
    from fontTools.pens.basePen import BasePen
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    class Flat(BasePen):
        def __init__(self, gs):
            super().__init__(gs)
            self.contours, self.cur = [], []

        def _moveTo(self, p):
            self.cur = [p]

        def _lineTo(self, p):
            self.cur.append(p)

        def _curveToOne(self, p1, p2, p3):
            p0 = self.cur[-1]
            for i in range(1, 5):
                t = i / 4
                a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t * t; d = t ** 3
                self.cur.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))

        def _qCurveToOne(self, p1, p2):
            p0 = self.cur[-1]
            for i in range(1, 4):
                t = i / 3
                self.cur.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]))

        def _closePath(self):
            if len(self.cur) > 2:
                self.contours.append(self.cur)
            self.cur = []

        _endPath = _closePath

    gs, _, _ = keycaps._font()
    pen = Flat(gs)
    keycaps._draw(s, cap, cx, base, pen, maxw)
    shape = None
    for c in pen.contours:                  # even-odd: a glyph's counters are its inner contours
        g = Polygon(c).buffer(0)
        shape = g if shape is None else shape.symmetric_difference(g)
    return shape if shape is not None else unary_union([])


def legend_shape(k, shifted):
    """The legend as shapely geometry centred on the key, y up (the model's frame)."""
    from shapely.affinity import scale
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    parts = []
    for m in keycaps.marks(k, 0.0, 0.0, shifted):
        if m[0] == 'text':
            parts.append(_glyph_polys(m[1], m[2], m[3], m[4], m[5]))
        else:
            for a in keycaps.arrow_parts(m[1], m[2], m[3], m[4], m[5]):
                if a[0] == 'fill':
                    parts.append(Polygon(a[1]))
                else:
                    parts.append(LineString(a[1]).buffer(a[2] / 2, cap_style='flat', join_style='mitre'))
    return scale(unary_union(parts), 1, -1, origin=(0, 0)).simplify(M['simplify'])   # no render shows less


def _cap(k):
    from build123d import (Axis, BuildPart, BuildSketch, Plane, RectangleRounded, fillet, loft)
    (bw, bd), (tw, td) = _size(k)
    h = M['height']
    with BuildPart() as part:
        with BuildSketch(Plane.XY):
            RectangleRounded(bw, bd, M['radius']['base'])
        with BuildSketch(Plane.XY.offset(h)):
            RectangleRounded(tw, td, M['radius']['top'])
        loft()
        fillet(part.edges().group_by(Axis.Z)[-1], M['fillet'])
    return part.part


def _legend(k, shifted):
    from build123d import BuildPart, BuildSketch, Mode, Plane, Polygon, Pos, extrude
    g = legend_shape(k, shifted)
    polys = [p for p in (list(g.geoms) if hasattr(g, 'geoms') else [g]) if p.area > 1e-4]
    with BuildPart() as part:
        with BuildSketch(Plane.XY):
            for p in polys:
                Polygon(*[tuple(c) for c in list(p.exterior.coords)[:-1]], align=None)
            for p in polys:
                for hole in p.interiors:
                    Polygon(*[tuple(c) for c in list(hole.coords)[:-1]], align=None, mode=Mode.SUBTRACT)
        extrude(amount=M['print'])
    return Pos(0, 0, M['height']) * part.part


def _export(shape, colour, label):
    import tempfile
    from build123d import Color, Compound, export_step
    shape.color = Color(*M['colours'][colour])
    shape.label = label
    whole = Compound(children=[shape])
    whole.label = label
    with tempfile.TemporaryDirectory() as tmp:
        export_step(whole, f'{tmp}/m.step')
        return gzip.compress(open(f'{tmp}/m.step', 'rb').read(), mtime=0)


def _kept(kind, what, fn):
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import kicad
    data = hashlib.sha1(json.dumps([M, what], sort_keys=True).encode()).hexdigest()
    return base64.b64decode(kicad.kept(kind, [os.path.abspath(__file__), keycaps.__file__, keycaps.FONT], (data, version('build123d')),
                                       lambda: base64.b64encode(fn()).decode()))


def cap_step(k):
    return _kept('keycap-step', ['cap', k.u, white(k)], lambda: _export(_cap(k), 'white' if white(k) else 'black', cap_name(k)))


def legend_step(k, shifted):
    marks = keycaps.marks(k, 0.0, 0.0, shifted)
    return _kept('keycap-legend-step', ['legend', k.u, k.legend, marks, keycaps.dark(k)],
                 lambda: _export(_legend(k, shifted), 'paper' if keycaps.dark(k) else 'ink', legend_name(k, shifted)))


# ---------------------------------------------------------------------------------------------------------------------
# which keys a board has

def sheet_keys(repo, board, rev):
    """[(Key, ref)] for each key switch of one revision, with its legend: by its own value, or, on a revision its sheet
    lists unlabelled, by place from the sheet's first board. And the sheet's shift map."""
    import boards
    for sh in keycaps.sheets(repo):
        for b in sh['boards']:
            if b['board'] == board and rev in b['revs']:
                shifted = keycaps.shift_map(repo, sh['shift']) if sh.get('shift') else {}
                ks = keycaps.keys(repo, board, rev)
                refs = _refs(repo, board, rev, ks)
                if rev in b.get('unlabelled', []):
                    first = sh['boards'][0]
                    named = keycaps.keys(repo, first['board'], first['revs'][0])
                    for k in ks:      # the nearest key within 0.3 mm, as the sheet's check matches them
                        n = min(named, key=lambda n: abs(n.x - k.x) + abs(n.y - k.y))
                        if abs(n.x - k.x) > 0.3 or abs(n.y - k.y) > 0.3 or n.u != k.u:
                            raise SystemExit(f'{board} {rev}: no key of {first["board"]} where {refs[k]} is')
                        k.value, k.legend, k.char = n.value, n.legend, n.char
                return [(k, refs[k]) for k in ks], shifted
    raise SystemExit(f'{board} {rev}: on no keycap sheet (CAD/Parts/Keycaps/Keycaps.json)')


def _refs(repo, board, rev, ks):
    """{Key: its switch's reference}, matched by the courtyard's centre as keycaps.keys reads it."""
    import boards
    d = boards.board(repo, board, rev)
    sw = [p for p in d['parts'] if MX.search(p['fpid'])]
    x0 = min((p['courtyard'][0] + p['courtyard'][2]) / 2 - float(MX.search(p['fpid']).group(1)) * keycaps.U / 2 for p in sw)
    y0 = min((p['courtyard'][1] + p['courtyard'][3]) / 2 - keycaps.U / 2 for p in sw)
    out = {}
    for k in ks:
        p = min(sw, key=lambda p: abs((p['courtyard'][0] + p['courtyard'][2]) / 2 - x0 - k.x) + abs((p['courtyard'][1] + p['courtyard'][3]) / 2 - y0 - k.y))
        out[k] = p
    return out


def needed(repo):
    """{model name: bytes-maker} for every cap and legend the repository's sheets' boards use."""
    out = {}
    for sh in keycaps.sheets(repo):
        for b in sh['boards']:
            for rev in b['revs']:
                ks, shifted = sheet_keys(repo, b['board'], rev)
                for k, _ in ks:
                    out.setdefault(cap_name(k), (lambda k=k: cap_step(k)))
                    n = legend_name(k, shifted)
                    if n:
                        out.setdefault(n, (lambda k=k, s=shifted: legend_step(k, s)))
    return out


def make(ctx):
    """forge: every cap and legend model the sheets' boards use, in Models/; one no board uses any more is removed."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import glob, same
    want = needed(ctx.repo)
    out = {}
    for name, fn in sorted(want.items()):
        rel = f'Models/{name}.stpZ'
        out[rel] = same.keep(ctx, rel, fn(), lambda a, b: same.step_same(gzip.decompress(a), gzip.decompress(b)))
    for f in glob.glob(ctx.path('Models/Keycap *.stpZ')):
        rel = 'Models/' + os.path.basename(f)
        if rel not in out:
            out[rel] = None
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the editor

def block(path, x, y, z):
    return (f'\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz {x:g} {y:g} {z:g})\n\t\t\t)\n\t\t\t(scale\n\t\t\t\t(xyz 1 1 1)\n'
            f'\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t)')


def edit(repo, board, rev, text, remove=False):
    import chips
    ks, shifted = sheet_keys(repo, board, rev)
    by_ref = {p['ref']: (k, p) for k, p in ks}
    out, done, at = [], [], 0
    for fpid, s, e in chips.footprints(text):
        if not MX.search(fpid):
            continue
        b = text[s:e]
        ref = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
        k, p = by_ref[ref]
        ms = chips.models(b)
        mine = [(m, a, z) for m, a, z in ms if m.startswith(PATH + 'Keycap ')]
        nb = b
        if remove:
            for m, a, z in reversed(mine):
                nb = nb[:a - 1] + nb[z:]
        else:
            at_ = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', b)
            fx, fy, rot = float(at_.group(1)), float(at_.group(2)), float(at_.group(3) or 0)
            if rot:
                raise SystemExit(f'{ref}: a key switch turned {rot:g}°, which this doesn\'t place yet')
            c = p['courtyard']
            dx, dy = round((c[0] + c[2]) / 2 - fx, 4), round(-((c[1] + c[3]) / 2 - fy), 4)
            want = [block(PATH + cap_name(k) + '.stpZ', dx, dy, M['seat'])]
            n = legend_name(k, shifted)
            if n:
                want.append(block(PATH + n + '.stpZ', dx, dy, M['seat']))
            for m, a, z in reversed(mine):
                nb = nb[:a - 1] + nb[z:]
            ms2 = chips.models(nb)
            end = ms2[-1][2] if ms2 else nb.rindex('\n\t)')
            nb = nb[:end] + ''.join('\n' + w for w in want) + nb[end:]
        if nb != b:
            done.append((ref, k.value, 'off' if remove else f'{cap_name(k)}' + (f', {legend_name(k, shifted)}' if legend_name(k, shifted) else '')))
        out.append(text[at:s]); out.append(nb); at = e
    out.append(text[at:])
    return ''.join(out), done


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 3:
        raise SystemExit(__doc__)
    repo, board, rev = args
    pcb = f'{repo_dir(repo)}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'
    text = open(pcb).read()
    new, done = edit(repo, board, rev, text, remove='--remove' in sys.argv)
    for ref, value, what in sorted(done, key=lambda d: int(re.sub(r'\D', '', d[0]) or 0)):
        print(f'  {ref:5} {value:12} {what}')
    if new == text:
        print(f'{repo} {board} {rev}: nothing to change'); return
    if '--dry' in sys.argv:
        print(f'{repo} {board} {rev}: {len(done)} to change (--dry: nothing written)'); return
    open(pcb, 'w').write(new)
    print(f'{repo} {board} {rev}: {len(done)} changed. Then forge make keycap-models, forge measure "{board}/{rev}", forge make and forge check')


if __name__ == '__main__':
    main()
