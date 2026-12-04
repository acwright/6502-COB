#!/usr/bin/env python3
"""Jumper shunts on the header pins a builder fits them on, in a board's 3D models; and the shunt's own model.

  make(ctx)                            forge: Models/<name>.step, from Models/<name>.json (kind "shunt model")
  shunts.py REPO "Board" REV           add a shunt on each pair of pins shunts.json gives that revision, and report
  shunts.py REPO "Board" REV --dry     report only
  shunts.py REPO "Board" REV --remove  take every shunt this added back out
  shunts.py --check                    shunts.json against Tools/data/jumpers.json and the PCBs, and list it: every
                                       header jumper, its shunts and where they come from; exit 1 on a fault
  shunts.py DATA.json OUT              the model's STEP, by hand

KiCad draws a pin header bare. This adds the shunt to the header's footprint as one more 3D model for each pair of pins
it sits on, so the shunt moves with its header and every render, the STEP and the measured data get it. Which pins:
shunts.json, one entry a header jumper on each revision, from the "What to do" of Tools/data/jumpers.json (the same
data the README's Jumpers tables and the BOM's shunt rows come from) and the build guides. A header left empty as
built has no pairs; one no document gives a setting for is null and gets no shunt. Solder jumpers take no shunt and
aren't listed. Each pair names a net one of its pins carries, and the PCB must agree, so a pin number can't put a
shunt on the wrong pair unnoticed.

The model is centred between its two contacts, its long side along x and its underside at z 0, and it is the same
turned half round, so a pair is drawn with the model's centre on the pins' midpoint, turned 0 or 90 degrees by the
way the pair runs: KiCad's sign for a model's turn doesn't matter. Its underside sits on the header's plastic
(shunts.json "seat").

Only the footprints' model lists change, as text, so the production files, the BOM and the drawings don't; this may be
run on a made revision too. Running it twice changes nothing, and --remove gives the file back byte for byte. Then
forge measure "Board/Rev", forge make and forge check for that board.

The model is made by build123d (Tools/work/venv; forge runs it there), from its data file in Models/: the body a box
with two openings on top, coloured. Its bytes are kept by what they're made from (Tools/forge/kicad.py), and a model
made again that is the same STEP in all but OpenCASCADE's order is kept as it was (Tools/forge/same.py), so its bytes
stay the same in every repository that carries it.
"""
import base64, hashlib, json, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'shunts.json')


# ---------------------------------------------------------------------------------------------------------------------
# the model

def _solids(d):
    """[(colour name, label, solid)] of the shunt."""
    from build123d import Box, Pos
    B = d['body']
    w, t, h = B['size']
    body = Pos(0, 0, h / 2) * Box(w, t, h)
    ow, ot = d['openings']['size']
    for x in (-d['pitch'] / 2, d['pitch'] / 2):
        body = body - Pos(x, 0, h / 2) * Box(ow, ot, h + 1)
    return [(B['colour'], 'body', body)]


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
    return base64.b64decode(kicad.kept('shunt-step', [os.path.abspath(__file__)], (data, version('build123d')),
                                       lambda: base64.b64encode(_step(d)).decode()))


def make(ctx):
    """forge: the shunt's STEP beside its data, the one there kept if it's the same model."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    rel = ctx.spec['outputs'][0].format(**ctx.values)
    return {rel: same.keep(ctx, rel, step(ctx.data), same.step_same)}


# ---------------------------------------------------------------------------------------------------------------------
# the editor

def _num(v):
    v = round(v, 4) + 0.0                            # no -0
    return f'{v:g}'


def block(path, x, y, z, turn):
    return (f'\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz {_num(x)} {_num(y)} {_num(z)})\n\t\t\t)\n\t\t\t(scale\n'
            f'\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 {turn})\n\t\t\t)\n\t\t)')


def pads(b):
    """{pad number: (x, y, net)} of one footprint, in its own frame (the PCB file's: y down)."""
    sys.path.insert(0, HERE)
    from chips import block_end
    out = {}
    for m in re.finditer(r'\n\t\t\(pad "([^"]*)" \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+)[^)]*\)', b):
        s = m.start() + 1
        net = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', b[s:block_end(b, s)])
        out[m.group(1)] = (float(m.group(2)), float(m.group(3)), net.group(1) if net else '')
    return out


def wanted(b, entry, rules, where):
    """The model blocks a header's shunts are, from its entry in shunts.json: [text]."""
    ps = pads(b)
    out = []
    for pair in entry['pairs'] or []:
        a, c = (ps.get(str(n)) for n in pair['pins'])
        if a is None or c is None:
            raise SystemExit(f'{where}: no pad {pair["pins"]}')
        if pair['net'] not in (a[2], c[2]):
            raise SystemExit(f'{where}: pins {pair["pins"]} carry {a[2]} and {c[2]}, not {pair["net"]}')
        dx, dy = c[0] - a[0], c[1] - a[1]
        if abs(round((dx * dx + dy * dy) ** 0.5, 3) - 2.54) > 0.001 or (dx and dy):
            raise SystemExit(f'{where}: pins {pair["pins"]} aren\'t next to each other in a row')
        # the model's frame has y up, the footprint's y down; the model is the same turned half round
        out.append(block(rules['model'], (a[0] + c[0]) / 2, -(a[1] + c[1]) / 2, rules['seat'], 0 if dx else 90))
    return out


def shunts(text, entries, rules, where, remove=False):
    """The PCB's text with its shunts added (or removed), and what was done to each footprint."""
    sys.path.insert(0, HERE)
    from chips import footprints, models
    out, done, at, seen = [], [], 0, set()
    for fpid, s, e in footprints(text):
        b = text[s:e]
        ref = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
        ours = [(ms, me) for p, ms, me in models(b) if p == rules['model']]
        if ref not in entries and not ours:
            continue
        seen.add(ref)
        if ref in entries and '\n\t\t(layer "F.Cu")' not in b:
            raise SystemExit(f'{where} {ref}: not on the front, which shunts.py doesn\'t draw')
        base = b
        for ms, me in reversed(ours):
            base = base[:ms - 1] + base[me:]                # with the newline before it
        nb = base
        want = [] if remove else wanted(b, entries.get(ref, {'pairs': []}), rules, f'{where} {ref}')
        if want:
            ms = models(base)
            end = ms[-1][2] if ms else base.rindex('\n\t)')
            nb = base[:end] + ''.join('\n' + w for w in want) + base[end:]
        if nb == b:
            continue
        n = len(want)
        done.append((ref, f'{len(ours)} shunt{"s" * (len(ours) != 1)} removed' if remove else
                     f'{n} shunt{"s" * (n != 1)}' + (f' (was {len(ours)})' if ours else '')))
        out.append(text[at:s]); out.append(nb); at = e
    missing = [r for r, x in entries.items() if x['pairs'] and r not in seen]
    if missing:
        raise SystemExit(f'{where}: no footprint {", ".join(missing)}')
    out.append(text[at:])
    return ''.join(out), done


def nat(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def check():
    """shunts.json against jumpers.json and the PCBs: the table, and the faults."""
    sys.path.insert(0, TOOLS)
    from common import load, repo_dir, present
    rules = json.load(open(DATA))
    faults, rows = [], []
    for e in load('jumpers.json'):
        for rev in e['revs']:
            key = f"{e['repo']}|{e['board']}|{rev}"
            got = rules['boards'].get(key, {})
            heads = [r for r in e['refs'] if r in got]
            if not heads:
                if e['shunts']:
                    faults.append(f'{key} {",".join(e["refs"])}: jumpers.json gives {e["shunts"]} shunts, shunts.json none')
                continue
            if any(got[r]['pairs'] is None for r in heads):
                continue
            n = sum(len(got[r]['pairs']) for r in heads)
            if n != e['shunts']:
                faults.append(f'{key} {",".join(heads)}: {n} shunts here, jumpers.json (the BOM) {e["shunts"]}')
    for key, refs in sorted(rules['boards'].items(), key=lambda kv: [nat(x) for x in kv[0].split('|')]):
        repo, board, rev = key.split('|')
        if repo not in present():
            continue
        pcb = f'{repo_dir(repo)}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'
        try:
            text = open(pcb).read()
            new, _ = shunts(text, refs, rules, key)
        except SystemExit as x:
            faults.append(str(x)); continue
        except OSError:
            faults.append(f'{key}: no PCB'); continue
        has = (text == new)
        for ref in sorted(refs, key=nat):
            p = refs[ref]['pairs']
            what = 'unknown: no shunt' if p is None else 'none' if not p else ', '.join(f'pins {a}-{b} ({x["net"]})' for x in p for a, b in [x['pins']])
            rows.append(f'{key:34} {ref:4} {what:44} {"" if p is None or not p else "drawn" if has else "not drawn"}')
    return rows, faults


def main():
    if '--check' in sys.argv:
        rows, faults = check()
        print('\n'.join(rows))
        for f in faults:
            print('FAULT', f)
        print(f'shunts: {len(rows)} header jumpers, {len(faults)} faults')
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
    rules = json.load(open(DATA))
    key = f'{repo}|{board}|{rev}'
    entries = rules['boards'].get(key, {})
    pcb = f'{repo_dir(repo)}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'
    text = open(pcb).read()
    new, done = shunts(text, entries, rules, key, remove='--remove' in sys.argv)
    for ref, what in sorted(done, key=lambda d: nat(d[0])):
        print(f'  {ref:5} {what}')
    for ref in sorted(entries, key=nat):
        if entries[ref]['pairs'] is None and '--remove' not in sys.argv:
            print(f'  {ref:5} left empty: no document gives its setting (shunts.json)')
    if new == text:
        print(f'{repo} {board} {rev}: nothing to change'); return
    if '--dry' in sys.argv:
        print(f'{repo} {board} {rev}: {len(done)} to change (--dry: nothing written)'); return
    open(pcb, 'w').write(new)
    print(f'{repo} {board} {rev}: {len(done)} changed. Then forge measure "{board}/{rev}", forge make and forge check')


if __name__ == '__main__':
    main()
