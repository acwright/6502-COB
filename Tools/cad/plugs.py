#!/usr/bin/env python3
"""The pins of the DIP plugs, in a board's 3D models; and the pins' own models.

  make(ctx)                           forge: Models/<name>.step, from Models/<name>.json (kind "plug model")
  plugs.py REPO "Board" REV           put the pins on each plug footprint plugs.json names, and report
  plugs.py REPO "Board" REV --dry     report only
  plugs.py REPO "Board" REV --remove  take every plug's pins this added back off
  plugs.py --check                    every plug footprint on every PCB here, its pins' model and whether it's drawn;
                                      exit 1 on a fault (a plug with no rule, pads that aren't where the model's pins
                                      are, a board thicker or thinner than the model was made for)
  plugs.py DATA.json OUT              a plug's pins' STEP, by hand

A small board that plugs into a DIP socket on another board (the ACE Alliance RAM Patch, the RTC Adapter) does it on
two strips of machined round pins soldered into its plug footprint, their plastic under the board. KiCad draws that
footprint bare. This adds the pins to the footprint as its 3D model, so every render, the STEP and the measured data
get them. Which model: plugs.json, one rule a plug footprint, so every footprint of that name gets the same pins, and a
revision whose build trims the pins flush on top (plugs.json "boards") gets the trimmed model instead.

The model is drawn in the footprint's own frame, as KiCad's DIP models are: pin 1 at the origin, the first row running
towards -y (y up) at the pitch, the second row the row spacing over at +x and back; z 0 the board's top. So it is drawn
with no offset and no turn. It is made for one board thickness (its data's "board"), and the PCB's must be the same.

Only the footprints' model lists change, as text, so the production files, the BOM and the drawings don't; this may be
run on a made revision too. Running it twice changes nothing, and --remove gives the file back byte for byte. Then
forge make and forge check for that board (and forge measure, where the board is measured).

The model is made by build123d (Tools/work/venv; forge runs it there), from its data file in Models/: each row's
plastic strip a block under the board, a little below it, held off by each pin's shoulder; each pin's collar let into
the strip's underside, its round head below that, its end rounded, and its thinner round tail up through the board, its
end rounded, or cut flush with the board's top where the data says the pins are trimmed. Its
bytes are kept by what they're made from (Tools/forge/kicad.py), and a model made again that is the same STEP in all but
OpenCASCADE's order is kept as it was (Tools/forge/same.py), so its bytes stay the same in every repository that has it.
"""
import base64, glob, hashlib, json, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'plugs.json')
FIT = 0.001         # mm: how far a pad may stand from its pin in the model


# ---------------------------------------------------------------------------------------------------------------------
# the model

def pins(d):
    """{pin number: (x, y)} in the model's frame (y up): pin 1 at the origin, down the first row, back up the second."""
    n = d['pins'] // 2
    out = {}
    for i in range(n):
        out[i + 1] = (0.0, -i * d['pitch'])
        out[d['pins'] - i] = (d['rows'], -i * d['pitch'])
    return out


def _pin(diameter, z0, z1, tip, end):
    """A round pin from z0 up to z1, its free end (end: 'bottom' or 'top') rounded by tip (0: cut flat)."""
    from build123d import Axis, Cylinder, GeomType, Pos, fillet
    p = Pos(0, 0, (z0 + z1) / 2) * Cylinder(diameter / 2, z1 - z0)
    if tip:
        rims = p.edges().filter_by(GeomType.CIRCLE).sort_by(Axis.Z)
        p = fillet([rims[0] if end == 'bottom' else rims[-1]], tip)
    return p


def _solids(d):
    """[(colour name, label, solid)] of the plug's pins and their strips. Down from the board's underside: each pin's
    shoulder, which the board stops, then the strip, then the head, which plugs into the socket; up from it the tail,
    through the board and out of its top."""
    from build123d import Box, Compound, Cone, Cylinder, Pos
    t, S, H, T, C = d['board'], d['strip'], d['head'], d['tail'], d['shoulder']
    n, p = d['pins'] // 2, d['pitch']
    s0 = -t - C['height']                                # the strip's top
    s1 = s0 - S['height']                                # its underside, where the heads come out
    R = S['collar']
    collar = Pos(0, 0, s1 + R['depth'] / 2) * Cylinder(R['diameter'] / 2, R['depth'])
    strips, metal = [], []
    for x in (0.0, d['rows']):
        strip = Pos(x, -(n - 1) * p / 2, (s0 + s1) / 2) * Box(S['width'], n * p, S['height'])
        for y in range(n):
            strip = strip - Pos(x, -y * p, 0) * collar
        strips.append(strip)
    top = 0.0 if T.get('trimmed') else -t + T['length']
    head = _pin(H['diameter'], s1 - H['length'], s1, H['tip'], 'bottom')
    tail = _pin(T['diameter'], -t, top, 0 if T.get('trimmed') else T['tip'], 'top')
    shoulder = Pos(0, 0, -t - C['height'] / 2) * Cone(C['diameter'] / 2, T['diameter'] / 2, C['height'])
    for x, y in pins(d).values():
        metal += [Pos(x, y, 0) * s for s in (head, collar, shoulder, tail)]
    return [(S['colour'], 'strips', Compound(children=strips)),
            (H['colour'], 'pins', Compound(children=metal))]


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
    """The STEP's bytes, kept by what it's made from: the data, this script and build123d's version."""
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import kicad
    data = hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()
    return base64.b64decode(kicad.kept('plug-step', [os.path.abspath(__file__)], (data, version('build123d')),
                                       lambda: base64.b64encode(_step(d)).decode()))


def make(ctx):
    """forge: the pins' STEP beside their data, the one there kept if it's the same model."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    rel = ctx.spec['outputs'][0].format(**ctx.values)
    return {rel: same.keep(ctx, rel, step(ctx.data), same.step_same)}


# ---------------------------------------------------------------------------------------------------------------------
# the editor

def model_data(path):
    """A model's data file (Models/<name>.json), from the first repository here that has it."""
    sys.path.insert(0, HERE)
    from cards import model_file
    return json.load(open(model_file(os.path.splitext(os.path.basename(path))[0] + '.json')))


def block(path):
    return (f'\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t\t(scale\n'
            f'\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t)')


def pads(b):
    """{pad number: (x, y)} of one footprint, in the model's frame (y up)."""
    return {m.group(1): (float(m.group(2)), -float(m.group(3)) + 0.0)
            for m in re.finditer(r'\n\t\t\(pad "([^"]*)" \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+)[^)]*\)', b)}


def thickness(text):
    return float(re.search(r'\(general\s*\(thickness ([\d.]+)\)', text).group(1))


def rule_for(key, ref, fpid, rules):
    """The model a plug footprint gets on this revision: the board's own rule for it, else its footprint's."""
    own = rules['boards'].get(key, {}).get(ref)
    if own:
        return own['model']
    r = rules['footprints'].get(fpid)
    return r and r['model']


def fit(b, text, path, where):
    """Faults if the model's pins aren't on the footprint's pads, or it was made for another board thickness."""
    d = model_data(path)
    ps, want = pads(b), pins(d)
    if set(ps) != {str(n) for n in want}:
        raise SystemExit(f'{where}: pads {sorted(ps, key=nat)} aren\'t the model\'s {d["pins"]} pins')
    for n, (x, y) in want.items():
        px, py = ps[str(n)]
        if abs(px - x) > FIT or abs(py - y) > FIT:
            raise SystemExit(f'{where}: pad {n} is at ({px:g}, {py:g}), the model\'s pin at ({x:g}, {y:g})')
    if abs(thickness(text) - d['board']) > FIT:
        raise SystemExit(f'{where}: the board is {thickness(text):g} mm thick, {os.path.basename(path)} made for '
                         f'{d["board"]:g}')


def plugs(text, key, where, remove=False):
    """The PCB's text with its plugs' pins added (or removed), and what was done to each footprint."""
    sys.path.insert(0, HERE)
    from chips import footprints, models
    rules = json.load(open(DATA))
    paths = {r['model'] for r in rules['footprints'].values()} | \
            {r['model'] for b in rules['boards'].values() for r in b.values()}
    out, done, at = [], [], 0
    for fpid, s, e in footprints(text):
        b = text[s:e]
        ref = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
        ours = [(ms, me) for p, ms, me in models(b) if p in paths]
        path = rule_for(key, ref, fpid, rules)
        if path is None and not ours:
            continue
        add = []
        if path and not remove:
            if '\n\t\t(layer "F.Cu")' not in b:
                raise SystemExit(f'{where} {ref}: not on the front, which plugs.py doesn\'t draw')
            fit(b, text, path, f'{where} {ref}')
            add = [block(path)]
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
        name = os.path.splitext(os.path.basename(path))[0] if path else 'pins'
        done.append((ref, f'{name} removed' if remove else name + (' (again)' if ours else '')))
        out.append(text[at:s]); out.append(nb); at = e
    out.append(text[at:])
    return ''.join(out), done


def nat(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def check():
    """Every plug footprint on every PCB here: the table, and the faults."""
    sys.path.insert(0, TOOLS)
    sys.path.insert(0, HERE)
    from common import repo_dir, present
    from chips import footprints
    rules = json.load(open(DATA))
    word = re.compile(r'\bplug\b', re.I)
    rows, faults = [], []
    for repo in present():
        for pcb in sorted(glob.glob(f'{repo_dir(repo)}/Hardware/*/Rev */*.kicad_pcb'), key=nat):
            board, rev = pcb.split('/Hardware/')[1].split('/')[:2]
            key = f'{repo}|{board}|{rev[4:]}'
            text = open(pcb).read()
            try:
                new, _ = plugs(text, key, key)
            except SystemExit as x:
                faults.append(str(x)); new = None
            for fpid, s, e in footprints(text):
                ref = re.search(r'\(property "Reference" "([^"]*)"', text[s:e]).group(1)
                path = rule_for(key, ref, fpid, rules)
                if path is None:
                    if fpid.startswith('6502 Parts:') and word.search(fpid.split(':')[-1]):
                        faults.append(f'{key}: {fpid} looks like a plug, and plugs.json has no rule for it')
                    continue
                rows.append(f'{key:36} {ref:4} {fpid.split(":")[1]:14} {os.path.splitext(os.path.basename(path))[0]:38} '
                            f'{"drawn" if new == text else "not drawn"}')
    for key in rules['boards']:
        repo, board, rev = key.split('|')
        if repo in present() and not os.path.exists(f'{repo_dir(repo)}/Hardware/{board}/Rev {rev}'):
            faults.append(f'{key}: no such revision')
    return rows, faults


def main():
    if '--check' in sys.argv:
        rows, faults = check()
        print('\n'.join(rows))
        for f in faults:
            print('FAULT', f)
        print(f'plugs: {len(rows)} plugs, {len(faults)} faults')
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
    new, done = plugs(text, key, key, remove='--remove' in sys.argv)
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
