"""A board as forge measure saved it (CAD/Boards/<Board>/Rev X/): what every CAD part is made from. Nothing here reads a PCB or a
STEP; a board with no data is measured first.

  board(repo, name, rev)   a dict: edge_box, outlines, radius, thickness, holes, zones from Outline.json, and parts from
                           Parts.json, read only when asked for. A part's profile comes as 1 mm bands: [[z, box], ...]
  folder(repo, name, rev)  where the files are, from the repository's root
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import repo_dir  # noqa: E402


def folder(name, rev):
    return f'CAD/Boards/{name}/Rev {rev}'


class Board(dict):
    def __init__(self, repo, name, rev):
        self.dir = f'{repo_dir(repo)}/{folder(name, rev)}'
        try:
            super().__init__(json.load(open(f'{self.dir}/Outline.json')))
        except FileNotFoundError:
            raise SystemExit(f'{name} Rev {rev} has never been measured: in AC6502-{repo}, forge measure "{name}/{rev}"')

    def __missing__(self, key):
        if key != 'parts':
            raise KeyError(key)
        ps = json.load(open(f'{self.dir}/Parts.json'))['parts']
        for p in ps:
            p['profile'] = [[z, b] for a, e, b in p['profile'] for z in range(a, e)]
        self['parts'] = ps
        return ps


_boards = {}


def board(repo, name, rev):
    k = (repo, name, rev)
    if k not in _boards:
        _boards[k] = Board(*k)
    return _boards[k]
