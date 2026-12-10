#!/usr/bin/env python3
"""Measures one board, once: its outline and holes, and its parts, into the data files every CAD part is made from.

  measure.py BOARD.kicad_pcb BOARD.step FOLDER [--again]        run it with Tools/work/venv (forge measure does)

It writes two files in FOLDER (CAD/Boards/<Board>/Rev X/):
  Outline.json   the board's edge, its corner radius and thickness, its mounting holes and its named rule areas
  Parts.json     every part: where it is, its pads, courtyard, drills and models, and its 3D body from the STEP

They change only when the board's outline, holes or parts do. When the PCB gives the same outline, holes and parts as
the files already hold, nothing is measured and nothing is written; --again measures all the same (a 3D model changed). A trace, the
silkscreen or a production export is none of these.

Millimeters, in the PCB file's own frame (x right, y down); heights are above the board's top face.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

OUTLINE = ('edge_box', 'radius', 'thickness', 'holes', 'zones', 'outlines')
BODY = ('body', 'height', 'profile', 'top')      # what comes from the STEP; the rest of a part is the PCB's
ABOUT = {'Outline.json': "A board's outline, mounting holes and named rule areas, measured by forge measure. Never edit it: measure the board again.",
         'Parts.json': "A board's parts: where each is, and its 3D body, measured by forge measure. body: its box; height: its top above the board; "
                       "profile: [from, to, box] of each band of it above the board; top: a round feature at its top. Never edit it: measure the board again."}


def pcb(path):
    """(outline, parts) as the PCB gives them."""
    from common import kicad
    d = json.loads(kicad.pcb_script(os.path.join(HERE, 'pcb.py'), path))
    d['holes'].sort(key=lambda h: (h['ref'], h['x'], h['y']))
    d['zones'].sort(key=lambda z: (z['name'], z['box']))
    return {k: d[k] for k in OUTLINE}, sorted(d['parts'], key=lambda p: (p['ref'], p['x'], p['y']))


def read(folder):
    """(outline, parts) as the data files hold them; (None, None) for a board not measured yet."""
    try:
        o, p = (json.load(open(os.path.join(folder, n))) for n in ('Outline.json', 'Parts.json'))
    except FileNotFoundError:
        return None, None
    return {k: o[k] for k in OUTLINE}, p['parts']


def moved(path, folder):
    """What the PCB now has that the data files don't: [] when nothing that matters changed."""
    o0, p0 = read(folder)
    if o0 is None:
        return ['it has never been measured']
    o1, p1 = pcb(path)
    out = [f'its {k.replace("edge_box", "size").replace("zones", "rule areas")} changed' for k in OUTLINE if o0[k] != o1[k]]
    bare = lambda ps: {(p['ref'], i): {k: v for k, v in p.items() if k not in BODY} for i, p in enumerate(ps)}
    a, b = bare(p0), bare(p1)
    refs = sorted({k[0] for k in a.keys() | b.keys() if a.get(k) != b.get(k)})
    if refs:
        out.append(f"{len(refs)} part{'s' if len(refs) > 1 else ''} changed: {', '.join(refs[:8])}{' …' if len(refs) > 8 else ''}")
    return out


def norm(s):
    return re.sub(r'[^A-Za-z0-9]', '', os.path.splitext(os.path.basename(s))[0]).lower()


def match(parts, found):
    """Give each part the bodies of its models in the STEP: matched by the model's name, then by overlap."""
    for p in parts:
        p.update(body=None, height=None, profile=[], top=None)
    tops, lost = {}, []
    for label, b, h, prof, rnd in found:
        best = None
        for i, p in enumerate(parts):
            ref = p['courtyard'] or p['pads']
            if not ref or not any(norm(label)[:12] == norm(m)[:12] for m in p['models']):
                continue
            score = max(0, min(b[2], ref[2]) - max(b[0], ref[0])) * max(0, min(b[3], ref[3]) - max(b[1], ref[1]))
            if best is None or score > best[0]:
                best = (score, i)
        if best is None or best[0] <= 0:
            lost.append(label)
            continue
        p = parts[best[1]]
        o = p['body']
        p['body'] = b if o is None else [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
        p['height'] = max(p['height'] or 0, h)
        p['profile'] += prof
        if rnd and h > tops.get(best[1], -1e9):
            p['top'], tops[best[1]] = rnd, h
    return lost


def text(name, d):
    """A data file's text: one part, hole or area a line, so a change shows as a small diff."""
    lines = ['{', f' "_about": {json.dumps(ABOUT[name])},']
    for i, (k, v) in enumerate(d.items()):
        end = ',' if i < len(d) - 1 else ''
        if k in ('parts', 'holes', 'zones') and v:
            lines += [f' "{k}": ['] + ['  ' + json.dumps(x, ensure_ascii=False) + (',' if j < len(v) - 1 else '') for j, x in enumerate(v)] + [f' ]{end}']
        else:
            lines.append(f' "{k}": {json.dumps(v, ensure_ascii=False)}{end}')
    return '\n'.join(lines + ['}']) + '\n'


def measure(path, step, folder):
    """Measures the board and writes the files that changed. Returns (the files written, the parts' bodies matched to nothing)."""
    import bodies
    outline, parts = pcb(path)
    found, n = bodies.bodies(step)
    lost = match(parts, found)
    os.makedirs(folder, exist_ok=True)
    wrote = []
    for name, d in (('Outline.json', outline), ('Parts.json', {'parts': parts})):
        f, s = os.path.join(folder, name), text(name, d)
        if not os.path.exists(f) or open(f).read() != s:
            open(f, 'w').write(s)
            wrote.append(name)
    print(f'{len(found)} bodies in the STEP, {n} of them different; {len(parts)} parts on the PCB')
    return wrote, lost


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != '--again']
    if len(a) != 3:
        sys.exit(__doc__)
    why = moved(a[0], a[2])
    if not why and '--again' not in sys.argv:
        print('Nothing moved: the outline, holes and parts are as measured. Not measured again.')
        sys.exit(0)
    print('Measuring: ' + ('; '.join(why) or 'asked to'))
    wrote, lost = measure(*a)
    print('wrote ' + ', '.join(wrote) if wrote else 'the data is the same')
    if lost:
        print(f"In the STEP but on no part, so not measured: {', '.join(sorted(set(lost)))}")
