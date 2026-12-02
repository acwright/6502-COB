"""The cartridge label's symbols: tiles that say what hardware a program on a cartridge expects, from
CAD/Parts/<Shell>/Symbols/Symbols.json.

  files(spec)     {file name: SVG text}: each symbol in each of its styles, each BIOS release's, and the joined pairs
  tile(...)       one tile, or two joined, as an SVG group
  check(spec)     the faults: an icon that isn't drawn here, a joined name that isn't a symbol, a strip too low

Solid is needed, outline is used if fitted, and joined, two tiles in one with a slash, is either one. Each file is at
full size. Its words are Bebas Neue's own outlines, so no font is needed to open or print one. The icons are drawn on
a 7.2 mm tile and scaled to the data's.
"""
from keycaps import text

INK, PAPER = '#16202c', '#ffffff'
W = 7.2             # the tile the icons are drawn on
EDGE, R = 0.3, 0.9  # the outline's width and the corners
BIG, WORD = 2.9, 1.65   # cap heights


def _icon(name, c):
    s = f'fill="none" stroke="{c}" stroke-width="0.42" stroke-linecap="round" stroke-linejoin="round"'
    f = f'fill="{c}"'
    screen = f'<rect x="1.7" y="1" width="3.8" height="2.7" rx="0.35" {s}/><path d="M2.7 4.3h1.8" {s}/>'
    return {
        'screen': screen,
        'screen drawn on': screen + f'<path d="M2.6 2.9l0.9-1 0.6 0.6 0.6-0.7" {s}/>',
        'clock': f'<circle cx="3.6" cy="2.6" r="1.75" {s}/><path d="M3.6 1.5v1.1l0.8 0.5" {s}/>',
        'card': f'<path d="M2 0.9h3.2v3.4H2z" {s}/><path d="M2.6 3.6h2" {s}/><path d="M2.8 1.6v0.7M3.6 1.6v0.7M4.4 1.6v0.7" {s}/>',
        'serial port': f'<path d="M1.3 1.2h4.6l-0.6 2.7H1.9z" {s}/>' + ''.join(
            f'<circle cx="{x}" cy="{y}" r="0.24" {f}/>' for y, xs in ((2.1, (2.2, 2.9, 3.6, 4.3, 5.0)), (3.05, (2.55, 3.25, 3.95, 4.65))) for x in xs),
        'speaker': f'<path d="M1.6 1.9h0.9l1.1-0.9v3.2l-1.1-0.9h-0.9z" {f}/><path d="M4.4 1.8q0.6 0.8 0 1.6M5.2 1.2q1.1 1.4 0 2.8" {s}/>',
        'joystick': f'<circle cx="3.6" cy="1.25" r="0.75" {f}/><path d="M3.6 1.9v1.5" {s}/><path d="M1.9 4.3v-0.9h3.4v0.9z" {s}/>',
        'key': f'<rect x="1.8" y="0.8" width="3.6" height="3.5" rx="0.5" {s}/><rect x="2.4" y="1.1" width="2.4" height="2.2" rx="0.35" {s}/>',
        'chip': f'<rect x="2" y="1.5" width="3.2" height="2.1" {s}/><path d="M2.6 1.4V0.8M3.6 1.4V0.8M4.6 1.4V0.8M2.6 3.7v0.6M3.6 3.7v0.6M4.6 3.7v0.6" {s}/>',
    }.get(name)


def tile(symbols, style):
    """One symbol, or several joined, on the 7.2 mm tile, from its top-left corner."""
    fg, bg = (PAPER, INK) if style == 'solid' else (INK, PAPER)
    w = W * len(symbols)
    o = [f'<rect x="{EDGE / 2:g}" y="{EDGE / 2:g}" width="{w - EDGE:g}" height="{W - EDGE:g}" rx="{R:g}" fill="{bg}" stroke="{INK}" stroke-width="{EDGE:g}"/>']
    for i, s in enumerate(symbols):
        body = text(s['big'], BIG, W / 2, 4.25, fg, W - 1.6) if 'big' in s else _icon(s['icon'], fg)
        o.append(f'<g transform="translate({i * W:g} 0)">{body}{text(s.get("word", s["name"]), WORD, W / 2, 6.55, fg, W - 1.6)}</g>')
        if i:
            o.append(f'<path d="M{i * W + 0.45:g} 1.2L{i * W - 0.45:g} 6" stroke="{fg}" stroke-width="0.3"/>')
    return '<g>' + ''.join(o) + '</g>'


def check(spec):
    names = [s['name'] for s in spec['symbols']]
    bad = [f"{s['name']} has no icon drawn in cad/symbols.py and no big text" for s in spec['symbols']
           if 'big' not in s and _icon(s.get('icon'), INK) is None]
    bad += [f"{' and '.join(j['names'])} are joined, but {n} isn't a symbol" for j in spec['joined'] for n in j['names'] if n not in names]
    if spec['strip'] < spec['tile'] + 2:
        bad.append(f"the strip, {spec['strip']:g}, leaves under 1 above and below the {spec['tile']:g} tiles")
    return bad


def files(spec):
    by = {s['name']: s for s in spec['symbols']}
    todo = [([s], s['name'], s['means'], s['styles']) for s in spec['symbols']]
    todo += [([{'name': f'BIOS {v}', 'big': v, 'word': 'BIOS'}], f'BIOS {v}', f'BIOS {v} or a later {v[0]}.x', ['solid']) for v in spec['bios']]
    todo += [([by[n] for n in j['names']], ' or '.join(j['names']), ' or '.join(by[n]['means'] for n in j['names']), j['styles']) for j in spec['joined']]
    out, h = {}, spec['tile']
    for ss, name, means, styles in todo:
        for st in styles:
            fn = name + ('' if st == 'solid' else ' outline') + '.svg'
            title = means + ('' if st == 'solid' else ' (used if fitted)')
            out[fn] = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{h * len(ss):g}mm" height="{h:g}mm" viewBox="0 0 {W * len(ss):g} {W:g}">'
                       f'<!-- Made by Tools/forge from Symbols.json. Edit that, not this file. --><title>{title}</title>'
                       f'{tile(ss, st)}</svg>\n')
    return out
