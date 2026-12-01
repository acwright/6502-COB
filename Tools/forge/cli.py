#!/usr/bin/env python3
"""forge: makes the files derived from the repositories' data, and only those whose data changed.

  forge status [TARGET…] [--all | --repo R] [--fetch] [--json]   what's stale, and why
  forge list [TARGET…] [--all | --repo R] [--json]               every target
  forge explain TARGET [--json]                                  what a target is made from, what it writes, what
                                                                 is made after it, and what has changed
  forge build [TARGET…] [--all | --repo R] [--dry-run] [--force] [--json]
                                                                 make what's stale (or the targets named), in order

A target is REPO:kind or REPO:kind/instance, such as COB:bom or ACE:production/ACE Board/1.1. A TARGET given on the
command line may leave out this repository's REPO: and may use * and ?: production/ACE Board/*, *:cad. What each kind
reads, writes and runs is data, in registry.json beside this file.

Staleness is a git diff. Every commit pushed to origin/main holds generated files that match its data, so what may be
stale is what the files changed since origin/main (committed and not pushed, staged, changed or new) feed:
  data      one of the target's inputs changed: it must be made again (an input marked exists: counts only a file
            added or deleted)
  code      the tooling that makes it changed: it's made again, and only files that come out different are written
  after     a kind it needs is stale here: it's made after that one, and only if that one wrote a file it reads
--fetch runs git fetch first, so origin/main is the remote's. Nothing is cached or stamped: git is the record.
"""
import argparse, fnmatch, hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
from common import ALL, K, THIS, present  # noqa: E402

PLACEHOLDER = re.compile(r'\{(\w+)\}')
REPO_PREFIX = re.compile(r'^(ALL|' + '|'.join(ALL) + r'):(.*)$')


def registry():
    return json.load(open(os.path.join(HERE, 'registry.json')))['kinds']


def root(repo):
    return f'{K}6502-{repo}'


# ---------------------------------------------------------------------------------------------------------------------
# what changed: git, against origin/main

_changed = {}


def changed(repo):
    """The repository's files that differ from origin/main: changed in commits not pushed, staged, changed on disk,
    deleted or new (not ignored). origin/main as last fetched; HEAD where there's no origin/main."""
    return set(changes(repo))


def changes(repo):
    """{path: how}: M changed, A added (or new and not ignored), D deleted; a rename is its old path D, its new A."""
    if repo not in _changed:
        d = root(repo)
        base = 'origin/main' if subprocess.run(['git', '-C', d, 'rev-parse', '-q', '--verify', 'origin/main'],
                                               capture_output=True).returncode == 0 else 'HEAD'
        out = {}
        f = subprocess.run(['git', '-C', d, 'diff', '--name-status', '--no-renames', '-z', base],
                           capture_output=True).stdout.split(b'\0')
        for how, p in zip(f[0::2], f[1::2]):
            if p:
                out[p.decode()] = how.decode()[:1]
        for p in subprocess.run(['git', '-C', d, 'ls-files', '-o', '--exclude-standard', '-z'],
                                capture_output=True).stdout.split(b'\0'):
            if p:
                out[p.decode()] = 'A'
        _changed[repo] = out
    return _changed[repo]


# ---------------------------------------------------------------------------------------------------------------------
# patterns

def fill(pat, values):
    """A pattern with its {placeholders} filled in, each value escaped so it matches only itself."""
    return PLACEHOLDER.sub(lambda m: re.sub(r'([*?\[])', r'[\1]', values[m.group(1)]), pat)


def matches(pat, path):
    if pat.endswith('/'):
        return path.startswith(pat)
    if any(c in pat for c in '*?['):
        return fnmatch.fnmatchcase(path, pat)
    return path == pat


def where(pat, repo):
    """(repos, path) for a pattern: this repository's, ALL:'s every repository checked out, or one named."""
    m = REPO_PREFIX.match(pat)
    if not m:
        return [repo], pat
    return (present() if m.group(1) == 'ALL' else [m.group(1)]), m.group(2)


def hits(pats, repo, values):
    """[(repo, path)] of the changed files a list of patterns covers, each once. A pattern that starts exists: counts
    only a file added or deleted, for a kind that reads which files there are and not what's in them."""
    out = []
    for pat in pats:
        only = pat.startswith('exists:')
        repos, p = where(fill(pat[len('exists:'):] if only else pat, values), repo)
        for r in repos:
            if r in present():
                out += [(r, f) for f, how in sorted(changes(r).items()) if matches(p, f) and (how != 'M' or not only)]
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------------------------------------------------------------
# targets

class Target:
    def __init__(self, repo, kind, spec, values):
        self.repo, self.kind, self.spec, self.values = repo, kind, spec, values
        names = PLACEHOLDER.findall(spec.get('each', ''))
        inst = '/'.join(values[n] for n in dict.fromkeys(names))
        self.id = f'{repo}:{kind}' + (f'/{inst}' if inst else '')
        self.reasons = []

    def command(self):
        v = {**self.values, 'repo': self.repo}
        return [PLACEHOLDER.sub(lambda m: v[m.group(1)], a) for a in self.spec['build']]

    def stale(self):
        return bool(self.reasons)

    def json(self):
        return {'target': self.id, 'repo': self.repo, 'kind': self.kind, 'instance': self.values,
                'reasons': [{'why': w, 'files': [f'{r}:{f}' for r, f in fs] if w != 'after' else fs} for w, fs in self.reasons]}


def each_regex(each):
    """The each pattern as a regex: a placeholder matches one folder name, and the same one again matches itself."""
    out, seen, pos = '', set(), 0
    for m in PLACEHOLDER.finditer(each):
        out += re.escape(each[pos:m.start()])
        n = m.group(1)
        out += f'(?P={n})' if n in seen else f'(?P<{n}>[^/]+)'
        seen.add(n)
        pos = m.end()
    return re.compile(out + re.escape(each[pos:]) + '$')


def targets(repos):
    kinds = registry()
    out = []
    for repo in repos:
        d = root(repo)
        for kind, spec in kinds.items():
            if spec.get('when') and not os.path.exists(os.path.join(d, spec['when'])):
                continue
            each = spec.get('each')
            if not each:
                out.append(Target(repo, kind, spec, {}))
                continue
            rx = each_regex(each)
            files = subprocess.run(['git', '-C', d, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                                   capture_output=True).stdout.split(b'\0')
            for f in sorted({p.decode() for p in files if p}):
                m = rx.match(f)
                if m:
                    out.append(Target(repo, kind, spec, m.groupdict()))
    return out


def assess(ts):
    """Each target's reasons: its own data and code, then after any stale kind it needs, until nothing more changes."""
    for t in ts:
        d = hits(t.spec.get('inputs', []), t.repo, t.values)
        if d:
            t.reasons.append(('data', d))
        c = hits(t.spec.get('code', []), t.repo, t.values)
        if c:
            t.reasons.append(('code', c))
    while True:
        more = False
        for t in ts:
            if any(w == 'after' for w, _ in t.reasons):
                continue
            ups = [u.id for u in ts if u.repo == t.repo and u.kind in t.spec.get('needs', []) and u.stale()]
            if ups:
                t.reasons.append(('after', ups))
                more = True
        if not more:
            return ts


def order(ts):
    """Targets in an order that makes every needed kind first."""
    kinds = registry()
    rank, visiting = {}, set()

    def r(k):
        if k not in rank:
            if k in visiting:
                raise SystemExit(f'registry.json: {k} needs itself, through its needs')
            visiting.add(k)
            rank[k] = 1 + max([r(n) for n in kinds[k].get('needs', [])], default=-1)
        return rank[k]
    return sorted(ts, key=lambda t: (r(t.kind), t.repo, t.id))


def select(ts, pats):
    """The targets the command line names: REPO:kind[/instance], this repository's when REPO: is left out."""
    if not pats:
        return ts
    full = [p if REPO_PREFIX.match(p) or p.startswith('*:') else f'{THIS}:{p}' for p in pats]
    out = [t for t in ts if any(fnmatch.fnmatchcase(t.id, p) or fnmatch.fnmatchcase(t.id, p + '/*') for p in full)]
    if not out:
        raise SystemExit(f'forge: no target matches {" ".join(pats)} (forge list shows them all)')
    return out


# ---------------------------------------------------------------------------------------------------------------------
# commands

def scope(a):
    if a.all:
        return present()
    return [a.repo] if a.repo else [THIS]


def show(t):
    lines = [t.id]
    for w, fs in t.reasons:
        if w == 'after':
            lines.append(f'    after {", ".join(fs)}')
        else:
            shown = [f'{r}:{f}' if r != t.repo else f for r, f in fs]
            more = f' and {len(shown) - 4} more' if len(shown) > 4 else ''
            lines.append(f'    {w}: {"; ".join(shown[:4])}{more}')
    return '\n'.join(lines)


def cmd_status(a):
    ts = select(assess(targets(scope(a))), a.targets)
    stale = order([t for t in ts if t.stale()])
    if a.json:
        print(json.dumps([t.json() for t in stale], indent=1))
        return 0
    if not stale:
        print(f'Nothing stale in {", ".join(scope(a))} ({len(ts)} targets).')
        return 0
    for t in stale:
        print(show(t))
    print(f'{len(stale)} of {len(ts)} targets stale. forge build makes them.')
    return 0


def cmd_list(a):
    ts = select(targets(scope(a)), a.targets)
    if a.json:
        print(json.dumps([{'target': t.id, 'kind': t.kind, 'about': t.spec.get('about', '')} for t in ts], indent=1))
    else:
        for t in ts:
            print(t.id)
    return 0


def cmd_explain(a):
    ts = assess(targets(present()))
    t = select(ts, [a.target])
    if len(t) != 1:
        raise SystemExit(f'forge explain: {a.target} names {len(t)} targets; name one')
    t = t[0]
    v = {**t.values, 'repo': t.repo}
    after = [u.id for u in ts if t.kind in u.spec.get('needs', []) and u.repo == t.repo]
    info = {'target': t.id, 'about': t.spec.get('about', ''),
            'inputs': [fill(p, v) for p in t.spec.get('inputs', [])],
            'code': [fill(p, v) for p in t.spec.get('code', [])],
            'outputs': [fill(p, v) for p in t.spec.get('outputs', [])],
            'needs': t.spec.get('needs', []), 'made_after_it': after, 'build': t.command(),
            'stale': t.json()['reasons']}
    if a.json:
        print(json.dumps(info, indent=1))
        return 0
    print(f"{t.id}: {info['about']}")
    for k in ('inputs', 'code', 'outputs'):
        print(f'  {k}:')
        for p in info[k]:
            print(f'    {p}')
    if info['needs']:
        print(f"  needs: {', '.join(info['needs'])}")
    if after:
        print(f"  made after it: {', '.join(after)}")
    print(f"  build: {' '.join(repr(x) if ' ' in x else x for x in info['build'])}  (from {root(t.repo)})")
    print('  ' + ('stale:\n' + '\n'.join('  ' + l for l in show(t).splitlines()[1:]) if t.stale() else 'not stale'))
    return 0


def snapshot(repo):
    """{path: sha1} of the repository's files git sees as changed or new, to tell what a command wrote."""
    d = root(repo)
    r = subprocess.run(['git', '-C', d, 'status', '--porcelain', '-z', '--untracked-files=all'], capture_output=True)
    out = {}
    for e in r.stdout.split(b'\0'):
        if len(e) > 3:
            p = e[3:].decode()
            f = os.path.join(d, p)
            out[p] = hashlib.sha1(open(f, 'rb').read()).hexdigest() if os.path.isfile(f) else None
    return out


def cmd_build(a):
    ts = assess(targets(present()))
    chosen = select([t for t in ts if t.repo in scope(a) or a.targets], a.targets)
    todo = order([t for t in chosen if t.stale() or a.force])
    if a.dry_run or not todo:
        if a.json:
            print(json.dumps([dict(t.json(), build=t.command()) for t in todo], indent=1))
        elif not todo:
            print('Nothing to make.')
        else:
            for t in todo:
                print(show(t))
                print(f"    would run: {' '.join(repr(x) if ' ' in x else x for x in t.command())}")
        return 0
    results, written = [], set()
    for t in todo:
        if not a.force and all(w == 'after' for w, _ in t.reasons):
            # stale only because a kind it needs was: made only if that wrote something it reads
            read = [p for p in t.spec.get('inputs', [])]
            if not any(any(matches(where(fill(pat[len('exists:'):] if pat.startswith('exists:') else pat, t.values), t.repo)[1], f)
                           and r in where(fill(pat, t.values), t.repo)[0] for pat in read) for r, f in written):
                print(f'== {t.id}: skipped, nothing it reads was written', flush=True)
                results.append({'target': t.id, 'ok': True, 'wrote': [], 'skipped': True})
                continue
        print(f'== {t.id}', flush=True)
        before = snapshot(t.repo)
        r = subprocess.run(t.command(), cwd=root(t.repo))
        after = snapshot(t.repo)
        wrote = sorted(p for p in after if after[p] != before.get(p))
        written |= {(t.repo, p) for p in wrote}
        results.append({'target': t.id, 'ok': r.returncode == 0, 'wrote': wrote})
        print(f"   {'wrote ' + str(len(wrote)) + ' file' + ('s' if len(wrote) != 1 else '') if wrote else 'wrote nothing new'}"
              + ('' if r.returncode == 0 else f'; FAILED (exit {r.returncode})'), flush=True)
        if r.returncode:
            break
    if a.json:
        print(json.dumps(results, indent=1))
    return 0 if all(x['ok'] for x in results) else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog='forge', description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)

    def common_args(s, targets_arg=True):
        if targets_arg:
            s.add_argument('targets', nargs='*', metavar='TARGET')
        s.add_argument('--all', action='store_true', help='every repository checked out beside this one')
        s.add_argument('--repo', choices=ALL, help='one repository')
        s.add_argument('--fetch', action='store_true', help='git fetch each repository first')
        s.add_argument('--json', action='store_true', help='machine-readable output')
    s = sub.add_parser('status', help="what's stale, and why")
    common_args(s)
    s = sub.add_parser('list', help='every target')
    common_args(s)
    s = sub.add_parser('explain', help='what a target is made from and what it writes')
    s.add_argument('target', metavar='TARGET')
    s.add_argument('--fetch', action='store_true')
    s.add_argument('--json', action='store_true')
    s.add_argument('--all', action='store_true', help=argparse.SUPPRESS)
    s.add_argument('--repo', help=argparse.SUPPRESS)
    s = sub.add_parser('build', help="make what's stale, or the targets named")
    common_args(s)
    s.add_argument('--dry-run', action='store_true', help='say what would be made, and make nothing')
    s.add_argument('--force', action='store_true', help='make the targets named even if nothing changed')
    a = p.parse_args(argv)
    if a.fetch:
        for r in present():
            subprocess.run(['git', '-C', root(r), 'fetch', '-q'])
    return {'status': cmd_status, 'list': cmd_list, 'explain': cmd_explain, 'build': cmd_build}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
