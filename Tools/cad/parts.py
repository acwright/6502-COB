"""forge's make functions for the plates, the keyswitch jigs, the enclosure bases, the cart shell, its label's symbols and
the keycap sheets: one function an output, so changing a drawing never remakes an STL.
Each returns {path in the repository: content} for its target, from its own data file and its boards' measured data
(CAD/Boards/); forge writes only what differs. A drawing's status is the "approved" date in the part's own data file, and
a printed part's STL is made only once its drawing is approved.

  plate_cut, plate_stl, plate_mounting, plate_drawing    CAD/Parts/<Plate>/<Plate>.json
  jig_cut, jig_stl, jig_drawing                          CAD/Parts/<Jig>/<Jig>.json
  base_drawing, base_stl                                 CAD/Enclosures/<board>/Base.json
  group_base_drawing, group_base_stl                     CAD/Enclosures/<name>/Base.json, for several boards (groups.py)
  shell_drawing, shell_label, shell_stl                  CAD/Parts/<Shell>/<Shell>.json
  symbols                                                CAD/Parts/<Shell>/Symbols/Symbols.json
  keycaps                                                CAD/Parts/Keycaps/Keycaps.json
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


def both(rel, svg):
    """A drawing's SVG and PNG."""
    return {rel + '.svg': svg, rel + '.png': png(svg)}


def sound(g):
    """A part's geometry, or its faults if it has any."""
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    return g


def _plate(ctx):
    import assembly
    a = assembly.load(ctx.repo, ctx.data_path)
    return a, a['_plate']


def plate_cut(ctx):
    import plate as P
    a, n = _plate(ctx)
    return {f'CAD/Parts/{n}/{n}.svg': P.svg(a)}


def plate_stl(ctx):
    import plate as P, solid
    a, n = _plate(ctx)
    return {f'CAD/Parts/{n}/{n}.stl': solid.stl(P.flat(a), f'{n}.svg')}


def plate_mounting(ctx):
    import drawing
    a, n = _plate(ctx)
    return both(f'CAD/Drawings/{n} Mounting Drawing', drawing.svg(a))


def plate_drawing(ctx):
    import dimensioned
    a, n = _plate(ctx)
    return both(f'CAD/Drawings/{n} Drawing', dimensioned.plate_svg(a))


def jig_cut(ctx):
    import jigs
    name = ctx.values['jig']
    sound(jigs.geometry(ctx.repo, ctx.data))
    return {f'CAD/Parts/{name}/{name}.svg': jigs.svg(ctx.repo, name, ctx.data)}


def jig_stl(ctx):
    import jigs, solid
    name = ctx.values['jig']
    return {f'CAD/Parts/{name}/{name}.stl': solid.stl(jigs.flat(sound(jigs.geometry(ctx.repo, ctx.data))), f'{name}.svg')}


def jig_drawing(ctx):
    import jigs, dimensioned
    name = ctx.values['jig']
    return both(f'CAD/Drawings/{name} Drawing',
                dimensioned.jig_svg({'_repo': ctx.repo}, name, ctx.data, sound(jigs.geometry(ctx.repo, ctx.data))))


def _bases(ctx):
    """[(the base's data for some of its revisions, those revisions)]: one base for them all, or, where the mounting holes
    moved between them (a_base_each), one each."""
    spec = ctx.data
    return [({**spec, 'revs': [r]}, [r]) for r in spec['revs']] if spec.get('a_base_each') else [(spec, spec['revs'])]


def base_drawing(ctx):
    import bases, dimensioned
    board, out = ctx.values['board'], {}
    for spec, revs in _bases(ctx):
        g = sound(bases.geometry(ctx.repo, board, spec))
        for rev in revs:
            out.update(both(f'CAD/Drawings/{board}/Rev {rev}/{board} Enclosure Base Drawing',
                            dimensioned.base_svg({'_repo': ctx.repo}, board, rev, spec, g)))
    return out


def base_stl(ctx):
    import bases
    board, out = ctx.values['board'], {}
    for spec, revs in _bases(ctx):
        revs = [r for r in revs if spec.get('approved', {}).get(r)]
        if revs:
            sound(bases.geometry(ctx.repo, board, spec))
            stl = bases.stl_bytes(ctx.repo, board, spec)
            out.update({f'CAD/Enclosures/{board}/Rev {rev}/Base.stl': stl for rev in revs})
    return out


def group_base_drawing(ctx):
    import groups, dimensioned
    name, spec = ctx.values['enclosure'], ctx.data
    a = groups.arranged(ctx.repo, spec)
    return both(f'CAD/Drawings/{name}/{name} Enclosure Base Drawing',
                dimensioned.base_svg(a, name, None, spec, sound(groups.base_geometry(a, spec))))


def group_base_stl(ctx):
    import groups
    name, spec = ctx.values['enclosure'], ctx.data
    if not spec.get('approved'):
        return {}
    a = groups.arranged(ctx.repo, spec)
    sound(groups.base_geometry(a, spec))
    return {f'CAD/Enclosures/{name}/Base.stl': groups.stl_bytes(a, spec)}


def shell_drawing(ctx):
    import shells
    g = sound(shells.geometry(ctx.repo, ctx.data))
    return both(f"CAD/Drawings/{ctx.values['part']} Drawing", shells.drawing(ctx.repo, g, shells.solids(g)))


def shell_label(ctx):
    import shells
    label = shells.label_svg(sound(shells.geometry(ctx.repo, ctx.data)), ctx.repo)
    rel = f"CAD/Parts/{ctx.values['part']}/Cart Label Template"
    return {rel + '.svg': label, rel + '.pdf': pdf(label)}


def shell_stl(ctx):
    import shells
    if not ctx.data.get('approved'):
        return {}
    name = ctx.values['part']
    g = sound(shells.geometry(ctx.repo, ctx.data))
    return {f'CAD/Parts/{name}/{name} {half}.stl': shells.print_stl(part, half, name) for half, part in shells.solids(g).items()}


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
