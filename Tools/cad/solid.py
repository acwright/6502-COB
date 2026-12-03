#!/usr/bin/env python3
"""Writes a flat part's STL from its cut file: a plate's <Plate>.svg, a board's or an enclosure's Top.svg, each one
3 mm layer of acrylic; or a printed part drawn as a plan, a keyswitch jig's <Jig>.svg, at the thickness its <svg>
names in data-thickness. Needs build123d: run it with Tools/work/venv; forge build does.

  solid.py PART.svg OUT.stl

A plate's or a top's is for a builder who prints the part instead of laser-cutting it (a slicer stretches it for a
thicker part); a jig's is the part. The part is extruded from its outline,
less every round hole and every other opening, as fusion.read() finds them in the SVG.

The model lies flat, as a slicer expects: z up, from 0 to its thickness; x to the right and y towards the back, so it reads as
the SVG does seen from above; and the origin at the part's front-left corner (the SVG's bottom-left). The STL's
header names the cut file it was made from, and nothing else, so an STL changes only when its part does.
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fusion  # noqa: E402

THICK = 3.0   # mm, one layer of acrylic, unless the SVG's data-thickness says otherwise

def ring(points, H):
    """A closed polygon from fusion, in this model's frame (y flipped), without repeated points."""
    out = []
    for x, y in points:
        q = (round(x, 4), round(H - y, 4))
        if not out or q != out[-1]:
            out.append(q)
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return out


def area(points, H):
    """The area a closed path in the cut file encloses, as the laser leaves it: [(exterior, [interiors])], each ring
    a list of points. A path that doubles back on itself (the line back to a notch's sharp corner after its rounded
    one, which the laser just cuts twice) is a polygon that crosses itself, which build123d can't extrude; shapely's
    buffer(0) drops the zero-width spur and keeps the shape."""
    from shapely.geometry import Polygon as Shape
    g = Shape(ring(points, H)).buffer(0)
    parts = list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
    return [(list(p.exterior.coords)[:-1], [list(i.coords)[:-1] for i in p.interiors]) for p in parts if p.area > 0.01]


def stl(svg_text, name):
    """A cut file's STL, as bytes, from its text: for forge, which writes it only if it differs. Its header names the
    cut file it came from, and nothing else. A large top takes build123d about ten seconds, so the STL is kept by what
    it's made from (Tools/forge/kicad.py): the cut file less its comments, its name, this script, fusion.py and
    build123d's version."""
    import base64, hashlib, re, tempfile
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'forge'))
    import kicad

    def run():
        with tempfile.TemporaryDirectory() as t:
            src = os.path.join(t, name)
            open(src, 'w').write(svg_text)
            return base64.b64encode(_stl(src, f'{name}: made by Tools/forge')).decode()
    shape = hashlib.sha1(re.sub(r'<!--.*?-->', '', svg_text, flags=re.S).encode()).hexdigest()
    return base64.b64decode(kicad.kept('stl', [os.path.abspath(__file__), fusion.__file__], (shape, name, version('build123d')), run))

def _stl(src, header):
    from build123d import BuildPart, BuildSketch, Circle, Locations, Mode, Polygon, extrude
    import re
    p = fusion.read(src)
    H = p.h
    m = re.search(r'<svg[^>]*\sdata-thickness="([\d.]+)"', open(src).read())
    thick = float(m.group(1)) if m else THICK
    with BuildPart() as part:
        with BuildSketch():
            (outer, inner), = area(p.outline.points, H)   # one piece of acrylic
            Polygon(*outer, align=None)
            for r in inner:
                Polygon(*r, align=None, mode=Mode.SUBTRACT)
            for h in p.holes:
                with Locations((h.x, H - h.y)):
                    Circle(h.d / 2, mode=Mode.SUBTRACT)
            for c in p.cutouts:
                for outer, _ in area(c.points, H):
                    Polygon(*outer, align=None, mode=Mode.SUBTRACT)
        extrude(amount=thick)
    verts, tris = part.part.tessellate(0.05, 0.2)
    head = header.encode()[:80].ljust(80, b' ')
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    return head + struct.pack('<I', len(tris)) + bytes(body)


if __name__ == '__main__':
    open(sys.argv[2], 'wb').write(stl(open(sys.argv[1]).read(), os.path.basename(sys.argv[1])))
