#!/usr/bin/env python3
"""One board's bench history, gathered from all five repositories' Bench/LOG.md.

  index.py --board NAME     every session entry and every pointer that names the board, newest first
  index.py --board NAME -v  the entries in full, not only their headings

A session is logged in the repository of the machine it ran on, and each other repository whose board it
used has a one-line pointer back to it, so a board's history is spread over several logs. NAME is matched
without regard to case, as written in the logs: "Flash Cart", "ACE Board", "Serial Card"."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import K, ALL  # noqa: E402


def entries(text):
    """[(heading, body)] for each session entry, and [line] for each pointer."""
    out, pointers = [], []
    parts = re.split(r'^(## .*)$', text, flags=re.M)
    for i in range(1, len(parts), 2):
        head, body = parts[i], parts[i + 1]
        if head.startswith('## Sessions on other machines'):
            pointers += [ln for ln in body.splitlines() if ln.startswith('- ')]
        else:
            out.append((head[3:].strip(), body.split('\n---')[0].strip()))
    # a log with only pointers, as a list under its header, before the section existed
    if not out and not pointers:
        pointers = [ln for ln in text.splitlines() if ln.startswith('- **')]
    return out, pointers


def date_of(s):
    m = re.search(r'\d{4}-\d{2}-\d{2}', s)
    return m.group(0) if m else ''


def main():
    if '--board' not in sys.argv:
        print(__doc__)
        return 2
    name = sys.argv[sys.argv.index('--board') + 1]
    want = re.compile(re.escape(name), re.I)
    found = []
    for r in ALL:
        p = f'{K}AC6502-{r}/Bench/LOG.md'
        if not os.path.exists(p):
            continue
        es, ps = entries(open(p).read())
        for head, body in es:
            if want.search(head) or want.search(body):
                found.append((date_of(head), r, 'entry', head, body))
        for ln in ps:
            if want.search(ln):
                found.append((date_of(ln), r, 'pointer', re.sub(r'\s*<!--.*?-->', '', ln), ''))
    found.sort(key=lambda f: f[0], reverse=True)
    for date, r, kind, head, body in found:
        if kind == 'entry':
            print(f'AC6502-{r} Bench/LOG.md: {head}')
            if '-v' in sys.argv:
                print('\n'.join('    ' + ln for ln in body.splitlines()) + '\n')
        else:
            print(f'AC6502-{r} pointer: {head[2:]}')
    print(f'{len(found)} entries and pointers name "{name}"')
    return 0


if __name__ == '__main__':
    sys.exit(main())
