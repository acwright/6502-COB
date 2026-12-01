#!/usr/bin/env python3
"""A part kept in more than one repository is the same part: every file under CAD/Parts/, but each
machine's own Plate and Keycaps, must have the same bytes as the file at the same path in every other repository that
has it, as the Corner, the Reset Button, the Center Support and the Keyboard Jig do. Fix one copy and copy it to the
others.

  shared.py [--all]     exit 1, listing them, if any copy differs
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import ALL, SCOPE, repo_dir  # noqa: E402


def check(repo):
    root = repo_dir(repo)
    bad = []
    for d, _, fs in os.walk(f'{root}/CAD/Parts'):
        rel_d = os.path.relpath(d, root)
        if rel_d.startswith(('CAD/Parts/Plate', 'CAD/Parts/Keycaps')):
            continue
        for f in fs:
            if f.startswith('.'):
                continue
            rel = f'{rel_d}/{f}'
            mine = open(f'{root}/{rel}', 'rb').read()
            for r in ALL:
                other = f'{repo_dir(r)}/{rel}'
                if r != repo and os.path.exists(other) and open(other, 'rb').read() != mine:
                    bad.append(f"{repo}: {rel} differs from 6502-{r}'s: a part kept in more than one repository is the same part")
    return bad


if __name__ == '__main__':
    bad = [x for r in SCOPE for x in check(r)]
    for b in bad:
        print(b)
    print(f'{len(bad)} shared parts differ')
    sys.exit(1 if bad else 0)
