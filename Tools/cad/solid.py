"""A flat part's STL, from its shape (flat.py): a plate, a top, each one 3 mm layer of acrylic, or a keyswitch jig at its own
thickness. Needs build123d: Tools/work/venv; forge runs it there.

  stl(flat, name)    the STL's bytes; name is the cut file beside it

A plate's or a top's is for a builder who prints the part instead of laser-cutting it (a slicer stretches it for a
thicker part); a jig's is the part. The part is extruded from its outline, less every round hole and every other opening.

The model lies flat, as a slicer expects: z up, from 0 to its thickness; x to the right and y towards the back, so it reads as
the cut file does seen from above; and the origin at the part's front-left corner (the cut file's bottom-left). The STL's
header names the cut file it goes with, and nothing else, so an STL changes only when its part does.
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def ring(points, H):
    """A closed list of points, in this model's frame (y flipped), without repeated points."""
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


def stl(flat, name):
    """The STL, as bytes. A large top takes build123d about ten seconds, so it is kept by what it's made from
    (Tools/forge/kicad.py): the shape, its name, this script and build123d's version."""
    import base64, hashlib, json
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'forge'))
    import kicad
    shape = hashlib.sha1(json.dumps(flat).encode()).hexdigest()
    return base64.b64decode(kicad.kept('stl', [os.path.abspath(__file__)], (shape, name, version('build123d')),
                                       lambda: base64.b64encode(_stl(flat, f'{name}: made by Tools/forge')).decode()))


def _stl(flat, header):
    from build123d import BuildPart, BuildSketch, Circle, Locations, Mode, Polygon, extrude
    H = flat.h
    with BuildPart() as part:
        with BuildSketch():
            (outer, inner), = area(flat.outline, H)   # one piece of acrylic
            Polygon(*outer, align=None)
            for r in inner:
                Polygon(*r, align=None, mode=Mode.SUBTRACT)
            for x, y, d in flat.holes:
                with Locations((x, H - y)):
                    Circle(d / 2, mode=Mode.SUBTRACT)
            for c in flat.cuts:
                for outer, _ in area(c, H):
                    Polygon(*outer, align=None, mode=Mode.SUBTRACT)
        extrude(amount=flat.thick)
    verts, tris = part.part.tessellate(0.05, 0.2)
    head = header.encode()[:80].ljust(80, b' ')
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    return head + struct.pack('<I', len(tris)) + bytes(body)

