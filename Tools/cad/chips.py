#!/usr/bin/env python3
"""Put each socketed chip into its socket, in a board's 3D models:

  chips.py REPO "Board" REV           add the chip to every socket that has none, and report
  chips.py REPO "Board" REV --dry     report only
  chips.py REPO "Board" REV --remove  take every chip this added back out

KiCad's DIP sockets and ZIF sockets are drawn empty. This adds a second 3D model to each socket's footprint: the chip
that goes in it, by the one rule in chips.json (the socket's size gives the chip's, seated on the socket's top). A
footprint may hold several models, each with its own offset, so the chip moves with its socket and every render, the
STEP and the measured data get it. A socket whose Value names a module (chips.json "modules") is left empty: the
module's own model is made separately.

Only the footprints' model lists change, as text, so the production files, the BOM and the drawings don't; this may be
run on a made revision too. Running it twice changes nothing. Then forge measure "Board/Rev", forge make and forge check
for that board."""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import repo_dir

RULES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chips.json')))
DIP = re.compile(r'^Package_DIP:DIP-(\d+)_W([\d.]+)mm_Socket(?:_LongPads)?$')


def block_end(t, i):
    d = 0; j = i
    while True:
        c = t[j]
        if c == '"':
            j += 1
            while t[j] != '"': j += 2 if t[j] == '\\' else 1
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return j + 1
        j += 1


def footprints(t):
    for m in re.finditer(r'\n\t\(footprint "([^"]+)"', t):
        s = m.start() + 1
        yield m.group(1), s, block_end(t, s)


def models(b):
    """[(path, start, end)] of each model block in one footprint's text, from the tabs that indent it."""
    out = []
    for m in re.finditer(r'\n\t\t\(model "([^"]+)"', b):
        s = m.start() + 1
        out.append((m.group(1), s, block_end(b, s)))
    return out


def chip_for(fpid, value, paths):
    """(chip model, seat) for a socket, or (None, why) for a footprint that gets none."""
    if any(w.lower() in value.lower() for w in RULES['modules']['words']):
        return None, 'a module, left for its own model'
    m = DIP.match(fpid)
    if m:
        return RULES['dip']['chip'].replace('{pins}', m.group(1)).replace('{width}', m.group(2)), RULES['dip']['seat']
    for p in paths:
        z = RULES['zif'].get(p.rsplit('/', 1)[-1])
        if z: return z['chip'], z['seat']
    return None, None


def block(path, seat):
    return (f'\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz 0 0 {seat:g})\n\t\t\t)\n\t\t\t(scale\n\t\t\t\t(xyz 1 1 1)\n'
            f'\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t)')


def chips(text, remove=False):
    """The PCB's text with its chips added (or removed), and what was done to each footprint."""
    out, done, at = [], [], 0
    for fpid, s, e in footprints(text):
        b = text[s:e]
        ref = re.search(r'\(property "Reference" "([^"]*)"', b).group(1)
        value = re.search(r'\(property "Value" "([^"]*)"', b).group(1)
        ms = models(b)
        chip, seat = chip_for(fpid, value, [p for p, _, _ in ms])
        if chip is None:
            if seat: done.append((ref, value, 'skipped: ' + seat))
            continue
        have = [(p, ms_, me) for p, ms_, me in ms if p == chip]
        if remove:
            if not have: continue
            nb = b
            for p, ms_, me in reversed(have):
                nb = nb[:ms_ - 1] + nb[me:]          # with the newline before it
            done.append((ref, value, 'chip removed'))
        else:
            want = block(chip, seat)
            if have:
                p, ms_, me = have[0]
                if b[ms_:me] == want: continue
                nb = b[:ms_] + want + b[me:]
                done.append((ref, value, f'chip moved to {seat:g} mm'))
            else:
                end = ms[-1][2] if ms else b.rindex('\n\t)')
                nb = b[:end] + '\n' + want + b[end:]
                done.append((ref, value, f'{chip.rsplit("/", 1)[-1][:-5]} at {seat:g} mm'))
        out.append(text[at:s]); out.append(nb); at = e
    out.append(text[at:])
    return ''.join(out), done


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 3: raise SystemExit(__doc__)
    repo, board, rev = args
    pcb = f'{repo_dir(repo)}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'
    text = open(pcb).read()
    new, done = chips(text, remove='--remove' in sys.argv)
    for ref, value, what in sorted(done, key=lambda d: (re.sub(r'\d+', '', d[0]), int(re.sub(r'\D', '', d[0]) or 0))):
        print(f'  {ref:5} {value:20} {what}')
    changed = sum(1 for d in done if not d[2].startswith('skipped'))
    if new == text:
        print(f'{repo} {board} {rev}: nothing to change'); return
    if '--dry' in sys.argv:
        print(f'{repo} {board} {rev}: {changed} to change (--dry: nothing written)'); return
    open(pcb, 'w').write(new)
    print(f'{repo} {board} {rev}: {changed} changed. Then forge measure "{board}/{rev}", forge make and forge check')


if __name__ == '__main__':
    main()
