"""The same file, made again: for the tools that stamp the time into what they write, or order it as they please.

KiCad writes the time it ran into every Gerber, drill file and schematic PDF, and OpenCASCADE writes a STEP model's
colours in a different order each run. So a revision made again from unchanged sources never comes out byte for byte
the same. A generator for one of these keeps the file that's there when the one it just made is the same file in all
but that: so forge writes it only when the board really changed, and a zip made from the Fabrication Toolkit's button
in KiCad's window (with its own time in it) stays as good as one made here.

  keep(ctx, rel, new, same)   the bytes to write for rel: what's there when same(there, new), else new
  zip_same(a, b)              two production zips with the same files, each the same but for its time
  pdf_same(a, b)              two PDFs the same but for their creation and modification dates, and the number Chrome
                              starts its table headers' IDs from
  step_same(a, b)             two STEP models with the same entities, whatever their order, numbering (assemblies'
                              included) and file name
  png_same(a, b)              two PNGs with the same picture, however compressed: no pixel more than 32 levels apart
                              (an image saved by an older Pillow, or rendered by an older KiCad)
"""
import collections, io, os, re, zipfile

_DATES = [
    (rb'TF\.CreationDate,[^*\n]*', b'TF.CreationDate,'),                         # Gerber and Excellon X2, as
                                                                                # attribute or comment
    (rb'(G04 Created by [^\n*]*?) date \d{4}-\d\d-\d\d \d\d:\d\d:\d\d', rb'\1'),  # Gerber comment
    (rb'(; DRILL file [^\n]*?) date [^\n]*', rb'\1'),                              # Excellon
    (rb'/CreationDate \(D:[^)]*\)', b'/CreationDate ()'),                           # PDF
    (rb'/ModDate \(D:[^)]*\)', b'/ModDate ()'),
]


def undated(b):
    for pat, rep in _DATES:
        b = re.sub(pat, rep, b)
    return b


def keep(ctx, rel, new, same):
    p = ctx.path(rel)
    if os.path.exists(p):
        old = open(p, 'rb').read()
        if old == new or same(old, new):
            return old
    return new


def zip_same(a, b):
    A, B = zipfile.ZipFile(io.BytesIO(a)), zipfile.ZipFile(io.BytesIO(b))
    if sorted(A.namelist()) != sorted(B.namelist()):
        return False
    return all(undated(A.read(n)) == undated(B.read(n)) for n in A.namelist())


def _nodes(b):
    """Chrome's IDs for a guide's table headers, (node00000018), numbered afresh in the order they appear: it starts
    them from a different number each run. A cell that points at another header still differs."""
    ids = {}
    return re.sub(rb'\(node\d{8}\)', lambda m: b'(node%08d)' % ids.setdefault(m.group(0), len(ids)), b)


def pdf_same(a, b):
    return len(a) == len(b) and _nodes(undated(a)) == _nodes(undated(b))


def _entities(b):
    t = b.decode('latin-1')
    t = t[t.index('DATA;'):]
    out = collections.Counter()
    for e in re.findall(r'#\d+ = (.*?);\n(?=#|ENDSEC)', t, re.S):
        e = re.sub(r'\s+', '', e)
        e = re.sub(r'#\d+', '#', e)
        e = re.sub(r"PRODUCT\('[^']*','[^']*'", "PRODUCT('','')", e)
        e = re.sub(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('\d+'", "NEXT_ASSEMBLY_USAGE_OCCURRENCE(''", e)   # numbered per session
        out[re.sub(r'\(#(,#)*\)', '(#*)', e)] += 1   # a list of references, whatever its length
    return out


def _styles(b):
    """Which colour each styled item ends up with, counted by colour and the kind of item it styles. _entities drops
    every reference, so a recolour that only moves faces between colours the file already has would count as the same
    (it did, 2026-12-04: the power switch's second colour pass kept the boards' old STEPs). Following each STYLED_ITEM
    down to its colour catches that, still without the entity numbers that differ from run to run."""
    t = b.decode('latin-1')
    t = t[t.index('DATA;'):]
    ents = {m.group(1): re.sub(r'\s+', '', m.group(2))
            for m in re.finditer(r'#(\d+)\s*=\s*(.*?);\s*\n(?=#|ENDSEC)', t, re.S)}

    def colour(i, depth=0):
        e = ents.get(i, '')
        if e.startswith(('COLOUR_RGB', 'DRAUGHTING_PRE_DEFINED_COLOUR')):
            return re.sub(r"^(COLOUR_RGB)\('[^']*'", r"\1(''", e)
        if depth > 8:
            return None
        for r in re.findall(r'#(\d+)', e):
            c = colour(r, depth + 1)
            if c:
                return c
        return None

    out = collections.Counter()
    for i, e in ents.items():
        m = re.match(r"(?:OVER_RIDING_)?STYLED_ITEM\('[^']*',\(([^)]*)\),#(\d+)", e)
        if m:   # STYLED_ITEM('name', (styles), item), and OVER_RIDING_ adds the item it overrides after
            item = ents.get(m.group(2), '').split('(', 1)[0]
            c = next(filter(None, (colour(r) for r in re.findall(r'#(\d+)', m.group(1)))), None)
            out[(item, c)] += 1
    return out


def step_same(a, b):
    return _entities(a) == _entities(b) and _styles(a) == _styles(b)


def png_same(a, b, levels=32):
    """No channel of any pixel more than levels apart (of 255): another Pillow's resampling moves a few pixels by
    up to thirty at an antialiased edge, where a real change (a part, a line of silk) moves them by a hundred and more.
    An image with transparency is compared as it shows: its colour weighted by its alpha, and the alpha itself, so a
    pixel almost wholly transparent can't differ by a colour no one sees."""
    from PIL import Image, ImageChops
    A, B = Image.open(io.BytesIO(a)), Image.open(io.BytesIO(b))
    if A.size != B.size or A.mode != B.mode:
        return False
    if A.mode == 'RGBA':
        def shown(im):
            *rgb, al = im.split()
            return [ImageChops.multiply(c, al) for c in rgb] + [al]
        return all(ImageChops.difference(x, y).getextrema()[1] <= levels for x, y in zip(shown(A), shown(B)))
    if A.mode == 'RGB':
        return all(hi <= levels for _, hi in ImageChops.difference(A, B).getextrema())
    return A.tobytes() == B.tobytes()
