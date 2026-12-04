#!/usr/bin/env python3
"""Memory cards in their sockets, in a board's 3D models; and the cards' own models.

  make(ctx)                           forge: Models/<name>.step, from Models/<name>.json (kind "card model")
  cards.py REPO "Board" REV           put the card in each CompactFlash and SD socket cards.json names, and report
  cards.py REPO "Board" REV --dry     report only
  cards.py REPO "Board" REV --remove  take every card this added back out
  cards.py --check                    every card socket on every PCB here, its card and whether it's drawn; exit 1 on
                                      a fault (a socket with no rule, a socket model the rule wasn't measured from)
  cards.py --fit [REPO]               (build123d) each socket with its card, as solids: the overlaps, that the card
                                      touches its stop, and that the socket holds it every way; exit 1 on a fault
  cards.py DATA.json OUT              a card's STEP, by hand

KiCad draws a card socket empty. This adds the card to the socket's footprint as one more 3D model, so the card moves
with its socket and every render, the STEP and the measured data get it. Which card and where: cards.json, one entry a
socket footprint, so every footprint of that name gets the same card, fully inserted. Where it sits is measured from
the socket's own 3D model as the footprint places it, which the entry keeps (its "socket" model block) and every
footprint must still have: the face the card's front stops on ("stop", a y in the footprint's frame, y up), the way
the card runs out of the socket ("runs"), and the x and z the card is centred on ("centre": the middle of a
CompactFlash socket's pins, which the card's contact holes take and its grooves' ribs share; the floor of an SD
socket's slot, which the card rests on). The card's model has its front edge at y 0, centred on x, its underside at
z 0, running back towards -y, so it is drawn at (centre x, stop, z) and turned 180 when it runs towards +y.

Only the footprints' model lists change, as text, so the production files, the BOM and the drawings don't; this may be
run on a made revision too. Running it twice changes nothing, and --remove gives the file back byte for byte. Then
forge measure "Board/Rev" (where the board is measured), forge make and forge check for that board.

A card's model is made by build123d (Tools/work/venv; forge runs it there), from its data file in Models/: the body
an outline extruded, less its cuts and holes; its label let into the top, with its name in Bebas Neue; any parts (an
SD card's pads and slider) let into it. Its bytes are kept by what they're made from (Tools/forge/kicad.py), and a
model made again that is the same STEP in all but OpenCASCADE's order is kept as it was (Tools/forge/same.py), so its
bytes stay the same in every repository that carries it.
"""
import base64, glob, hashlib, json, math, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'cards.json')
FONT = os.path.join(TOOLS, 'logos', 'BebasNeue-Regular.woff2')
TOUCH = 0.01        # mm³: less than this is no overlap
STEP_IN = 0.05      # mm the card is moved to show it touches its stop, or is held


# ---------------------------------------------------------------------------------------------------------------------
# the card's model

def _box(b):
    from build123d import Box, Pos
    x0, y0, z0, x1, y1, z1 = b
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def _solids(d):
    """[(colour name, label, solid)] of the card."""
    from build123d import (Align, BuildPart, BuildSketch, Cylinder, Location, Locations, Polygon, Pos, Rot,
                           RectangleRounded, Text, extrude, fillet)
    sys.path.insert(0, HERE)
    from modules import CAP, _ttf
    B = d['body']
    t = B['thickness']
    with BuildPart() as bp:
        with BuildSketch() as sk:
            Polygon(*[tuple(p) for p in B['outline']], align=None)
            for x, y, r in B.get('round', []):
                v = min(sk.vertices(), key=lambda v: (v.X - x) ** 2 + (v.Y - y) ** 2)
                fillet([v], r)
        extrude(amount=t)
    body = bp.part
    for c in d.get('cuts', []):
        body = body - _box(c['box'])
    H = d.get('holes')
    if H:
        first = -(H['columns'] - 1) * H['pitch'] / 2
        for z in H['rows']:
            for i in range(H['columns']):
                body = body - Pos(first + i * H['pitch'], -H['depth'] / 2, z) * Rot(90, 0, 0) * \
                    Cylinder(H['diameter'] / 2, H['depth'] + 0.002)
    out = []
    parts = [(p['colour'], p['what'], _box(p['box'])) for p in d.get('parts', [])]
    for _, _, s in parts:
        body = body - s
    L, T = d.get('label'), d.get('text')
    if L:
        x0, y0, x1, y1 = L['box']
        with BuildPart() as lp:
            with BuildSketch():
                with Locations(((x0 + x1) / 2, (y0 + y1) / 2)):
                    RectangleRounded(x1 - x0, y1 - y0, L['radius'])
            extrude(amount=L['depth'])
        label = Pos(0, 0, t - L['depth']) * lp.part
        body = body - label
        if T:
            with BuildPart() as tp:
                with BuildSketch():
                    with Locations(Location(tuple(T['at']))):
                        Text(T['text'], T['height'] / CAP, font_path=_ttf(), align=(Align.CENTER, Align.CENTER))
                extrude(amount=L['depth'])
            words = Pos(0, 0, t - L['depth']) * tp.part
            label = label - words
            out.append((T['colour'], T['text'], words))
        out.insert(0, (L['colour'], 'label', label))
    return [(B['colour'], 'body', body)] + out + parts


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
    return base64.b64decode(kicad.kept('card-step', [os.path.abspath(__file__), os.path.join(HERE, 'modules.py'), FONT],
                                       (data, version('build123d')), lambda: base64.b64encode(_step(d)).decode()))


def make(ctx):
    """forge: the card's STEP beside its data, the one there kept if it's the same model."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    rel = ctx.spec['outputs'][0].format(**ctx.values)
    return {rel: same.keep(ctx, rel, step(ctx.data), same.step_same)}


# ---------------------------------------------------------------------------------------------------------------------
# where a card sits

def model_file(name):
    """A file in Models/ of the first repository here that has it (a model is the same bytes in every one)."""
    sys.path.insert(0, TOOLS)
    from common import repo_dir, present
    for r in present():
        f = os.path.join(repo_dir(r), 'Models', name)
        if os.path.exists(f):
            return f
    raise SystemExit(f'no repository here has Models/{name}')


def card_data(rule):
    return json.load(open(model_file(os.path.basename(rule['card'])[:-5] + '.json')))


def seat(rule, d=None):
    """The card's model block's offset and turn, in the footprint's frame: ((x, y, z), turn)."""
    d = d or card_data(rule)
    x, z = rule['centre']
    if rule['rest'] == 'middle':
        z -= d['body']['thickness'] / 2
    elif rule['rest'] != 'floor':
        raise SystemExit(f'cards.json: rest is "middle" or "floor", not {rule["rest"]!r}')
    return (x, rule['stop'], round(z, 4)), {'-y': 0, '+y': 180}[rule['runs']]


def _num(v):
    v = round(v, 4) + 0.0                            # no -0
    return f'{v:g}'


def block(path, at, turn):
    x, y, z = at
    return (f'\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz {_num(x)} {_num(y)} {_num(z)})\n\t\t\t)\n\t\t\t(scale\n'
            f'\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 {turn})\n\t\t\t)\n\t\t)')


def _xyz(b, what):
    m = re.search(r'\(' + what + r'\s*\(xyz ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)\)', b)
    return [float(v) + 0.0 for v in m.groups()]


def socket_block(b, path):
    """The socket's model block in a footprint's text, as cards.json writes it, or None."""
    sys.path.insert(0, HERE)
    from chips import models
    for p, ms, me in models(b):
        if p == path:
            m = b[ms:me]
            return {'model': p, 'offset': _xyz(m, 'offset'), 'scale': _xyz(m, 'scale'), 'rotate': _xyz(m, 'rotate')}
    return None


def same_block(a, b):
    return a['model'] == b['model'] and all(abs(x - y) < 1e-9 for k in ('offset', 'scale', 'rotate')
                                            for x, y in zip(a[k], b[k]))


def cards(text, where, remove=False):
    """The PCB's text with its cards added (or removed), and what was done to each footprint."""
    sys.path.insert(0, HERE)
    from chips import footprints, models
    rules = json.load(open(DATA))['sockets']
    paths = {r['card'] for r in rules.values()}
    out, done, at = [], [], 0
    for fpid, s, e in footprints(text):
        b = text[s:e]
        ours = [(ms, me) for p, ms, me in models(b) if p in paths]
        rule = rules.get(fpid)
        if rule is None and not ours:
            continue
        ref = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
        want = []
        if rule and not remove:
            if '\n\t\t(layer "F.Cu")' not in b:
                raise SystemExit(f'{where} {ref}: not on the front, which cards.py doesn\'t draw')
            got = socket_block(b, rule['socket']['model'])
            if got is None or not same_block(got, rule['socket']):
                raise SystemExit(f'{where} {ref}: its socket model block isn\'t the one cards.json\'s seat was measured '
                                 f'from ({got}); measure the seat again')
            want = [block(rule['card'], *seat(rule))]
        base = b
        for ms, me in reversed(ours):
            base = base[:ms - 1] + base[me:]                # with the newline before it
        nb = base
        if want:
            ms = models(base)
            end = ms[-1][2] if ms else base.rindex('\n\t)')
            nb = base[:end] + ''.join('\n' + w for w in want) + base[end:]
        if nb == b:
            continue
        name = os.path.basename(rule['card'])[:-5] if rule else 'card'
        done.append((ref, f'{name} removed' if remove else f'{name}' + (' (again)' if ours else '')))
        out.append(text[at:s]); out.append(nb); at = e
    out.append(text[at:])
    return ''.join(out), done


def nat(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def check():
    """Every card socket on every PCB here: the table, and the faults."""
    sys.path.insert(0, TOOLS)
    sys.path.insert(0, HERE)
    from common import repo_dir, present
    from chips import footprints
    rules = json.load(open(DATA))['sockets']
    word = re.compile(r'(compact ?flash|micro ?sd|\bsd\b|\bcf\b).*(socket|slot|holder|connector)', re.I)
    rows, faults = [], []
    for repo in present():
        for pcb in sorted(glob.glob(f'{repo_dir(repo)}/Hardware/*/Rev */*.kicad_pcb'), key=nat):
            board, rev = pcb.split('/Hardware/')[1].split('/')[:2]
            key = f'{repo}|{board}|{rev[4:]}'
            text = open(pcb).read()
            try:
                new, _ = cards(text, key)
            except SystemExit as x:
                faults.append(str(x)); new = None
            for fpid, s, e in footprints(text):
                if fpid not in rules:
                    if word.search(fpid.split(':')[-1]):
                        faults.append(f'{key}: {fpid} looks like a card socket, and cards.json has no rule for it')
                    continue
                ref = re.search(r'\(property "Reference" "([^"]*)"', text[s:e]).group(1)
                card = os.path.basename(rules[fpid]['card'])[:-5]
                rows.append(f'{key:38} {ref:4} {fpid.split(":")[1]:42} {card:26} '
                            f'{"drawn" if new == text else "not drawn"}')
    return rows, faults


# ---------------------------------------------------------------------------------------------------------------------
# the fit, as solids

def placed(path, offset, scale, rotate):
    """A model's solids where KiCad draws them in the footprint's frame (y up): scaled, turned about x, y, then z, each
    by minus its angle, then moved by the offset, as KiCad's 3D viewer and STEP export do."""
    from build123d import Solid, import_step
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

    def rot(axis, deg):
        r = gp_Trsf(); r.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*axis)), math.radians(deg)); return r
    T = gp_Trsf(); T.SetTranslation(gp_Vec(*offset))
    M = T.Multiplied(rot((0, 0, 1), -rotate[2])).Multiplied(rot((0, 1, 0), -rotate[1])).Multiplied(rot((1, 0, 0), -rotate[0]))
    if len(set(scale)) != 1:
        raise SystemExit(f'{path}: an uneven scale {scale}, which cards.py doesn\'t place')
    if scale[0] != 1:
        S = gp_Trsf(); S.SetScaleFactor(scale[0]); M = M.Multiplied(S)
    return [Solid(BRepBuilderAPI_Transform(s.wrapped, M, True).Shape()) for s in import_step(path).solids()]


def _vol(a, b):
    v = 0.0
    for x in a:
        bx = x.bounding_box()
        for y in b:
            by = y.bounding_box()
            if bx.min.X > by.max.X or by.min.X > bx.max.X or bx.min.Y > by.max.Y or by.min.Y > bx.max.Y or \
                    bx.min.Z > by.max.Z or by.min.Z > bx.max.Z:
                continue
            both = x & y
            v += sum(s.volume for s in both.solids()) if both is not None else 0.0
    return v


def fit(rule):
    """One socket's card as solids: {what: mm³ or bool}."""
    from build123d import Pos
    d = card_data(rule)
    S = rule['socket']
    sock = placed(model_file(os.path.basename(S['model'])), S['offset'], S['scale'], S['rotate'])
    at, turn = seat(rule, d)
    with tempfile.TemporaryDirectory() as tmp:
        open(f'{tmp}/c.step', 'wb').write(step(d))
        card = placed(f'{tmp}/c.step', at, (1, 1, 1), (0, 0, turn))
    run = -1 if rule['runs'] == '-y' else 1
    moved = lambda dx, dy, dz: [Pos(dx, dy, dz) * c for c in card]
    return {
        'overlap with the socket': _vol(card, sock),
        'below the board\'s top': max(0.0, -min(c.bounding_box().min.Z for c in card)),
        'touches its stop': _vol(moved(0, -run * STEP_IN, 0), sock) > TOUCH,
        'held from above': _vol(moved(0, 0, STEP_IN if rule['rest'] == 'floor' else 0.3), sock) > TOUCH,
        'held from below': _vol(moved(0, 0, -(STEP_IN if rule['rest'] == 'floor' else 0.3)), sock) > TOUCH,
        'held from the sides': all(_vol(moved(dx, 0, 0), sock) > TOUCH for dx in (-1.0, 1.0)),
    }


def fit_faults(repo=None):
    """[(socket footprint, its fit)], [fault]: every rule a PCB of the repository uses (all of them without one)."""
    sys.path.insert(0, TOOLS)
    from common import repo_dir
    rules = json.load(open(DATA))['sockets']
    if repo:
        used = set()
        for pcb in glob.glob(f'{repo_dir(repo)}/Hardware/*/Rev */*.kicad_pcb'):
            used |= set(re.findall(r'\n\t\(footprint "([^"]+)"', open(pcb).read())) & set(rules)
    else:
        used = set(rules)
    rows, faults = [], []
    for fpid in sorted(used):
        rule = rules[fpid]
        f = fit(rule)
        rows.append((fpid, f))
        mis = rule.get('misfits', {})
        if f['overlap with the socket'] > max(TOUCH, mis.get('socket', 0)):
            faults.append(f"{fpid}: the card overlaps the socket {f['overlap with the socket']:.2f} mm³")
        below = f["below the board's top"]
        if below > mis.get('below_board', 0) + 1e-6:
            faults.append(f"{fpid}: the card's underside is {below:.3f} mm below the board's top"
                          + (f" (cards.json allows {mis['below_board']})" if 'below_board' in mis else ''))
        for what in ('touches its stop', 'held from above', 'held from below', 'held from the sides'):
            if not f[what]:
                faults.append(f'{fpid}: the card fails "{what}"')
    return rows, faults


def main():
    if '--check' in sys.argv:
        rows, faults = check()
        print('\n'.join(rows))
        for f in faults:
            print('FAULT', f)
        print(f'cards: {len(rows)} card sockets, {len(faults)} faults')
        sys.exit(1 if faults else 0)
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--fit' in sys.argv:
        rows, faults = fit_faults(args[0] if args else None)
        for fpid, f in rows:
            print(fpid)
            for k, v in f.items():
                unit = ' mm' if k.startswith('below') else ' mm³'
                print(f'  {k:26} {v:.3f}{unit}' if isinstance(v, float) else f'  {k:26} {"yes" if v else "NO"}')
        for f in faults:
            print('FAULT', f)
        print(f'card fit: {len(rows)} sockets, {len(faults)} faults')
        sys.exit(1 if faults else 0)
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
    new, done = cards(text, key, remove='--remove' in sys.argv)
    for ref, what in sorted(done, key=lambda d: nat(d[0])):
        print(f'  {ref:5} {what}')
    if new == text:
        print(f'{repo} {board} {rev}: nothing to change'); return
    if '--dry' in sys.argv:
        print(f'{repo} {board} {rev}: {len(done)} to change (--dry: nothing written)'); return
    open(pcb, 'w').write(new)
    print(f'{repo} {board} {rev}: {len(done)} changed. Then forge measure "{board}/{rev}", forge make and forge check')


if __name__ == '__main__':
    main()
