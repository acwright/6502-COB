#!/usr/bin/env python3
"""The production files' settings, and a check that they were made with them.

  production.py [--all] --sync    write options.json, byte for byte, as fabrication-toolkit-options.json in every
                                  revision's folder (the file the Fabrication Toolkit's window reads); and in every
                                  revision not yet made, give each part whose footprint rotations.json names the
                                  plugin's FT Rotation Offset field with that row's value, in the schematic symbol and
                                  the PCB footprint both, and take any rotation offset field off every other part
  production.py --pin VERSION     record the installed plugin's files in plugin.json, after reviewing an update
  production.py [--all] --check   exit 1 if: any revision's options file differs from options.json; the plugin's files
                                  differ from plugin.json; a part of a revision not yet made has a rotation offset field
                                  other than what rotations.json gives it (in the schematic or the PCB), or a position or
                                  layer override field; or a revision not yet made has a positions.csv whose parts or
                                  rotations aren't what the plugin gives with options.json, recomputed here from the PCB,
                                  the plugin's transformations.csv and each part's offset field

The recomputation follows the plugin's own rules (process.py, generate_tables): a part is placed unless it is marked
exclude_from_pos_files or DNP, or its designator contains '**'; its rotation is the footprint's, mirrored on the bottom
(180 - r), plus the first row of transformations.csv whose pattern matches the footprint's name (or, failing that, its
library's), plus the part's rotation offset field (the first of FT Rotation Offset, Rotation Offset and RotOffset that
it has), modulo 360. The offset field is how rotations.json corrects the table (owner, 2026-11-28): the window and
toolkit.py both read it from the PCB, so both give the same file. Made and ordered revisions keep the files JLCPCB
received: --sync gives their parts no field and --check doesn't compare them. Read-only except for --sync."""
import os, sys, re, csv, json, glob, hashlib, uuid
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(H)); sys.path.insert(0, os.path.join(os.path.dirname(H), 'bom'))
from common import K, SCOPE
from apply import block, props, edit, sch_new, footprints as spans   # the text edits apply.py writes catalogue fields with
STD = open(os.path.join(H, 'options.json'), 'rb').read()
PIN = json.load(open(os.path.join(H, 'plugin.json')))
PLUGIN = os.path.expanduser(PIN['folder'])
NAME = 'fabrication-toolkit-options.json'
ROT = json.load(open(os.path.join(H, 'rotations.json')))
# The plugin's names for a part's rotation offset, in the order it looks for them (process.py,
# _get_rotation_offset_from_footprint): it takes the first one the footprint has, even an empty one.
ROT_FIELDS = ('FT Rotation Offset', 'Rotation Offset', 'RotOffset')
FIELD = ROT['field']
assert FIELD == ROT_FIELDS[0], 'rotations.json must name the field the plugin reads first'
# Its position offset and layer override: no board uses them, and the check doesn't model them.
OTHER_FIELDS = ('FT Position Offset', 'Position Offset', 'PosOffset', 'FT Layer Override', 'Layer Override', 'LayerOverride')

def revisions():
    for r in SCOPE:
        for d in sorted(glob.glob(f'{K}AC6502-{r}/Hardware/*/Rev *')):
            if os.path.isdir(d):
                yield r, d.split('/')[-2], d.split('/')[-1][4:], d


def status(repo, board, rev):
    o = json.load(open(f'{K}AC6502-{repo}/Tools/data/orders.json'))
    k = f'{repo}|{board}|{rev}'
    # made_unchecked: made, but JLCPCB's copy of the order couldn't be compared; never regenerated either
    return 'made' if k in o['made'] or k in o.get('made_unchecked', {}) else 'ordered' if k in o['ordered'] else 'drawn'


def table():
    rows = list(csv.reader(open(os.path.join(PLUGIN, 'transformations.csv'), newline='')))
    return [(r[0], float(r[1] or 0)) for r in rows[1:] if r]


def footprints(text):
    """(reference, library nickname, footprint name, layer, rotation, attrs, value, fields) for each footprint."""
    out = []
    for m in re.finditer(r'\n\t\(footprint "([^"]*)"', text):
        i = m.start() + 1; d = 0; k = i; q = False
        while k < len(text):
            c = text[k]
            if q:
                if c == '\\': k += 1
                elif c == '"': q = False
            elif c == '"': q = True
            elif c == '(': d += 1
            elif c == ')':
                d -= 1
                if d == 0: break
            k += 1
        b = text[i:k + 1]
        lib = m.group(1); nick, _, name = lib.rpartition(':')
        layer = re.search(r'^\t\t\(layer "([^"]+)"\)', b, re.M).group(1)
        at = re.search(r'^\t\t\(at [-\d.]+ [-\d.]+(?: ([-\d.]+))?\)', b, re.M)
        rot = float(at.group(1) or 0)
        attr = re.search(r'^\t\t\(attr ([^)]*)\)', b, re.M)
        fields = dict(re.findall(r'^\t\t\(property "([^"]*)" "([^"]*)"', b, re.M))
        out.append((fields.get('Reference', '?'), nick, name, layer, rot, (attr.group(1).split() if attr else []),
                    fields.get('Value', ''), fields))
    return out


def extra(name):
    """The FT Rotation Offset that rotations.json gives a footprint of this name (without its library), or None."""
    v = next((r['rotation'] for r in ROT['rows'] if re.search(r['footprint'], name)), None)
    return None if v is None else f'{v:g}'


def field_faults(ref, name, fields, where):
    """What is wrong with one part's offset fields, in the schematic or the PCB (where), against rotations.json."""
    want, out = extra(name), []
    for f in ROT_FIELDS:
        if f not in fields: continue
        if want is None:
            out.append(f'{ref} ({name}): {f} "{fields[f]}" in the {where}, which rotations.json does not call for '
                       '(run production.py --sync)')
        elif f != FIELD:
            out.append(f'{ref} ({name}): {f} in the {where}; the offset goes in {FIELD} (run production.py --sync)')
    if want is not None and fields.get(FIELD) != want:
        have = f'{FIELD} "{fields[FIELD]}"' if FIELD in fields else f'no {FIELD}'
        out.append(f'{ref} ({name}): {have} in the {where}, rotations.json gives "{want}" (run production.py --sync)')
    out += [f'{ref}: {f} in the {where}, which this check does not model' for f in OTHER_FIELDS if f in fields]
    return out


def manual(fields):
    """The rotation offset the plugin reads from a part's fields: the first of ROT_FIELDS it has, '' being 0."""
    v = next((fields[f] for f in ROT_FIELDS if f in fields), '')
    return float(v) if v.strip() else 0.0


def expected(text, tab):
    """{DESIGNATOR: (rotation, layer)} as the plugin would write positions.csv with AUTO TRANSLATE on; and problems."""
    exp, probs = {}, []
    for ref, nick, name, layer, rot, attrs, value, fields in footprints(text):
        probs += field_faults(ref, name, fields, 'PCB')
        dnp = 'dnp' in attrs or value.upper() == 'DNP' or 'dnp' in fields
        # the plugin leaves out exclude_from_pos_files and DNP parts, and writes no row for a designator with '**'
        # in it (a logo's G***, a graphic's REF**)
        if 'exclude_from_pos_files' in attrs or dnp or '**' in ref:
            continue
        side = 'bottom' if layer == 'B.Cu' else 'top'
        r = 180.0 - rot if side == 'bottom' else rot
        add = next((v for p, v in tab if re.search(p, name)), None)
        if add is None and nick:
            add = next((v for p, v in tab if re.search(p, nick)), 0.0)
        try: off = manual(fields)
        except ValueError:
            probs.append(f'{ref}: its rotation offset is not a number, so the plugin stops'); off = 0.0
        # the table's row is added after the bottom side's mirror, and the part's offset after that (generate_tables)
        exp[ref.upper()] = ((r + (add or 0.0) + off) % 360.0, side)
    return exp, probs


def symbols(text):
    """(start, end, reference, footprint name, fields) for each placed symbol of a schematic, as apply.py finds them."""
    out = []
    for m in re.finditer(r'\n\t\(symbol\n\t\t(?:\(lib_name "[^"]*"\)\n\t\t)?\(lib_id', text):
        s, e = m.start(), block(text, m.start() + 1); b = text[s:e]
        P = {n: v for n, v, _, _ in props(b, '\t\t')}; rr = re.findall(r'\(reference "([^"]+)"', b)
        ref = rr[0] if rr else P.get('Reference', '')
        if not ref.startswith('#'): out.append((s, e, ref, P.get('Footprint', '').rpartition(':')[2], P))
    return out


def schematics(d):
    return sorted(glob.glob(os.path.join(d, '*.kicad_sch')))


def set_fields(b, ref, name, new):
    """One symbol's or footprint's text, with its rotation offset fields as rotations.json gives them."""
    want = extra(name); P = {n for n, _, _, _ in props(b, '\t\t')}
    drop = {f for f in ROT_FIELDS if f in P and not (want is not None and f == FIELD)}
    return edit(b, '\t\t', {FIELD: want} if want is not None else {}, drop, new) if (want is not None or drop) else b


def offsets(repo, board, rev, d):
    """Writes the rotation offset fields of one revision not yet made, in its schematics and PCB; lists what changed."""
    out = []
    for sf in schematics(d):
        t = open(sf, encoding='utf-8', newline='').read(); o = t
        for s, e, ref, name, P in reversed(symbols(t)):
            at = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)', t[s:e])
            nb = set_fields(t[s:e], ref, name, sch_new(at.group(1), at.group(2)))
            if nb != t[s:e]: t = t[:s] + nb + t[e:]; out.append(f'{ref} in {os.path.basename(sf)}')
        if t != o: open(sf, 'w', encoding='utf-8', newline='').write(t)
    pf = os.path.join(d, f'{board}.kicad_pcb'); t = open(pf, encoding='utf-8', newline='').read(); o = t
    for s, e in reversed(spans(t)):
        b = t[s:e]; name = re.match(r'\n\t\(footprint "([^"]*)"', b).group(1).rpartition(':')[2]
        ref = (re.search(r'\(property "Reference" "([^"]*)"', b) or [None, ''])[1]
        lay = re.search(r'\n\t\t\(layer "([FB])\.Cu"\)', b); fab = (lay.group(1) if lay else 'F') + '.Fab'
        at = re.search(r'\n\t\t\(at [-\d.]+ [-\d.]+(?: ([-\d.]+))?\)', b); ang = (at.group(1) if at else None) or '0'
        def new(n, v, key=f'{repo}|{board}|{rev}|{ref}', fab=fab, ang=ang):
            # hidden, on the Fab layer, as apply.py writes the supplier fields: no silk or fab layer prints it
            u = uuid.uuid5(uuid.NAMESPACE_URL, 'ac6502-production/' + key + '/' + n)
            return (f'\n\t\t(property "{n}" "{v}"\n\t\t\t(at 0 0 {ang})\n\t\t\t(unlocked yes)\n\t\t\t(layer "{fab}")'
                    f'\n\t\t\t(hide yes)\n\t\t\t(uuid "{u}")\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)'
                    f'\n\t\t\t\t\t(thickness 0.15)\n\t\t\t\t)\n\t\t\t)\n\t\t)')
        nb = set_fields(b, ref, name, new)
        if nb != b: t = t[:s] + nb + t[e:]; out.append(f'{ref} in the PCB')
    if t != o: open(pf, 'w', encoding='utf-8', newline='').write(t)
    return out


def sync():
    n = m = 0
    for repo, board, rev, d in revisions():
        p = os.path.join(d, NAME)
        if not os.path.exists(p) or open(p, 'rb').read() != STD:
            open(p, 'wb').write(STD); n += 1; print(f'{repo} {board} {rev}: {NAME} written')
        if status(repo, board, rev) != 'drawn': continue
        for x in offsets(repo, board, rev, d): m += 1; print(f'{repo} {board} {rev}: {x}: rotation offset fields set')
    print(f'{n} options files written, {m} parts\' offset fields set')


def check():
    bad = []
    for f, h in PIN['sha256'].items():
        p = os.path.join(PLUGIN, f)
        if not os.path.exists(p) or hashlib.sha256(open(p, 'rb').read()).hexdigest() != h:
            bad.append(f'plugin file {f} differs from plugin.json (see README.md, "Updating the plugin")')
    tab = table()
    n = 0
    for repo, board, rev, d in revisions():
        p = os.path.join(d, NAME)
        if not os.path.exists(p): bad.append(f'{repo} {board} {rev}: no {NAME} (run production.py --sync)')
        elif open(p, 'rb').read() != STD: bad.append(f'{repo} {board} {rev}: {NAME} differs from Tools/production/options.json')
        if status(repo, board, rev) != 'drawn': continue
        for sf in schematics(d):
            for s, e, ref, name, P in symbols(open(sf, encoding='utf-8').read()):
                bad += [f'{repo} {board} {rev}: {x}' for x in field_faults(ref, name, P, 'schematic')]
        exp, probs = expected(open(os.path.join(d, f'{board}.kicad_pcb'), encoding='utf-8').read(), tab)
        bad += [f'{repo} {board} {rev}: {x}' for x in probs]
        pos = f'{K}AC6502-{repo}/Production/{board}/Rev {rev}/positions.csv'
        if not os.path.exists(pos): continue
        got = {row[0].upper(): (float(row[3]) % 360.0, row[4]) for row in list(csv.reader(open(pos, encoding='utf-8-sig')))[1:] if row}
        for ref in sorted(set(exp) | set(got)):
            if ref not in got: bad.append(f'{repo} {board} {rev}: {ref} missing from positions.csv')
            elif ref not in exp: bad.append(f'{repo} {board} {rev}: {ref} in positions.csv but not placed by the PCB')
            elif abs((got[ref][0] - exp[ref][0] + 180) % 360 - 180) > 0.01 or got[ref][1] != exp[ref][1]:
                bad.append(f'{repo} {board} {rev}: {ref} at {got[ref][0]:g}° {got[ref][1]}, '
                           f'the plugin gives {exp[ref][0]:g}° {exp[ref][1]} (regenerate with Tools/forge/forge make)')
        n += 1
    for b in bad: print(b)
    print(f'production check: {n} placement files, {len(bad)} faults')
    return not bad


def pin(version):
    """Record the installed plugin as the reviewed one (README.md, "Updating the plugin")."""
    files = {f: hashlib.sha256(open(os.path.join(PLUGIN, f), 'rb').read()).hexdigest()
             for f in sorted(os.listdir(PLUGIN)) if f.endswith(('.py', '.csv'))}
    PIN.update(version=version, sha256=files)
    open(os.path.join(H, 'plugin.json'), 'w').write(json.dumps(PIN, indent=1) + '\n')
    print(f'plugin.json: version {version}, {len(files)} files')


if __name__ == '__main__':
    if '--pin' in sys.argv: pin(sys.argv[sys.argv.index('--pin') + 1])
    elif '--sync' in sys.argv: sync()
    elif '--check' in sys.argv: sys.exit(0 if check() else 1)
    else: print(__doc__)
