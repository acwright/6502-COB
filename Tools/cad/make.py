#!/usr/bin/env python3
"""Generates a machine's flat parts from CAD/Assembly.json, the boards' PCBs and the standards.

  make.py             write this repository's files (or every repository's with --all)
  make.py --check     write nothing: exit 1 if any file differs from what would be generated. derived-check.py runs it
  make.py --compare   how the generated plate differs from the plate as it is in git (HEAD), hole by hole

What it writes, in CAD/Parts/Plate/:
  Plate.svg                     the plate's cut file: one layer, cut three times
  Plate.stl                     one layer as a 3D model, to print or for a mock-up (solid.py, which needs
                                Tools/work/venv: run Tools/cad/setup.sh once)
and in CAD/Drawings/:
  Plate Mounting Drawing.svg    the drawing for builders, and its .png
  Plate Drawing.svg             the plate as it is cut, and its .png: the dimensioned drawing of each part
                                CAD/Drawings/Drawings.json lists (dimensioned.py)
and in CAD/Drawings/<board>/Rev X/, the drawing of each top Drawings.json lists, <board> Top Drawing.svg and .png
(dimensioned.py, from the top and tops.py's report of it, which needs the venv);
and in CAD/Parts/Keycaps/, each keycap legend sheet Keycaps.json lists (keycaps.py):
  <Machine> Keycaps.svg         the sheet, and its .pdf to print
and in CAD/Parts/<Jig>/, each keyswitch jig whose <Jig>.json is there (jigs.py):
  <Jig>.svg                     its plan, and <Jig>.stl at its thickness (solid.py); and its dimensioned drawing,
                                CAD/Drawings/<Jig> Drawing.svg and .png, once Drawings.json lists it under parts
and in CAD/Enclosures/<board>/Rev X/, each enclosure base whose Base.json is there (bases.py): Base.stl, once its
                                dimensioned drawing, CAD/Drawings/<board>/Rev X/<board> Enclosure Base Drawing.svg and
                                .png (written once Drawings.json lists it under bases), is approved;
and in CAD/Tops/<board>/Rev X/, the top of each of this repository's boards whose top the assembly file marks
generated (tops.py, which needs the venv too), and in CAD/Enclosures/<board>/Rev X/Top.svg the top of each enclosure
it marks. Beside each top, its mock-up (mockup.py): <board> Top Mockup.png, or Top Mockup.png, the board rendered by
KiCad with the top over it, and its STL (solid.py): <board> Top.stl, or Top.stl, one layer as a 3D model, to print
instead of cutting or for a mock-up. A top marked draft is left alone until the owner approves it.
"""
import hashlib, os, subprocess, sys, tempfile
CAD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CAD)
import assembly, plate, drawing, dimensioned, keycaps, solid, jigs, bases  # noqa: E402
from common import ALL, SCOPE, repo_dir  # noqa: E402

VENV = os.path.join(os.path.dirname(CAD), 'work', 'venv', 'bin', 'python')
PLATE = 'CAD/Parts/Plate'
DRAWINGS = 'CAD/Drawings'
KEYCAPS = 'CAD/Parts/Keycaps'


STAMP = b'svg sha1'


def png(svg_path, out):
    """Renders a drawing's PNG, stamped with its SVG's sha1 (a tEXt chunk after the header), so make and --check can
    tell a current PNG from a stale one without rendering it again."""
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['rsvg-convert', '-w', '3200', '-b', 'white', svg_path, '-o', t + '/d.png'], check=True)
        b = open(t + '/d.png', 'rb').read()
    import zlib
    data = STAMP + b'\0' + svg_sha1(svg_path).encode()
    chunk = len(data).to_bytes(4, 'big') + b'tEXt' + data + zlib.crc32(b'tEXt' + data).to_bytes(4, 'big')
    open(out + '.tmp', 'wb').write(b[:33] + chunk + b[33:])   # after the signature and IHDR
    os.replace(out + '.tmp', out)


def svg_sha1(svg_path):
    return hashlib.sha1(open(svg_path, 'rb').read()).hexdigest()


def png_stamp(path):
    """The SVG sha1 a drawing's PNG was rendered from; None for one missing or unstamped."""
    try:
        b = open(path, 'rb').read(4096)
    except OSError:
        return None
    i = b.find(b'tEXt' + STAMP + b'\0')
    if i < 4:
        return None
    n = int.from_bytes(b[i - 4:i], 'big')
    return b[i + 4 + len(STAMP) + 1:i + 4 + n].decode('ascii', 'replace')


def png_fresh(svg_path, png_path):
    return png_stamp(png_path) == svg_sha1(svg_path)


def refresh_png(a, svg_path, png_path):
    """Renders the PNG only when it wasn't rendered from today's SVG."""
    if not png_fresh(svg_path, png_path):
        png(svg_path, png_path)
        print(a['_repo'], 'wrote', os.path.relpath(png_path, repo_dir(a['_repo'])))


def stl_source(path):
    """The inputs sha1 an STL was made from (its SVG and solid.py), from its header; None for an STL not made here."""
    try:
        head = open(path, 'rb').read(80).decode('ascii', 'replace')
    except OSError:
        return None
    return head.split('sha1 ')[1].split()[0] if 'Tools/cad/solid.py' in head and 'sha1 ' in head else None


def files(a):
    """{path in the repository: generated text}"""
    out = {f'{PLATE}/Plate.svg': plate.svg(a), f'{DRAWINGS}/Plate Mounting Drawing.svg': drawing.svg(a)}
    if 'plate' in dimensioned.listed(a):
        out[f'{DRAWINGS}/Plate Drawing.svg'] = dimensioned.plate_svg(a)
    for sh in keycaps.sheets(a['_repo']):
        out[f"{KEYCAPS}/{sh['name']} Keycaps.svg"] = keycaps.svg(a['_repo'], sh)
    drawn = dimensioned.listed(a).get('parts', {})
    for name, spec in jigs.jigs(a['_repo']):
        out[f'{jigs.PARTS}/{name}/{name}.svg'] = jigs.svg(a['_repo'], name, spec)
        if name in drawn:
            out[f'{DRAWINGS}/{name} Drawing.svg'] = dimensioned.jig_svg(a, name, spec, jigs.geometry(a['_repo'], spec))
    for board, rev, spec, g in base_drawings(a):
        out[f'{DRAWINGS}/{board}/Rev {rev}/{board} Enclosure Base Drawing.svg'] = dimensioned.base_svg(a, board, rev, spec, g)
    return out


def base_drawings(a):
    """[(board, rev, spec, geometry)] for each enclosure base's revision Drawings.json lists under bases."""
    out = []
    for board, spec in bases.bases(a['_repo']):
        g = None
        for rev in spec['revs']:
            if bases.drawn(a['_repo'], board, rev):
                g = g or bases.geometry(a['_repo'], board, spec)
                out.append((board, rev, spec, g))
    return out


def pdfs(a):
    """The sheets each kept with a PDF beside it, to print, as paths without the extension."""
    return [f"{KEYCAPS}/{sh['name']} Keycaps" for sh in keycaps.sheets(a['_repo'])]


def pdf(svg_path, out):
    """The same bytes each time: cairo dates the PDF from SOURCE_DATE_EPOCH."""
    subprocess.run(['rsvg-convert', '-f', 'pdf', svg_path, '-o', out], check=True, env={**os.environ, 'SOURCE_DATE_EPOCH': '0'})


def pngs(a):
    """The drawings each kept with a PNG beside it, as paths without the extension."""
    out = [f'{DRAWINGS}/Plate Mounting Drawing']
    if 'plate' in dimensioned.listed(a):
        out.append(f'{DRAWINGS}/Plate Drawing')
    drawn = dimensioned.listed(a).get('parts', {})
    out += [f'{DRAWINGS}/{name} Drawing' for name, _ in jigs.jigs(a['_repo']) if name in drawn]
    out += [f'{DRAWINGS}/{board}/Rev {rev}/{board} Enclosure Base Drawing' for board, rev, _, _ in base_drawings(a)]
    return out


def make(a):
    root = repo_dir(a['_repo'])
    for rel, text in files(a).items():
        p = f'{root}/{rel}'
        old = open(p).read() if os.path.exists(p) else None
        if old != text:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w').write(text)
            print(a['_repo'], 'wrote', rel)
    for rel in pngs(a):
        d = f'{root}/{rel}'
        refresh_png(a, d + '.svg', d + '.png')
    for rel in pdfs(a):
        d = f'{root}/{rel}'
        with tempfile.TemporaryDirectory() as t:
            pdf(d + '.svg', t + '/d.pdf')
            if not os.path.exists(d + '.pdf') or open(t + '/d.pdf', 'rb').read() != open(d + '.pdf', 'rb').read():
                os.replace(t + '/d.pdf', d + '.pdf')
                print(a['_repo'], 'wrote', f'{rel}.pdf')
    make_stl(a, f'{root}/{PLATE}/Plate.svg')
    for name, _ in jigs.jigs(a['_repo']):
        make_stl(a, f'{root}/{jigs.PARTS}/{name}/{name}.svg')
    make_bases(a)


def make_bases(a):
    """Each enclosure base's STL, Rev X/Base.stl, for each revision whose drawing the owner has approved (CAD.md
    C19): the part is made from its drawing only once the drawing is right."""
    for board, spec in bases.bases(a['_repo']):
        want = bases.inputs(a['_repo'], board, spec)
        for rev in spec['revs']:
            out = bases.stl_path(a['_repo'], board, rev)
            if bases.approved(a['_repo'], board, rev) and bases.stl_source(out) != want:
                need_venv('the bases')
                bases.main(a['_repo'], board, out)
                print(a['_repo'], 'wrote', os.path.relpath(out, repo_dir(a['_repo'])))


def stl_path(svg):
    return svg[:-len('.svg')] + '.stl'


def stl_stale(svg):
    """True when the STL beside a cut file wasn't made from it by today's solid.py."""
    return stl_source(stl_path(svg)) != solid.inputs(svg)


def make_stl(a, svg):
    """The STL beside a plate's or a top's cut file (CAD.md C17)."""
    if stl_stale(svg):
        need_venv('the STLs')
        solid.main(svg, stl_path(svg))
        print(a['_repo'], 'wrote', os.path.relpath(stl_path(svg), repo_dir(a['_repo'])))


def top_digest(path):
    """The inputs sha1 a generated top carries; None for a top not made here."""
    try:
        head = open(path).read(600)
    except OSError:
        return None
    return head.split('inputs sha1 ')[1].split()[0] if 'inputs sha1 ' in head else None


def mockup_meta(path):
    """(inputs sha1, covered) a mock-up carries; (None, None) for one missing or not made here."""
    try:
        from PIL import Image
        t = Image.open(path).text
    except (OSError, ImportError):
        return None, None
    return t.get('inputs sha1'), t.get('covered')


def top_drawings(a):
    """[(placed board, top path, enclosure?, drawing path without extension)] for each top Drawings.json lists."""
    want = dimensioned.listed(a).get('tops', {})
    out = []
    for q, path, enc in assembly.generated_tops(a, enclosures=True):
        key = f'{q.name}/Rev {q.rev}' + (' enclosure' if enc else '')
        if key in want:
            name = f"{q.name} Enclosure Top Drawing" if enc else f"{q.name} Top Drawing"
            out.append((q, path, enc, f"{repo_dir(a['_repo'])}/{DRAWINGS}/{q.name}/Rev {q.rev}/{name}"))
    return out


def top_drawing_inputs(a, q, path, enc):
    """The sha1 of everything a top's drawing depends on: the top's own inputs and the top, dimensioned.py, and the
    drawing's status in Drawings.json. The drawing carries it, so a stale drawing can be told without the venv."""
    h = hashlib.sha1(assembly.top_inputs(a, q).encode())
    for p in (path, os.path.join(CAD, 'dimensioned.py')):
        h.update(open(p, 'rb').read())
    h.update(dimensioned.top_status(a, q.name, q.rev, enc).encode() + (b' enclosure' if enc else b''))
    return h.hexdigest()


def drawing_digest(path):
    try:
        head = open(path).read(700)
    except OSError:
        return None
    return head.split('inputs sha1 ')[1].split()[0] if 'inputs sha1 ' in head else None


def make_top_drawings(a):
    import json
    root = repo_dir(a['_repo'])
    for q, path, enc, d in top_drawings(a):
        want = top_drawing_inputs(a, q, path, enc)
        if drawing_digest(d + '.svg') != want:
            need_venv("the tops' drawings")
            import tops
            report = json.loads(json.dumps(tops.Top(a, q, enclosure=enc).report()))   # as tops.py --report gives it
            text = dimensioned.top_svg(a, q, report, open(path).read(), enc)
            text = text.replace('<!-- Generated by', f'<!-- inputs sha1 {want} -->\n<!-- Generated by', 1)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            open(d + '.svg', 'w').write(text)
            print(a['_repo'], 'wrote', os.path.relpath(d + '.svg', root))
        refresh_png(a, d + '.svg', d + '.png')


def make_tops(a):
    root = repo_dir(a['_repo'])
    for q, path, enc in assembly.generated_tops(a, enclosures=True):
        if top_digest(path) != assembly.top_inputs(a, q):
            need_venv('the tops')
            import tops
            os.makedirs(os.path.dirname(path), exist_ok=True)
            t = tops.Top(a, q, enclosure=enc)
            text = t.svg(assembly.top_inputs(a, q))   # drawn first, so a top that fails leaves the old file as it was
            old = open(path).read() if os.path.exists(path) else None
            open(path, 'w').write(text)
            print(a['_repo'], 'wrote', os.path.relpath(path, root) + ('' if old is None or same_shape(old, text) else ': its shape changed'))
            for n in t.notes:
                if old is None or not same_shape(old, text):
                    print('  ', n)
        mock = assembly.mockup_path(path)
        if mockup_meta(mock)[0] != assembly.mockup_inputs(a, q, path):
            need_venv('the mock-ups')
            import mockup
            for kd, r, _ in mockup.make(a['_repo'], q.name, q.rev, path, mock, enc):
                print(f'  covers {r}: ' + ('taller than the standoffs' if kd == 'tall' else 'a part a builder reaches'))
            print(a['_repo'], 'wrote', os.path.relpath(mock, root))
        make_stl(a, path)


def same_shape(old, new):
    """True when two generated files differ only in the digests they carry."""
    import re
    strip = lambda s: re.sub(r'sha1 [0-9a-f]{40}', '', s)
    return strip(old) == strip(new)


def need_venv(what):
    """The 3D work runs in this process, which make.py re-runs under the venv's Python when it has one."""
    try:
        import build123d  # noqa: F401
    except ImportError:
        raise SystemExit(f'{what} need build123d: run zsh Tools/forge/setup.sh once, then make.py again')


def shared(a):
    """A part kept in more than one repository is the same part: every file under CAD/Parts/ (but the machine's own
    Plate and Keycaps) must have the same bytes as the file at the same path in every other repository that has it,
    as the Corner, the Reset Button, the Center Support and the Keyboard Jig do. Fix one copy and copy it to
    the others."""
    root = repo_dir(a['_repo'])
    bad = []
    for top in ('CAD/Parts',):
        for d, _, fs in os.walk(f'{root}/{top}'):
            rel_d = os.path.relpath(d, root)
            if rel_d.startswith(('CAD/Parts/Plate', 'CAD/Parts/Keycaps')):   # the machine's own
                continue
            for f in fs:
                if f.startswith('.'):
                    continue
                rel = f'{rel_d}/{f}'
                mine = open(f'{root}/{rel}', 'rb').read()
                for r in ALL:
                    other = f'{repo_dir(r)}/{rel}'
                    if r != a['_repo'] and os.path.exists(other) and open(other, 'rb').read() != mine:
                        bad.append(f"{a['_repo']}: {rel} differs from 6502-{r}'s: a part kept in more than one repository is the same part")
    return bad


def check(a):
    root = repo_dir(a['_repo'])
    bad = shared(a)
    for rel, text in files(a).items():
        p = f'{root}/{rel}'
        if not os.path.exists(p) or open(p).read() != text:
            bad.append(f"{a['_repo']}: {rel} is out of date: run Tools/cad/make.py")
    for rel in pngs(a):
        d = f'{root}/{rel}'
        if os.path.exists(d + '.svg') and not png_fresh(d + '.svg', d + '.png'):
            bad.append(f"{a['_repo']}: {rel}.png is missing or wasn't rendered from today's SVG: run Tools/cad/make.py")
    for rel in pdfs(a):
        d = f'{root}/{rel}'
        if os.path.exists(d + '.svg'):
            with tempfile.TemporaryDirectory() as t:
                pdf(d + '.svg', t + '/d.pdf')
                if not os.path.exists(d + '.pdf') or open(t + '/d.pdf', 'rb').read() != open(d + '.pdf', 'rb').read():
                    bad.append(f"{a['_repo']}: {rel}.pdf is out of date: run Tools/cad/make.py")
    bad += keycaps.check(a['_repo'])
    bad += jigs.check(a['_repo'])
    bad += bases.check(a['_repo'])
    for name, _ in jigs.jigs(a['_repo']):
        if stl_stale(f'{root}/{jigs.PARTS}/{name}/{name}.svg'):
            bad.append(f"{a['_repo']}: {jigs.PARTS}/{name}/{name}.stl is missing or wasn't made from today's {name}.svg and solid.py: run Tools/cad/make.py")
    for q, path, enc, d in top_drawings(a):
        if drawing_digest(d + '.svg') != top_drawing_inputs(a, q, path, enc):
            bad.append(f"{a['_repo']}: {os.path.relpath(d + '.svg', root)} is missing or out of date: run Tools/cad/make.py")
            continue
        if not png_fresh(d + '.svg', d + '.png'):
            bad.append(f"{a['_repo']}: {os.path.relpath(d + '.png', root)} is missing or wasn't rendered from today's SVG: run Tools/cad/make.py")
    svg = f'{root}/{PLATE}/Plate.svg'
    if os.path.exists(svg) and stl_stale(svg):
        bad.append(f"{a['_repo']}: {PLATE}/Plate.stl wasn't made from today's Plate.svg and solid.py: run Tools/cad/make.py")
    for q, path, _ in assembly.generated_tops(a, enclosures=True):
        if top_digest(path) != assembly.top_inputs(a, q):
            bad.append(f"{a['_repo']}: {os.path.relpath(path, root)} is out of date: run Tools/cad/make.py")
            continue
        mock = assembly.mockup_path(path)
        digest, covered = mockup_meta(mock)
        if stl_stale(path):
            bad.append(f"{a['_repo']}: {os.path.relpath(stl_path(path), root)} is missing or wasn't made from today's top and solid.py: run Tools/cad/make.py")
        if digest != assembly.mockup_inputs(a, q, path):
            bad.append(f"{a['_repo']}: {os.path.relpath(mock, root)} is missing or out of date: run Tools/cad/make.py")
        elif covered:
            bad.append(f"{a['_repo']}: {os.path.relpath(path, root)} covers what it shouldn't: {covered} (see its mock-up)")
    return bad


def compare_head(a):
    """The generated plate against Plate.svg as committed (HEAD), which may still be Fusion's."""
    root = repo_dir(a['_repo'])
    old = subprocess.run(['git', 'show', f'HEAD:{PLATE}/Plate.svg'], cwd=root, capture_output=True, text=True)
    if old.returncode:
        print(a['_repo'], 'no Plate.svg in HEAD')
        return
    p = f'{root}/{PLATE}/Plate.svg'
    cur = open(p).read()
    try:
        open(p, 'w').write(old.stdout)
        turned, diffs = plate.compare(a)
    finally:
        open(p, 'w').write(cur)
    print(f"{a['_repo']}: Plate.svg in HEAD is drawn turned {turned}° from the view as used; {len(diffs)} differences"
          + (' beyond 0.05 mm' if diffs else ': every hole and the outline within 0.05 mm'))
    for kind, text in diffs:
        print(f'  {kind}: {text}')


if __name__ == '__main__':
    # making files runs every 3D step in this one process, under the venv's Python (build123d is imported once, not
    # once a top); --check and --compare need no 3D tools and run under any Python
    if not {'--check', '--compare'} & set(sys.argv) and os.path.exists(VENV) and sys.prefix == sys.base_prefix:
        os.execv(VENV, [VENV, os.path.abspath(__file__)] + sys.argv[1:])
    bad = []
    for r in SCOPE:
        a = assembly.load(r)
        if a is None:
            continue
        if '--check' in sys.argv:
            bad += check(a)
        elif '--compare' in sys.argv:
            compare_head(a)
        else:
            make(a)
            make_tops(a)
            make_top_drawings(a)
    assembly.save_cache()
    for b in bad:
        print(b)
    sys.exit(1 if bad else 0)
