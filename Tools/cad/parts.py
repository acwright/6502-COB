"""forge's make functions for the plate, the keyswitch jigs, the enclosure bases, the cart shell, its
label's symbols and the keycap sheets.
Each returns {path in the repository: content} for its target, from its own data file and the boards' PCBs; forge
writes only what differs. A drawing's status is the "approved" date in the part's own data file.

  plate(ctx)     CAD/Assembly.json, or a plate's own CAD/Parts/<Plate>/<Plate>.json: its cut file and STL, the mounting
                 drawing and the plate's drawing
  jig(ctx)       CAD/Parts/<Jig>/<Jig>.json: the jig's plan and STL, and its drawing
  base(ctx)      CAD/Enclosures/<board>/Base.json: each revision's drawing, and its Base.stl once that's approved
  group_base(ctx)  CAD/Enclosures/<name>/Base.json for an enclosure of several boards (groups.py): its drawing, and
                 its Base.stl once that's approved
  shell(ctx)     CAD/Parts/<Shell>/<Shell>.json: the cart shell's drawing, its label's template, and its two
                 halves' STLs once the drawing is approved
  symbols(ctx)   CAD/Parts/<Shell>/Symbols/Symbols.json: the cartridge label's symbols, an SVG each
  keycaps(ctx)   CAD/Parts/Keycaps/Keycaps.json: each sheet, SVG and PDF
"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def png(svg):
    from dimensioned import png_bytes
    return png_bytes(svg)


def pdf(svg):
    """A sheet's PDF, the same bytes each time: cairo dates it from SOURCE_DATE_EPOCH."""
    return subprocess.run(['rsvg-convert', '-f', 'pdf'], input=svg.encode(), capture_output=True, check=True,
                          env={**os.environ, 'SOURCE_DATE_EPOCH': '0'}).stdout


def plate(ctx):
    import assembly, plate as P, drawing, dimensioned, solid
    a = assembly.load(ctx.repo, ctx.data_path)
    n = a['_plate']
    cut = P.svg(a)
    mount = drawing.svg(a)
    dim = dimensioned.plate_svg(a)
    return {f'CAD/Parts/{n}/{n}.svg': cut, f'CAD/Parts/{n}/{n}.stl': solid.stl(cut, f'{n}.svg'),
            f'CAD/Drawings/{n} Mounting Drawing.svg': mount, f'CAD/Drawings/{n} Mounting Drawing.png': png(mount),
            f'CAD/Drawings/{n} Drawing.svg': dim, f'CAD/Drawings/{n} Drawing.png': png(dim)}


def jig(ctx):
    import assembly, jigs, dimensioned, solid
    name, spec = ctx.values['jig'], ctx.data
    g = jigs.geometry(ctx.repo, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    cut = jigs.svg(ctx.repo, name, spec)
    dr = dimensioned.jig_svg(assembly.load(ctx.repo), name, spec, g)
    return {f'CAD/Parts/{name}/{name}.svg': cut, f'CAD/Parts/{name}/{name}.stl': solid.stl(cut, f'{name}.svg'),
            f'CAD/Drawings/{name} Drawing.svg': dr, f'CAD/Drawings/{name} Drawing.png': png(dr)}


def base(ctx):
    import assembly, bases, dimensioned
    board, spec = ctx.values['board'], ctx.data
    g = bases.geometry(ctx.repo, board, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    a = assembly.load(ctx.repo)
    out = {}
    approved = spec.get('approved', {})
    stl = bases.stl_bytes(ctx.repo, board, spec) if approved else None
    for rev in spec['revs']:
        dr = dimensioned.base_svg(a, board, rev, spec, g)
        rel = f'CAD/Drawings/{board}/Rev {rev}/{board} Enclosure Base Drawing'
        out[rel + '.svg'], out[rel + '.png'] = dr, png(dr)
        if approved.get(rev):    # the part is made from its drawing only once the drawing is approved
            out[f'CAD/Enclosures/{board}/Rev {rev}/Base.stl'] = stl
    return out


def group_base(ctx):
    import assembly, groups, dimensioned
    name, spec = ctx.values['enclosure'], ctx.data
    a = assembly.load(ctx.repo)
    g = groups.base_geometry(a, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    dr = dimensioned.base_svg(a, name, None, spec, g)
    rel = f'CAD/Drawings/{name}/{name} Enclosure Base Drawing'
    out = {rel + '.svg': dr, rel + '.png': png(dr)}
    if spec.get('approved'):    # the part is made from its drawing only once the drawing is approved
        out[f'CAD/Enclosures/{name}/Base.stl'] = groups.stl_bytes(a, spec)
    return out


def shell(ctx):
    import shells
    name, spec = ctx.values['part'], ctx.data
    g = shells.geometry(ctx.repo, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    solids = shells.solids(g)
    dr = shells.drawing(ctx.repo, g, solids)
    out = {f'CAD/Drawings/{name} Drawing.svg': dr, f'CAD/Drawings/{name} Drawing.png': png(dr)}
    label = shells.label_svg(g, ctx.repo)
    rel = f'CAD/Parts/{name}/Cart Label Template'
    out[rel + '.svg'], out[rel + '.pdf'] = label, pdf(label)
    if spec.get('approved'):    # the halves are made from their drawing only once the drawing is approved
        for half, part in solids.items():
            out[f'CAD/Parts/{name}/{name} {half}.stl'] = shells.print_stl(part, half, name)
    return out


def symbols(ctx):
    import symbols as SY
    bad = SY.check(ctx.data)
    if bad:
        raise SystemExit('\n'.join(bad))
    return {f"CAD/Parts/{ctx.values['part']}/Symbols/{n}": s for n, s in SY.files(ctx.data).items()}


def keycaps(ctx):
    import keycaps as KC
    out = {}
    for sh in KC.sheets(ctx.repo):
        s = KC.svg(ctx.repo, sh)
        rel = f"CAD/Parts/Keycaps/{sh['name']} Keycaps"
        out[rel + '.svg'], out[rel + '.pdf'] = s, pdf(s)
    return out
