#!/usr/bin/env python3
"""Solderless breadboards where they're stuck on a board, in the board's 3D models; and the breadboards' own models.

  make(ctx)                                 forge: Models/<name>.stpZ, from Models/<name>.json (kind "breadboard model")
  breadboards.py REPO "Board" REV           stand the breadboards breadboards.json gives that board, and report
  breadboards.py REPO "Board" REV --dry     report only
  breadboards.py REPO "Board" REV --remove  take every breadboard this added back off
  breadboards.py --check                    every breadboard footprint and every board breadboards.json names: where
                                            each breadboard is, and whether it's drawn; exit 1 on a fault
  breadboards.py DATA.json OUT              a breadboard's model, by hand (gzipped STEP)

KiCad has no breadboard. This adds one as a 3D model to a footprint already on the board, so every render, the STEP
and the measured data's STEP get it. Two ways, both in breadboards.json:
  - a footprint drawn for a breadboard (the Prototype Card's Breadboard Mini): every footprint of that name gets the
    breadboard on its origin;
  - breadboards with no footprint of their own (the KIM Board's two, stuck in the area its silkscreen draws): they hang
    on a footprint that never moves on the board (a mounting hole), offset to where they are. Where they are isn't typed
    here: it is the area a plate's data gives the board (its feature box, in mm from the board's back-left corner),
    split into equal rows, one breadboard a row, each row the breadboard's own size; and the board's named rule area
    for them, from its measured outline, must hold every one.
A mounting hole is measured as a hole, never as a part, so the breadboards don't enter the board's Parts.json, and no
top is cut round them: a top's window for the breadboards is its spec's, as approved.

Only the footprints' model lists change, as text, so the production files, the BOM and the drawings don't; this may be
run on a made revision too. Running it twice changes nothing, and --remove gives the file back byte for byte. Then
forge make and forge check for that board (and forge measure, where the board is measured: its data stays the same).

The model is made by build123d (Tools/work/venv; forge runs it there), from its data file in Models/: the body a rounded
block on its tape; a hole through its top skin for every tie point, over a dark block that stands for the contacts, so
the holes read dark; the centre channel and the seams cut in; the rails' lines and the print a thin layer on top, in
Bebas Neue. Many small holes make a large STEP, so it is gzipped (.stpZ, which KiCad reads as it reads a STEP). Its
bytes are kept by what they're made from (Tools/forge/kicad.py), and a model made again that is the same STEP in all but
OpenCASCADE's order is kept as it was (Tools/forge/same.py), so its bytes stay the same in every repository that has it.
"""
import base64, glob, gzip, hashlib, json, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'breadboards.json')
FONT = os.path.join(TOOLS, 'logos', 'BebasNeue-Regular.woff2')
PRINT = 0.03        # mm: the lines' and the print's thickness on top, enough to render
FIT = 0.01          # mm: how far an area may differ from the breadboards' size, or stand outside the rule area


# ---------------------------------------------------------------------------------------------------------------------
# the layout, in the model's frame

def column_x(d, c):
    """Column c's x: column 1 at +x."""
    n = d['terminals']['columns']
    return ((n + 1) / 2 - c) * d['pitch']


def row_y(d, i):
    """Terminal row i's y (0 is row A, at +y): five rows, the channel, five rows."""
    T, p = d['terminals'], d['pitch']
    half = len(T['rows']) // 2
    inner = T['channel'] / 2
    return inner + (half - 1 - i) * p if i < half else -(inner + (i - half) * p)


def rail_rows(d):
    """[(y, sign)] of the rails' rows: each pair, from the back, a + row then a - row."""
    R = d.get('rails')
    if not R:
        return []
    a = row_y(d, 0)
    inner, outer = a + R['gap'], a + R['gap'] + d['pitch']
    return [(outer, '+'), (inner, '-'), (-inner, '+'), (-outer, '-')]


def rail_columns(d):
    """The columns the rails' holes are in: groups of per_group with one column left out between them."""
    R = d['rails']
    out, c = [], R['first_column']
    for _ in range(R['groups']):
        out += list(range(c, c + R['per_group']))
        c += R['per_group'] + 1
    if out[-1] > d['terminals']['columns']:
        raise SystemExit(f"{d['name']}: the rails run past column {d['terminals']['columns']}")
    return out


def lines(d):
    """[(y, colour, sign)]: a red line on the back side of each + row, a blue one on the front side of each - row."""
    R = d.get('rails')
    if not R:
        return []
    out = []
    for y, s in rail_rows(d):
        out.append((y + R['line_from_row'], 'red', '+') if s == '+' else (y - R['line_from_row'], 'blue', '-'))
    return out


def holes(d):
    """[(x, y)] of every tie point."""
    T = d['terminals']
    out = [(column_x(d, c), row_y(d, i)) for c in range(1, T['columns'] + 1) for i in range(len(T['rows']))]
    if d.get('rails'):
        out += [(column_x(d, c), y) for y, _ in rail_rows(d) for c in rail_columns(d)]
    return out


def ties(d):
    return len(holes(d))


# ---------------------------------------------------------------------------------------------------------------------
# the model

def _box(x0, y0, z0, x1, y1, z1):
    from build123d import Box, Pos
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def _solids(d):
    """[(colour name, label, solid)] of the breadboard."""
    from build123d import (Align, BuildPart, BuildSketch, Location, Locations, Pos, RectangleRounded, Text, extrude,
                           Box, Mode, Compound)
    sys.path.insert(0, HERE)
    from modules import CAP, _ttf
    B, H, p = d['body'], d['hole'], d['pitch']
    L, W, top = B['size']
    tape = B.get('tape', 0)
    s = H['size'] / 2
    out = []
    if tape:
        i = B.get('tape_inset', 0)
        out.append((B['tape_colour'], 'tape', _box(-L / 2 + i, -W / 2 + i, 0, L / 2 - i, W / 2 - i, tape)))

    # the contacts: a dark block under each run of holes, inside the body, so a hole shows dark at its foot
    T = d['terminals']
    half = len(T['rows']) // 2
    xs = [column_x(d, 1), column_x(d, T['columns'])]
    runs = [(row_y(d, half - 1), row_y(d, 0)), (row_y(d, len(T['rows']) - 1), row_y(d, half))]
    if d.get('rails'):
        rc = rail_columns(d)
        rx = [column_x(d, rc[0]), column_x(d, rc[-1])]
        r = rail_rows(d)
        runs_r = [(r[1][0], r[0][0]), (r[3][0], r[2][0])]
    floor, roof = tape + 1.0, top - H['skin']
    wall = s + 0.25
    blocks = [_box(min(xs) - wall, y0 - wall, floor, max(xs) + wall, y1 + wall, roof) for y0, y1 in runs]
    if d.get('rails'):
        blocks += [_box(min(rx) - wall, y0 - wall, floor, max(rx) + wall, y1 + wall, roof) for y0, y1 in runs_r]
    contacts = blocks[0]
    for b in blocks[1:]:
        contacts = contacts + b

    with BuildPart() as bp:
        with BuildSketch():
            RectangleRounded(L, W, B['radius'])
        extrude(amount=top - tape)
    body = Pos(0, 0, tape) * bp.part
    body = body - contacts
    with BuildPart() as hp:
        with Locations(*[(x, y, (roof + top) / 2 + 0.25) for x, y in holes(d)]):
            Box(H['size'], H['size'], top - roof + 0.5)
    body = body - hp.part
    C = d.get('channel')
    if C:
        body = body - _box(-L / 2 - 1, -C['width'] / 2, top - C['depth'], L / 2 + 1, C['width'] / 2, top + 1)
    S = d.get('seams')
    if S:
        for y in seams(d):
            body = body - _box(-L / 2 - 1, y - S['width'] / 2, top - S['depth'], L / 2 + 1, y + S['width'] / 2, top + 1)
    out.insert(0, (B['colour'], 'body', body))
    out.append((H['colour'], 'contacts', contacts))

    # the rails' lines, and the print
    R = d.get('rails')
    if R:
        rc = rail_columns(d)
        x0, x1 = column_x(d, rc[-1]) - p / 2, column_x(d, rc[0]) + p / 2
        for y, colour, sign in lines(d):
            out.append((colour, f'{colour} line', _box(x0, y - R['line_width'] / 2, top, x1, y + R['line_width'] / 2, top + PRINT)))
    X = d.get('text')
    if X:
        words = []                                         # (text, x, y, colour)
        n = T['columns']
        a, j = row_y(d, 0), row_y(d, len(T['rows']) - 1)
        for c in [1] + list(range(X['numbers_every'], n + 1, X['numbers_every'])):
            for y in (a + p, j - p):
                words.append((str(c), column_x(d, c), y, X['colour']))
        if X.get('letters'):
            for i, r in enumerate(T['rows']):
                for x in (column_x(d, 1) + p, column_x(d, n) - p):
                    words.append((r, x, row_y(d, i), X['colour']))
        if X.get('signs') and R:
            for y, colour, sign in lines(d):
                for x in (column_x(d, 1), column_x(d, n)):
                    words.append(('+' if sign == '+' else '−', x, y, colour))
        by = {}
        for t, x, y, colour in words:
            by.setdefault(colour, []).append((t, x, y))
        for colour, ws in sorted(by.items()):
            with BuildPart() as tp:
                with BuildSketch():
                    for t, x, y in ws:
                        with Locations(Location((x, y))):
                            Text(t, X['height'] / CAP, font_path=_ttf(), align=(Align.CENTER, Align.CENTER))
                extrude(amount=PRINT)
            out.append((colour, f'print {colour}', Pos(0, 0, top) * tp.part))
    return out


def seams(d):
    """The ys of the seams between the terminals' strip and each pair of rails: halfway between the numbers' row and
    the rails' nearer line."""
    if not d.get('seams') or not d.get('rails'):
        return []
    a = row_y(d, 0)
    near = [y for y, _, _ in lines(d) if 0 < y < a + d['rails']['gap'] + d['pitch']]
    y = (a + d['pitch'] + min(near)) / 2
    return [y, -y]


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
        export_step(whole, f'{tmp}/m.step', write_pcurves=False)      # a third the size; KiCad needs none
        return gzip.compress(open(f'{tmp}/m.step', 'rb').read(), mtime=0)


def step(d):
    """The gzipped STEP's bytes, kept by what it's made from: the data, this script, the font and build123d's version."""
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import kicad
    data = hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()
    return base64.b64decode(kicad.kept('breadboard-step', [os.path.abspath(__file__), os.path.join(HERE, 'modules.py'), FONT],
                                       (data, version('build123d')), lambda: base64.b64encode(_step(d)).decode()))


def make(ctx):
    """forge: the breadboard's gzipped STEP beside its data, the one there kept if it's the same model."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    rel = ctx.spec['outputs'][0].format(**ctx.values)
    return {rel: same.keep(ctx, rel, step(ctx.data), lambda a, b: same.step_same(gzip.decompress(a), gzip.decompress(b)))}


# ---------------------------------------------------------------------------------------------------------------------
# where a breadboard sits

def model_data(path):
    """A model's data file (Models/<name>.json), from the first repository here that has it."""
    sys.path.insert(0, HERE)
    from cards import model_file
    return json.load(open(model_file(os.path.splitext(os.path.basename(path))[0] + '.json')))


def _num(v):
    v = round(v, 4) + 0.0                            # no -0
    return f'{v:g}'


def block(path, x, y, turn):
    return (f'\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz {_num(x)} {_num(y)} 0)\n\t\t\t)\n\t\t\t(scale\n'
            f'\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 {turn})\n\t\t\t)\n\t\t)')


def area_boxes(repo, board, rev, entry):
    """[(x0, y0, x1, y1)] of each breadboard, in the PCB's frame (y down), from the plate's feature box and the board's
    measured outline; and the rule area's box they must be inside. Faults raise."""
    sys.path.insert(0, TOOLS)
    from common import repo_dir
    A = entry['area']
    plate = json.load(open(f"{repo_dir(repo)}/CAD/Parts/{A['plate']}/{A['plate']}.json"))
    feats = [f for b in plate['builds'] for x in b['boards'] if x['board'] == board
             for f in x.get('features', []) if f['label'] == A['feature']]
    if len(feats) != 1:
        raise SystemExit(f'{repo}|{board}|{rev}: {A["plate"]} has {len(feats)} "{A["feature"]}" features for {board}, not one')
    f = feats[0]
    outline = json.load(open(f'{repo_dir(repo)}/CAD/Boards/{board}/Rev {rev}/Outline.json'))
    ex, ey = outline['edge_box'][:2]
    x0, y0, x1, y1 = f['box']
    rows = f.get('rows', 1)
    d = model_data(entry['model'])
    L, W = d['body']['size'][:2]
    if abs((x1 - x0) - L) > FIT or abs((y1 - y0) / rows - W) > FIT:
        raise SystemExit(f'{repo}|{board}|{rev}: the {A["feature"]} area is {x1 - x0:g} x {(y1 - y0) / rows:g} a row, '
                         f'the breadboard {L:g} x {W:g}')
    h = (y1 - y0) / rows
    boxes = [(ex + x0, ey + y0 + i * h, ex + x1, ey + y0 + (i + 1) * h) for i in range(rows)]
    zones = [z for z in outline['zones'] if z['name'] == entry['rule_area']]
    if len(zones) != 1:
        raise SystemExit(f'{repo}|{board}|{rev}: {len(zones)} rule areas named {entry["rule_area"]}, not one')
    z = zones[0]['box']
    for b in boxes:
        if b[0] < z[0] - FIT or b[1] < z[1] - FIT or b[2] > z[2] + FIT or b[3] > z[3] + FIT:
            raise SystemExit(f'{repo}|{board}|{rev}: a breadboard at {b} isn\'t inside the {entry["rule_area"]} area {z}')
    return boxes, z


def wanted(text, key, entry, where):
    """{ref: [model block text]} for a board entry: the breadboards on their carrier."""
    sys.path.insert(0, HERE)
    from chips import footprints
    repo, board, rev = key.split('|')
    boxes, _ = area_boxes(repo, board, rev, entry)
    for fpid, s, e in footprints(text):
        b = text[s:e]
        if re.search(r'\(property "Reference" "%s"' % re.escape(entry['carrier']), b):
            m = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)( [-\d.]+)?\)', b)
            if m.group(3) and float(m.group(3)) % 360:
                raise SystemExit(f'{where}: {entry["carrier"]} is turned, which breadboards.py doesn\'t offset from')
            if '\n\t\t(layer "F.Cu")' not in b:
                raise SystemExit(f'{where}: {entry["carrier"]} isn\'t on the front')
            hx, hy = float(m.group(1)), float(m.group(2))
            # the model's frame has y up, the PCB's y down
            return {entry['carrier']: [block(entry['model'], (x0 + x1) / 2 - hx, -((y0 + y1) / 2 - hy), entry.get('turn', 0))
                                       for x0, y0, x1, y1 in boxes]}
    raise SystemExit(f'{where}: no footprint {entry["carrier"]}')


def breadboards(text, key, where, remove=False):
    """The PCB's text with its breadboards added (or removed), and what was done to each footprint."""
    sys.path.insert(0, HERE)
    from chips import footprints, models
    rules = json.load(open(DATA))
    fps = rules['footprints']
    entry = rules['boards'].get(key)
    paths = {r['model'] for r in fps.values()} | {b['model'] for b in rules['boards'].values()}
    want = {} if remove or not entry else wanted(text, key, entry, where)
    out, done, at = [], [], 0
    for fpid, s, e in footprints(text):
        b = text[s:e]
        ref = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
        ours = [(ms, me) for p, ms, me in models(b) if p in paths]
        rule = fps.get(fpid)
        if rule is None and ref not in want and not ours:
            continue
        add = []
        if not remove:
            if rule:
                if '\n\t\t(layer "F.Cu")' not in b:
                    raise SystemExit(f'{where} {ref}: not on the front, which breadboards.py doesn\'t draw')
                x, y = rule.get('at', [0, 0])
                add = [block(rule['model'], x, y, rule.get('turn', 0))]
            add += want.get(ref, [])
        base = b
        for ms, me in reversed(ours):
            base = base[:ms - 1] + base[me:]                # with the newline before it
        nb = base
        if add:
            ms = models(base)
            end = ms[-1][2] if ms else base.rindex('\n\t)')
            nb = base[:end] + ''.join('\n' + w for w in add) + base[end:]
        if nb == b:
            continue
        n = len(ours) if remove else len(add)
        done.append((ref, f'{n} breadboard{"s" * (n != 1)}' + (' removed' if remove else ' (again)' if ours else '')))
        out.append(text[at:s]); out.append(nb); at = e
    out.append(text[at:])
    return ''.join(out), done


def nat(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def check():
    """Every breadboard footprint and board entry: the table, and the faults."""
    sys.path.insert(0, TOOLS)
    sys.path.insert(0, HERE)
    from common import repo_dir, present
    from chips import footprints
    rules = json.load(open(DATA))
    word = re.compile(r'^breadboard\b(?!.*(header|helper|logo))', re.I)
    rows, faults = [], []
    for repo in present():
        for pcb in sorted(glob.glob(f'{repo_dir(repo)}/Hardware/*/Rev */*.kicad_pcb'), key=nat):
            board, rev = pcb.split('/Hardware/')[1].split('/')[:2]
            key = f'{repo}|{board}|{rev[4:]}'
            text = open(pcb).read()
            entry = rules['boards'].get(key)
            try:
                new, _ = breadboards(text, key, key)
            except SystemExit as x:
                faults.append(str(x)); new = None
            for fpid, s, e in footprints(text):
                name = fpid.split(':')[-1]
                if fpid not in rules['footprints']:
                    if word.search(name):
                        faults.append(f'{key}: {fpid} looks like a breadboard, and breadboards.json has no rule for it')
                    continue
                ref = re.search(r'\(property "Reference" "([^"]*)"', text[s:e]).group(1)
                model = os.path.basename(rules['footprints'][fpid]['model'])
                rows.append(f'{key:34} {ref:4} on its own footprint     {model:30} {"drawn" if new == text else "not drawn"}')
            if entry:
                try:
                    boxes, z = area_boxes(repo, board, rev[4:], entry)
                    model = os.path.basename(entry['model'])
                    same = all(abs(a - b) <= FIT for a, b in zip((boxes[0][0], boxes[0][1], boxes[-1][2], boxes[-1][3]), z))
                    rows.append(f'{key:34} {entry["carrier"]:4} {len(boxes)} on the carrier       {model:30} '
                                f'{"drawn" if new == text else "not drawn"}; the {entry["rule_area"]} area '
                                f'{"is exactly theirs" if same else "holds them"}')
                except SystemExit as x:
                    faults.append(str(x))
    for key in rules['boards']:
        repo = key.split('|')[0]
        if repo in present() and not os.path.exists(f'{repo_dir(repo)}/Hardware/{key.split("|")[1]}/Rev {key.split("|")[2]}'):
            faults.append(f'{key}: no such revision')
    return rows, faults


def main():
    if '--check' in sys.argv:
        rows, faults = check()
        print('\n'.join(rows))
        for f in faults:
            print('FAULT', f)
        print(f'breadboards: {len(rows)} places, {len(faults)} faults')
        sys.exit(1 if faults else 0)
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) == 2 and args[0].endswith('.json'):
        open(args[1], 'wb').write(step(json.load(open(args[0]))))
        return
    if len(args) != 3:
        raise SystemExit(__doc__)
    sys.path.insert(0, TOOLS)
    from common import repo_dir
    repo, board, rev = args
    key = f'{repo}|{board}|{rev}'
    pcb = f'{repo_dir(repo)}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'
    text = open(pcb).read()
    new, done = breadboards(text, key, key, remove='--remove' in sys.argv)
    for ref, what in sorted(done, key=lambda d: nat(d[0])):
        print(f'  {ref:5} {what}')
    if new == text:
        print(f'{repo} {board} {rev}: nothing to change'); return
    if '--dry' in sys.argv:
        print(f'{repo} {board} {rev}: {len(done)} to change (--dry: nothing written)'); return
    open(pcb, 'w').write(new)
    print(f'{repo} {board} {rev}: {len(done)} changed. Then forge make and forge check for it')


if __name__ == '__main__':
    main()
