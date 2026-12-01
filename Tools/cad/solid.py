#!/usr/bin/env python3
"""Writes a flat part's STL from its cut file: the plate's Plate.svg, a board's or an enclosure's Top.svg, each one
3 mm layer of acrylic; or a printed part drawn as a plan, a keyswitch jig's <Jig>.svg, at the thickness its <svg>
names in data-thickness. Needs build123d: run it with the venv that setup.sh makes (make.py does).

  solid.py PART.svg OUT.stl

A plate's or a top's is for a builder who prints the part instead of laser-cutting it (a slicer stretches it for a
thicker part), and for the mock-ups (CAD.md C17); a jig's is the part (C18). The part is extruded from its outline,
less every round hole and every other opening, as fusion.read() finds them in the SVG.

The model lies flat, as a slicer expects: z up, from 0 to its thickness; x to the right and y towards the back, so it reads as
the SVG does seen from above; and the origin at the part's front-left corner (the SVG's bottom-left). The STL's
header names the sha1 of the SVG's shape (its text less any digest it carries) and of this file, so make.py --check can
tell a stale STL without build123d, a change to how parts are made remakes every STL, and a top remade with the same
shape keeps its STL.
"""
import hashlib, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fusion  # noqa: E402

THICK = 3.0   # mm, one layer of acrylic, unless the SVG's data-thickness says otherwise


def inputs(src):
    """The digest an STL made from src carries: the SVG's shape and this file's bytes. The shape is the SVG's text
    less any digest it carries (a generated top's names everything it was made from), so a top whose inputs changed
    but whose shape didn't keeps its STL."""
    import re
    shape = re.sub(rb'sha1 [0-9a-f]{40}', b'', open(src, 'rb').read())
    return hashlib.sha1(shape + open(os.path.abspath(__file__), 'rb').read()).hexdigest()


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


def main(src, out):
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
    head = f'Tools/cad/solid.py, inputs sha1 {inputs(src)}'.encode().ljust(80, b' ')
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    open(out, 'wb').write(head + struct.pack('<I', len(tris)) + bytes(body))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
