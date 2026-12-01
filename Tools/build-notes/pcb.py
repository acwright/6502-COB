#!/usr/bin/env python3
"""Writes what a build guide's figures need from one PCB as JSON on stdout. Run with KiCad's bundled Python, which has
pcbnew (guides.py does, through forge/kicad.py, once per PCB content):

  pcb.py BOARD.kicad_pcb

Everything is in mm, in the PCB file's own frame (x right, y down).
  box       the board's edges' bounding box, line width included: the area kicad-cli's board-only SVG export covers
  parts     every footprint: reference, value, side, the box round its pads, and each pad's number, centre, size and net
"""
import json, os, sys
import pcbnew

keep = []


def mm(v):
    return round(v / 1e6, 4)


def main(path):
    b = pcbnew.LoadBoard(path)
    keep.append(b)
    e = b.GetBoardEdgesBoundingBox()
    parts = []
    for f in b.GetFootprints():
        pads, pb = [], None
        for p in f.Pads():
            c, s = p.GetPosition(), p.GetBoundingBox()
            pads.append({'n': p.GetNumber(), 'x': mm(c.x), 'y': mm(c.y), 'w': mm(s.GetWidth()), 'h': mm(s.GetHeight()),
                         'net': p.GetNetname()})
            if pb is None:
                pb = s
            else:
                pb.Merge(s)
        parts.append({'ref': f.GetReference(), 'value': f.GetValue(), 'side': 'B' if f.IsFlipped() else 'F',
                      'box': [mm(pb.GetLeft()), mm(pb.GetTop()), mm(pb.GetRight()), mm(pb.GetBottom())] if pb else None,
                      'pads': pads})
    json.dump({'box': [mm(e.GetLeft()), mm(e.GetTop()), mm(e.GetRight()), mm(e.GetBottom())], 'parts': parts}, sys.stdout)
    sys.stdout.flush()


main(sys.argv[1])
os._exit(0)
