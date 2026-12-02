"""A top's data file, and the files made from it.

Every top has a data file beside its cut file: CAD/Tops/<board>/Rev X/<board> Top.json for a board's top, and
CAD/Enclosures/<board>/Rev X/Top.json for an enclosure's. It holds the top as it is cut, explicitly: its outline,
each opening (a rounded rectangle, or the polygons it was cut as) with what it is for, and each hole. Its "spec" is
what a person decides and no rule gives: the openings named by hand, the acrylic kept beside the keyboard, the extra
holes (as CAD/Assembly.json's top entries held them). "approved" is the date the owner approved the top's drawing.

  derive(ctx)    the rules (tops.py: margins round tall parts, openings merged under 3 mm, notches out through the
                 edge) applied to the board's PCB and 3D model and the spec: a new shape for the data file, for review.
                 forge derive runs it; nothing else does.
  cut(ctx)       the cut file and its STL, from the data file alone. forge build runs it.

The data file's "derived" names the files its shape came from, so forge status can say when one changes; and the
rules' notes on what they did, for an agent (forge explain shows them). A drawing never shows them.
"""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

BACKGROUND = 'background-color:rgb(255,255,255)'
WHITE = 'fill="rgb(255,255,255)" stroke="rgb(0,0,0)" stroke-width="0.01" stroke-linecap="round" stroke-linejoin="round"'
ABOUT = ("A top, as it is cut. spec: what a person decides and no rule gives, as forge derive reads it. "
         "approved: the date the owner approved its drawing. The rest is the top itself, which forge derive proposes "
         "from the board's PCB and 3D model by the rules and forge build makes the cut file, STL, mock-up and drawing "
         "from: size and outline (a rounded rectangle, or its points); each opening, what it is for, its box and "
         "corner radius, and how it is cut (a rounded rectangle, the polygons it was cut as, or none when it is a "
         "notch in the outline); each hole; the parts the top covers that it shouldn't (covers, none on an approved "
         "top). derived: the files the shape came from and the rules' notes on it, for agents. Millimetres, from the "
         "top's back-left corner, seen from above.")

ABOUT_GROUP = ("The top of an enclosure that holds several boards (its Base.json, beside it, lists them), as it is cut. "
               "Each opening's refs are board|reference. The rest is as every top's data file: " + ABOUT)


def f(v):
    return f'{round(v, 3):g}'


def r3(v):
    return round(v, 3)


def pts(coords):
    return [[r3(x), r3(y)] for x, y in coords]


# ---------------------------------------------------------------------------------------------------------------------
# derive: the rules, applied

def placed(a, board, rev, spec):
    """The board as the assembly file places it, at this revision, with the top's spec from its data file."""
    import assembly
    qs = [q for b in a['builds'] for q in b['_placed']] + a['_alternatives']
    q = next((q for q in qs if q.name == board and q.rev == rev), None) or next((q for q in qs if q.name == board), None)
    if q is None:
        raise SystemExit(f'{board}: not in CAD/Assembly.json, which places every board a top is made for')
    s = {k: v for k, v in q.spec.items() if k != 'top'}
    s['top'] = spec
    s['rev'] = rev
    return assembly.Placed(a['_repo'], s)


def shape(t, enclosure):
    """The top as tops.Top would cut it: {size, outline, openings, holes}, in its own frame."""
    from shapely.affinity import translate
    from shapely.geometry import box as sbox
    from shapely.ops import unary_union
    outline, ops, holes = t.geometry()
    W, H, r = t.W, t.H, t.radius
    g = t.std['top']['enclosure_grow'] if enclosure else 0
    if enclosure:
        outline = translate(outline, g, g)
        ops = [translate(s, g, g) for s in ops]
        holes = [(x + g, y + g, d) for x, y, d in holes]
        W, H, r = W + 2 * g, H + 2 * g, r + g
    rr = sbox(r, r, W - r, H - r).buffer(r, quad_segs=64)
    notched = [s for s in ops if not outline.buffer(-0.01).contains(s)]
    if abs(rr.symmetric_difference(outline).area) < 1.0 and not notched:
        out_outline = {'radius': r3(r)}
    else:
        sh = outline.difference(unary_union(notched)) if notched else outline
        sh = t.notch_corners(sh, outline, notched)
        sh = t.held(sh, [(x + g, y + g) for x, y in t.mount])
        out_outline = {'points': pts(list(sh.exterior.coords)[:-1])}
    cuts = []
    for o, s in zip(t.openings, ops):
        if s in notched:
            cuts.append(None)
        elif not enclosure and s.equals(t.shape(o)) and (o['radius'] or 0):
            cuts.append({'rect': [r3(v) for v in o['box']], 'radius': r3(o['radius'])})
        else:
            polys = list(s.geoms) if s.geom_type == 'MultiPolygon' else [s]
            cuts.append({'pieces': [[pts(list(ring.coords)[:-1]) for ring in [p.exterior] + list(p.interiors)] for p in polys]})
    return {'W': W, 'H': H, 'g': g, 'outline': out_outline, 'cuts': cuts,
            'holes': [(r3(x), r3(y), d) for x, y, d in holes], 'nmount': len(t.mount)}


def derive(ctx):
    """forge derive: the top's data file, its shape proposed afresh by the rules from the board and its spec."""
    import assembly, tops, mockup
    from dimensioned import _parts_text
    enclosure = ctx.kind == 'enclosure-top'
    board, rev = ctx.values['board'], ctx.values['rev']
    data = ctx.data
    a = assembly.for_board(ctx.repo, board)
    q = placed(a, board, rev, data.get('spec', {}))
    rep = tops.Top(a, q, enclosure=enclosure).report()
    t = tops.Top(a, q, enclosure=enclosure)     # afresh: report() leaves each opening's polygon cut once already
    sh = shape(t, enclosure)
    values = {p['ref']: p['value'] for p in q.data['parts']}
    std = t.std['openings']
    W, H = sh['W'], sh['H']
    openings = []
    for op, cut in zip(rep['openings'], sh['cuts']):
        b = op['box']
        kinds = list(dict.fromkeys(op.get('member_kinds') or [op['kind']]))
        radius = op['radius'] if op.get('radius') is not None else \
            '/'.join(dict.fromkeys(f"{std[k]['radius']:g}" for k in kinds if 'radius' in std.get(k, {}))) or None
        e = [n for n, out in (('back', b[1] < 0), ('front', b[3] > H), ('left', b[0] < 0), ('right', b[2] > W)) if out]
        openings.append({'for': _parts_text(op['refs'], values), 'refs': op['refs'],
                         'box': [r3(v) for v in b], 'radius': radius, 'edges': e, 'cut': cut,
                         'rule': ' + '.join(kinds), 'why': op.get('why', '')})
    whys = {(r3(h['at'][0]), r3(h['at'][1])): h.get('why', '') for h in rep['holes']}
    holes = []
    for i, (x, y, d) in enumerate(sh['holes']):
        m = i < sh['nmount']
        holes.append({'at': [x, y], 'd': d, 'mount': m,
                      'for': 'the mounting holes, an M3 screw into each standoff' if m else whys.get((x, y), '')})
    # the parts the top covers that it shouldn't: none, on a top the owner approves (the mock-up marks them)
    with tempfile.TemporaryDirectory() as tmp:
        svg = os.path.join(tmp, 'top.svg')
        cut_data = {'board': board, 'rev': rev, 'part': 'enclosure top' if enclosure else 'board top',
                    'sheet': t.std['sheet'], 'material': t.std['material'], 'size': [r3(W), r3(H)],
                    'outline': sh['outline'], 'openings': openings, 'holes': holes}
        open(svg, 'w').write(cut_svg(cut_data, os.path.basename(ctx.data_path)))
        acrylic, _ = mockup.part_shape(svg, sh['g'])
        covers = [{'ref': r, 'kind': kd, 'area': [pts(list(p.exterior.coords)) for p in (list(s.geoms) if hasattr(s, 'geoms') else [s])
                                                  if p.geom_type == 'Polygon' and not p.is_empty]}
                  for kd, r, s in mockup.problems(t, acrylic)]
    rel = lambda p: os.path.relpath(p, ctx.root)
    sources = [rel(q.pcb), rel(assembly.step_path(ctx.repo, q.spec))]
    pr = assembly.placed_rev(a, q)
    if pr is not None:
        sources.append(rel(pr.pcb))
    out = {'_about': ABOUT, 'board': board, 'rev': rev, 'part': cut_data['part'],
           'spec': data.get('spec', {}), **({'approved': data['approved']} if data.get('approved') else {}),
           'sheet': t.std['sheet'], 'material': t.std['material'], 'standoff': t.std['standoff'],
           **({'grow': t.std['top']['enclosure_grow']} if enclosure else {}),
           'rot': q.rot, 'size': [r3(W), r3(H)], 'outline': sh['outline'], 'openings': openings, 'holes': holes,
           'covers': covers,
           'derived': {'from': sources + ['Tools/cad/standards.json'], 'placed_by': a['_data'],
                       'notes': list(dict.fromkeys(rep['notes']))}}
    return {ctx.data_path: dump(out)}


def derive_group(ctx):
    """forge derive: an enclosure top over several boards (groups.py), its shape proposed afresh by the rules from
    every revision of every board the enclosure's Base.json lists, each with its own top's spec."""
    import assembly, groups, mockup
    from dimensioned import _parts_text
    name = ctx.values['enclosure']
    data = ctx.data
    a = assembly.load(ctx.repo)
    spec = groups.load_spec(ctx.repo, name)
    rep = groups.GroupTop(a, spec).report()
    t = groups.GroupTop(a, spec)     # afresh: report() leaves each opening's polygon cut once already
    sh = shape(t, True)
    values = {}
    for q, _, _ in t.frame['members']:
        for p in q.data['parts']:
            values.setdefault(q.name, {}).setdefault(p['ref'], p['value'])
    std = t.std['openings']
    W, H = sh['W'], sh['H']
    openings = []
    for op, cut in zip(rep['openings'], sh['cuts']):
        b = op['box']
        kinds = list(dict.fromkeys(op.get('member_kinds') or [op['kind']]))
        radius = op['radius'] if op.get('radius') is not None else \
            '/'.join(dict.fromkeys(f"{std[k]['radius']:g}" for k in kinds if 'radius' in std.get(k, {}))) or None
        e = [n for n, out in (('back', b[1] < 0), ('front', b[3] > H), ('left', b[0] < 0), ('right', b[2] > W)) if out]
        by = {}
        for r in op['refs']:
            board, ref = r.split('|', 1)
            by.setdefault(board, []).append(ref)
        what = '; '.join(f'{board}: {_parts_text(refs, values[board])}' for board, refs in by.items())
        if len(what) > 46:      # as _parts_text keeps one board's: the drawing's column holds 46 characters
            what = what[:44].rsplit(',', 1)[0].rstrip(' …') + ' …'
        openings.append({'for': what, 'refs': op['refs'], 'box': [r3(v) for v in b], 'radius': radius, 'edges': e,
                         'cut': cut, 'rule': ' + '.join(kinds), 'why': op.get('why', '')})
    whys = {(r3(h['at'][0]), r3(h['at'][1])): h.get('why', '') for h in rep['holes']}
    holes = []
    for i, (x, y, d) in enumerate(sh['holes']):
        m = i < sh['nmount']
        holes.append({'at': [x, y], 'd': d, 'mount': m,
                      'for': 'the mounting holes, an M3 screw into each standoff' if m else whys.get((x, y), '')})
    with tempfile.TemporaryDirectory() as tmp:
        svg = os.path.join(tmp, 'top.svg')
        cut_data = {'name': name, 'boards': list(spec['boards']), 'part': 'enclosure top',
                    'sheet': t.std['sheet'], 'material': t.std['material'], 'size': [r3(W), r3(H)],
                    'outline': sh['outline'], 'openings': openings, 'holes': holes}
        open(svg, 'w').write(cut_svg(cut_data, os.path.basename(ctx.data_path)))
        acrylic, _ = mockup.part_shape(svg, sh['g'])
        covers = [{'ref': r, 'kind': kd, 'area': [pts(list(p.exterior.coords)) for p in (list(s_.geoms) if hasattr(s_, 'geoms') else [s_])
                                                  if p.geom_type == 'Polygon' and not p.is_empty]}
                  for kd, r, s_ in t.covers(acrylic)]
    rel = lambda p: os.path.relpath(p, ctx.root)
    sources = [f'CAD/Enclosures/{name}/Base.json']
    for q, _, _ in t.frame['members']:
        sources += [rel(q.pcb), rel(assembly.step_path(ctx.repo, q.spec))]
        top = f'CAD/Tops/{q.name}/Rev {q.rev}/{q.name} Top.json'
        if os.path.exists(ctx.path(top)):
            sources.append(top)
    out = {'_about': ABOUT_GROUP, 'name': name, 'boards': list(spec['boards']), 'part': 'enclosure top',
           'spec': data.get('spec', {}), **({'approved': data['approved']} if data.get('approved') else {}),
           'sheet': t.std['sheet'], 'material': t.std['material'], 'standoff': t.std['standoff'],
           'grow': t.std['top']['enclosure_grow'], 'rot': 0, 'size': [r3(W), r3(H)], 'outline': sh['outline'],
           'openings': openings, 'holes': holes, 'covers': covers,
           'derived': {'from': sources + ['Tools/cad/standards.json'], 'placed_by': 'CAD/Assembly.json',
                       'notes': list(dict.fromkeys(rep['notes']))}}
    return {ctx.data_path: dump(out)}


def dump(d):
    """The data file's text: one key a line at the top, the long lists packed, so a change shows as a small diff."""
    lines = ['{']
    items = list(d.items())
    for i, (k, v) in enumerate(items):
        end = ',' if i < len(items) - 1 else ''
        if k in ('openings', 'holes', 'covers') and v:
            lines.append(f' {json.dumps(k)}: [')
            for j, x in enumerate(v):
                lines.append('  ' + json.dumps(x, ensure_ascii=False) + (',' if j < len(v) - 1 else ''))
            lines.append(f' ]{end}')
        elif k in ('spec', 'derived') and isinstance(v, dict) and v:
            lines.append(f' {json.dumps(k)}: ' + json.dumps(v, ensure_ascii=False, indent=1).replace('\n', '\n ') + end)
        else:
            lines.append(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}{end}')
    return '\n'.join(lines + ['}']) + '\n'


# ---------------------------------------------------------------------------------------------------------------------
# make: the files, from the data file alone

def cut_svg(d, data_name):
    W, H = d['size']
    o = d['outline']
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           f'<!-- Made by Tools/forge from {data_name}, beside it. Edit that, not this file. -->',
           (f'<!-- The {d["name"]} enclosure\'s top, over {", ".join(d["boards"])}, seen from above, as the boards sit in it. {d["sheet"]:g} mm {d["material"]}. -->'
            if 'boards' in d else
            f'<!-- {d["board"]} Rev {d["rev"]}: its enclosure\'s top, seen from above, as the board sits in it. {d["sheet"]:g} mm {d["material"]}. -->'
            if d['part'] == 'enclosure top' else
            f'<!-- {d["board"]} Rev {d["rev"]}: its top, as the board sits on the plate, seen from above. {d["sheet"]:g} mm {d["material"]}. -->'),
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(W)}mm" height="{f(H)}mm" viewBox="0 0 {f(W)} {f(H)}" version="1.1" style="{BACKGROUND}">']
    if 'radius' in o:
        r = o['radius']
        p = (f'M{f(r)},0 L{f(W - r)},0 A{f(r)},{f(r)} 0 0,1 {f(W)},{f(r)} L{f(W)},{f(H - r)} A{f(r)},{f(r)} 0 0,1 {f(W - r)},{f(H)} '
             f'L{f(r)},{f(H)} A{f(r)},{f(r)} 0 0,1 0,{f(H - r)} L0,{f(r)} A{f(r)},{f(r)} 0 0,1 {f(r)},0z')
    else:
        p = 'M' + ' L'.join(f'{f(x)},{f(y)}' for x, y in o['points']) + 'z'
    out.append(f'<path d="{p}" fill="rgb(0,0,0)" stroke-linecap="round" stroke-linejoin="round" />')
    for op in d['openings']:
        c = op['cut']
        if c is None:
            continue
        if 'rect' in c:
            (x0, y0, x1, y1), rad = c['rect'], c['radius']
            p = (f'M{f(x0 + rad)},{f(y0)} L{f(x1 - rad)},{f(y0)} A{f(rad)},{f(rad)} 0 0,1 {f(x1)},{f(y0 + rad)} L{f(x1)},{f(y1 - rad)} '
                 f'A{f(rad)},{f(rad)} 0 0,1 {f(x1 - rad)},{f(y1)} L{f(x0 + rad)},{f(y1)} A{f(rad)},{f(rad)} 0 0,1 {f(x0)},{f(y1 - rad)} '
                 f'L{f(x0)},{f(y0 + rad)} A{f(rad)},{f(rad)} 0 0,1 {f(x0 + rad)},{f(y0)}z')
            out.append(f'<path d="{p}" {WHITE} />')
        else:
            for piece in c['pieces']:
                p = ' '.join('M' + ' L'.join(f'{f(x)},{f(y)}' for x, y in ring) + 'z' for ring in piece)
                out.append(f'<path d="{p}" {WHITE} />')
    for h in d['holes']:
        (x, y), rr = h['at'], h['d'] / 2
        out.append(f'<path d="M{f(x - rr)},{f(y)} a{f(rr)},{f(rr)} 0 1,1 {f(2 * rr)},0 a{f(rr)},{f(rr)} 0 1,1 {f(-2 * rr)},0z" {WHITE} />')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def cut_path(ctx):
    d = os.path.dirname(ctx.data_path)
    return os.path.join(d, os.path.basename(ctx.data_path)[:-len('.json')] + '.svg')


def cut(ctx):
    """forge build: the cut file and its STL, from the data file."""
    import solid
    svg = cut_svg(ctx.data, os.path.basename(ctx.data_path))
    p = cut_path(ctx)
    return {p: svg, p[:-len('.svg')] + '.stl': solid.stl(svg, os.path.basename(p))}
