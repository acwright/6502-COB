#!/usr/bin/env python3
"""forge: one command for the files derived from the repositories' data. You name what you're working on; it makes that, checks that,
and touches nothing else.

  forge measure "BOARD/REV" [--again]   measure one board into CAD/Boards/: only when its outline, holes or parts changed
  forge make NAME…  [--dry-run] [--force] [--go]    make what's out of date of what's named
  forge check NAME… [--go]                          check what's named: 0 faults before a push
  forge status [NAME…]                              what's out of date, and why; which boards need measuring
  forge derive NAME…                                propose a top's data from its board's data, by the rules: review it, then make
  forge explain NAME                                what a target is made from, what it writes, what is made after it
  forge list [NAME…]                                every target
  forge apply [EDITOR ARGS…]                        run an editor by name (none: list them)

NAME is a part or a board as its files are named: "Cart Shell", "Corner", "ACE Board/1.1", "KIM Single-Board Plate". Or a kind,
top-cut, or one target, "top-cut/ACE Board/1.1"; * and ? match. REPO: in front names another repository. With no NAME, make and check
only list what is out of date and what each would cost; --changed runs that list. --all is every repository beside this one.

The cost stop. Each run's time and memory are recorded (Tools/work/costs.json). A command expected to take over 30 s, or with a target
that has never been timed, prints what it would run and what it costs, and stops; --go runs it. Decide first whether you need it.

What each kind reads, writes and runs is data, in registry.json beside this file. A kind with "boards" reads the measured data of
the boards its own data file names. Staleness is a git diff against origin/main, and git is the record:
  data      one of the target's inputs changed: it must be made again (an input marked exists: counts only a file
            added or deleted)
  code      the tooling that makes it changed: it's made again, and only files that come out different are written
  derive    a board's measured data changed since the part's data was derived: forge derive proposes new data for review
  after     a kind it needs is stale here: it's made after that one, and only if that one wrote a file it reads
  measure   a board's outline, holes or parts changed in its PCB, or one of its 3D models did: forge measure
A target made since its inputs changed isn't stale: its outputs are newer than every changed input, as make tells.
--json gives every answer as data; --fetch runs git fetch first.
"""
import argparse, fnmatch, hashlib, importlib.util, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
from common import ALL, K, THIS, present  # noqa: E402

PLACEHOLDER = re.compile(r'\{(\w+)\}')
REPO_PREFIX = re.compile(r'^(ALL|' + '|'.join(ALL) + r'):(.*)$')
VENV = os.path.join(TOOLS, 'work', 'venv', 'bin', 'python')


def registry(part='kinds'):
    return json.load(open(os.path.join(HERE, 'registry.json')))[part]


def root(repo):
    return f'{K}6502-{repo}'


# ---------------------------------------------------------------------------------------------------------------------
# what changed: git, against origin/main

_changed = {}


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


def plain(pat, values):
    """A pattern with its placeholders filled in as they are: a path, not a pattern."""
    return PLACEHOLDER.sub(lambda m: values[m.group(1)], pat)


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
    def __init__(self, repo, kind, spec, values, each):
        self.repo, self.kind, self.spec, self.values, self.each = repo, kind, spec, values, each
        names = PLACEHOLDER.findall(each or '')
        inst = '/'.join(values[n] for n in dict.fromkeys(names))
        self.id = f'{repo}:{kind}' + (f'/{inst}' if inst else '')
        self.reasons = []
        self._data = None

    def path(self, rel):
        return os.path.join(root(self.repo), rel)

    @property
    def data_path(self):
        p = self.spec.get('data') or (self.each if self.each and self.each.endswith('.json') else None)
        return plain(p, self.values) if p else None

    @property
    def data(self):
        """The target's own data file, parsed; {} for a kind that has none."""
        if self._data is None:
            p = self.data_path
            self._data = json.load(open(self.path(p))) if p and os.path.exists(self.path(p)) else {}
        return self._data

    def inputs(self):
        own = [self.data_path] if self.data_path else []
        return own + self.spec.get('inputs', []) + self.data.get('inputs', []) + self.board_files()

    def board_files(self):
        """The measured data of the boards the target's data names, for a kind whose registry entry says which of it
        is read ("boards"). A plate's alternatives and off_plate boards are for the tops' rules, not for the plate."""
        names = self.spec.get('boards')
        if not names:
            return []
        out = []

        def add(repo, board, revs):
            for rev in revs:
                out.extend(f"{repo or self.repo}:CAD/Boards/{board}/Rev {rev}/{n}" for n in names)

        def walk(d):
            if isinstance(d, list):
                for x in d:
                    walk(x)
            elif isinstance(d, dict):
                if isinstance(d.get('board'), str) and ('rev' in d or 'revs' in d):
                    add(d.get('repo'), d['board'], d.get('revs') or [d['rev']])
                bs = d.get('boards')
                if isinstance(bs, dict):
                    for b, revs in bs.items():
                        add(None, b, revs)
                for k, v in d.items():
                    if k not in ('alternatives', 'off_plate'):
                        walk(v)
        walk(self.data)
        if 'board' in self.values and 'revs' in self.data:      # an enclosure's base
            add(None, self.values['board'], self.data['revs'])
        return list(dict.fromkeys(out))

    def outputs(self):
        return [plain(p, self.values) for p in self.spec.get('outputs', [])]

    def command(self):
        v = {**self.values, 'repo': self.repo}
        return [plain(a, v) for a in self.spec['build']]

    def makes(self):
        return 'make' in self.spec

    def buildable(self):
        """forge build makes it: a make kind, or a build command. A kind with only a check is only checked."""
        return 'make' in self.spec or 'build' in self.spec

    def checkable(self):
        return 'check' in self.spec or self.makes()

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


_files = {}


def repo_files(repo):
    if repo not in _files:
        r = subprocess.run(['git', '-C', root(repo), 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                           capture_output=True).stdout.split(b'\0')
        _files[repo] = sorted({p.decode() for p in r if p and os.path.exists(os.path.join(root(repo), p.decode()))})
    return _files[repo]


def targets(repos):
    kinds = registry()
    out = []
    for repo in repos:
        d = root(repo)
        for kind, spec in kinds.items():
            if spec.get('when') and not os.path.exists(os.path.join(d, spec['when'])):
                continue
            eaches = spec.get('each')
            if not eaches:
                out.append(Target(repo, kind, spec, {}, None))
                continue
            for each in ([eaches] if isinstance(eaches, str) else eaches):
                rx = each_regex(each)
                for f in repo_files(repo):
                    m = rx.match(f)
                    if m:
                        t = Target(repo, kind, spec, m.groupdict(), each)
                        if spec.get('data_kind') and t.data.get('kind') != spec['data_kind']:
                            continue
                        out.append(t)
    return out


def mtime(repo, path):
    try:
        return os.path.getmtime(os.path.join(root(repo), path))
    except OSError:
        return None


def shared_outputs():
    """The outputs that more than one kind writes."""
    outs = [o for k in registry().values() for o in set(k.get('outputs', []))]
    return {o for o in outs if outs.count(o) > 1}


def built(t, changed_files):
    """True when forge has made this target since every one of its changed inputs changed: each output it names exists
    and is newer than each of them (a deleted input counts as newest). A wildcard output counts by its newest match:
    forge writes or touches all of a target's files at once, and a pattern may also match a file the target doesn't
    make (an enclosure's base from Fusion, kept for a revision until its drawing is approved). An output that more than
    one kind writes, the README, shows nothing by its time, so such a target is never taken as built: an edit by hand,
    or another section made, would hide it."""
    if not t.makes() or any(o in shared_outputs() for o in t.spec.get('outputs', [])):
        return False
    outs = []
    for o in t.outputs():
        if any(c in o for c in '*?['):
            outs.append(max((mtime(t.repo, f) or 0 for f in repo_files(t.repo) if matches(o, f)), default=None))
        else:
            outs.append(mtime(t.repo, o))
    if not outs or None in outs:
        return False
    newest = [mtime(r, f) for r, f in changed_files]
    return None not in newest and min(outs) >= max(newest, default=0)


def assess(ts):
    """Each target's reasons: its own data and code, the sources its data was derived from, then after any stale kind
    it needs, until nothing more changes."""
    for t in ts:
        d = hits(t.inputs(), t.repo, t.values)
        c = hits(t.spec.get('code', []), t.repo, t.values)
        if (d or c) and not built(t, d + c):
            if d:
                t.reasons.append(('data', d))
            if c:
                t.reasons.append(('code', c))
        src = hits(t.data.get('derived', {}).get('from', []), t.repo, t.values) if t.spec.get('derive') else []
        if src:
            t.reasons.append(('derive', src))
    while True:
        more = False
        for t in ts:
            if any(w == 'after' for w, _ in t.reasons):
                continue
            ups = [u.id for u in ts if u.repo == t.repo and u.kind in t.spec.get('needs', [])
                   and any(w in ('data', 'code', 'after') for w, _ in u.reasons)]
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
    """The targets the command line names: REPO:kind[/instance], or a part or board by its name; this repository's when REPO: is
    left out."""
    if not pats:
        return ts
    kinds = registry()
    out = []
    for p in pats:
        m = REPO_PREFIX.match(p) or re.match(r'^(\*):(.*)$', p)
        repo, rest = (m.group(1), m.group(2)) if m else (THIS, p)
        mine = [t for t in ts if repo in ('*', 'ALL', t.repo)]
        if any(fnmatch.fnmatchcase(k, rest.split('/')[0]) for k in kinds):
            got = [t for t in mine if any(fnmatch.fnmatchcase(t.id.split(':', 1)[1], q) for q in (rest, rest + '/*'))]
        else:       # a name: its folders, anywhere in the target's own
            want = rest.split('/')
            segs = lambda t: t.id.split(':', 1)[1].split('/')[1:]
            got = [t for t in mine if any(all(fnmatch.fnmatchcase(x, y) for x, y in zip(segs(t)[i:], want)) and len(segs(t)[i:]) >= len(want)
                                          for i in range(len(segs(t))))]
        if not got:
            raise SystemExit(f'forge: nothing here is called {p} (forge list shows every target)')
        out += [t for t in got if t not in out]
    return out


# ---------------------------------------------------------------------------------------------------------------------
# what a run costs: each target's time and the process's memory, kept by forge for the cost stop

LIMIT = 30      # seconds
COSTS = os.path.join(TOOLS, 'work', 'costs.json')


def costs():
    out = {}
    for r in present():
        try:
            for k, v in json.load(open(f'{root(r)}/Tools/work/costs.json')).items():
                out[k] = max(out.get(k, [0, 0]), v)
        except (OSError, ValueError):
            pass
    return out


def record(did, t, seconds):
    """Keep the longest of a target's runs: a later one may find its result kept and take no time."""
    import resource
    mb = max(resource.getrusage(w).ru_maxrss for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) // (1 << 20 if sys.platform == 'darwin' else 1 << 10)
    try:
        c = json.load(open(COSTS))
    except (OSError, ValueError):
        c = {}
    k = f'{did} {t if isinstance(t, str) else t.id}'
    c[k] = max(c.get(k, [0, 0]), [round(seconds, 1), mb])
    os.makedirs(os.path.dirname(COSTS), exist_ok=True)
    tmp = f'{COSTS}.{os.getpid()}.tmp'
    json.dump(c, open(tmp, 'w'), indent=0, sort_keys=True)
    os.replace(tmp, COSTS)


def expect(did, name, known):
    """[seconds, MB] a target should take: its own longest run, or else the longest of its kind; None if never timed."""
    if f'{did} {name}' in known:
        return known[f'{did} {name}']
    kind = name.split(':', 1)[1].split('/')[0]
    like = [v for k, v in known.items() if k.startswith(did + ' ') and k.split(':', 1)[1].split('/')[0] == kind]
    return max(like) if like else None


def stop(did, names, a, why=None):
    """True when a run should stop here: it only lists, or it would be long and --go isn't given. Prints each target and its
    cost, whenever it stops or takes over 5 s."""
    if os.environ.get('FORGE_ASKED'):
        return False
    known = costs()
    each = [(n, expect(did, n, known)) for n in names]
    total = sum(c[0] for _, c in each if c)
    new = [n for n, c in each if c is None]
    listing = why is not None
    halt = listing or ((total > LIMIT or new) and not a.go)
    if a.json:
        if halt:
            print(json.dumps({'stopped': True, 'seconds': round(total, 1), 'never_timed': new,
                              'targets': [{'target': n, 'seconds': c and c[0], 'mb': c and c[1]} for n, c in each]}, indent=1))
        return halt
    if halt or total > 5:
        for n, c in each:
            print(f"  {n}: " + (f'about {c[0]:g} s' + (f', up to {c[1]} MB' if c[1] > 500 else '') if c else 'never timed'))
        print(f"{len(each)} target{'s' if len(each) != 1 else ''}, about {total:.0f} s in all" + (f', and {len(new)} never timed' if new else '') + '.', flush=True)
    if halt and not listing:
        print('Stopped before running: ' + (f'that is over {LIMIT} s' if total > LIMIT else 'its cost isn\'t known') +
              '. Do you need all of it? Name less, or add --go.')
    elif listing:
        print(why)
    return halt


# ---------------------------------------------------------------------------------------------------------------------
# making: a "make" kind's function, in this process

class Ctx:
    """What a make or derive function is given: its target's repository, placeholders and data."""
    def __init__(self, t):
        self.repo, self.values, self.data, self.data_path, self.kind = t.repo, t.values, t.data, t.data_path, t.kind
        self.spec = t.spec
        self.root = root(t.repo)
        self.target = t.id

    def path(self, rel):
        return os.path.join(self.root, rel)


_modules = {}


def function(ref):
    """'cad/parts.py:top_cut' → the function, its module loaded once from Tools/."""
    path, name = ref.split(':')
    if path not in _modules:
        f = os.path.join(TOOLS, path)
        sys.path.insert(0, os.path.dirname(f))
        spec = importlib.util.spec_from_file_location('forge_' + re.sub(r'\W', '_', path), f)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _modules[path] = m
    return getattr(_modules[path], name)


def produce(t, which='make'):
    """{relative path: bytes} the target's make (or derive) function returns; None for a file it removes."""
    files = function(t.spec[which])(Ctx(t))
    return {p: (v.encode() if isinstance(v, str) else v) for p, v in files.items()}


def differs(t, files):
    """The files that differ from what's on disk."""
    out = []
    for p, b in files.items():
        f = t.path(p)
        if b is None:
            if os.path.exists(f):
                out.append(p)
        elif not os.path.exists(f) or open(f, 'rb').read() != b:
            out.append(p)
    return out


def write(t, files):
    """Writes the files that differ; touches the rest, so the target counts as made. Returns what it wrote."""
    wrote = differs(t, files)
    for p, b in files.items():
        f = t.path(p)
        if b is None:
            if p in wrote:
                os.remove(f)
        elif p in wrote:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = f'{f}.{os.getpid()}.tmp'
            open(tmp, 'wb').write(b)
            os.replace(tmp, f)
        else:
            os.utime(f)
    return wrote


def in_venv():
    """The make and derive functions read and write 3D models and images: run them under Tools/work/venv's Python."""
    if sys.prefix != sys.base_prefix:
        return
    if not os.path.exists(VENV):
        raise SystemExit('forge: making these needs Tools/work/venv: run zsh Tools/forge/setup.sh once')
    os.environ['FORGE_ASKED'] = '1'     # its cost is already shown, or --go given
    os.execv(VENV, [VENV, os.path.abspath(__file__)] + sys.argv[1:])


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
    ts = select([t for t in assess(targets(scope(a))) if t.buildable()], a.targets)
    stale = order([t for t in ts if t.stale()])
    need = [] if a.targets else unmeasured(scope(a))
    if a.json:
        print(json.dumps([{'target': f'{r}:measure/{n}', 'reasons': [{'why': 'measure', 'files': why}]} for r, n, why in need] +
                         [t.json() for t in stale], indent=1))
        return 0
    for r, n, why in need:
        print(f"{r}:{n}\n    measure: {'; '.join(why)}  (forge measure \"{n}\")")
    if not stale:
        print(f'Nothing stale in {", ".join(scope(a))} ({len(ts)} targets).')
        return 0
    for t in stale:
        print(show(t))
    n = sum(1 for t in stale if any(w != 'derive' for w, _ in t.reasons))
    m = sum(1 for t in stale if any(w == 'derive' for w, _ in t.reasons))
    print(f'{len(stale)} of {len(ts)} targets stale' + (f': {n} for forge make' if n else '')
          + (f'{", " if n else ": "}{m} to re-derive and review (forge derive)' if m else '') + '.')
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
    info = {'target': t.id, 'about': t.spec.get('about', ''), 'data': t.data_path,
            'inputs': [plain(p, v) for p in t.inputs()],
            'derived_from': t.data.get('derived', {}).get('from', []),
            'code': [plain(p, v) for p in t.spec.get('code', [])],
            'outputs': t.outputs(), 'needs': t.spec.get('needs', []), 'made_after_it': after,
            'build': t.spec.get('make') or (t.command() if 'build' in t.spec else None), 'derive': t.spec.get('derive'),
            'check': t.spec.get('check') or ('made in memory and compared with its files' if t.makes() else None),
            'notes': t.data.get('derived', {}).get('notes', []), 'stale': t.json()['reasons']}
    if a.json:
        print(json.dumps(info, indent=1))
        return 0
    print(f"{t.id}: {info['about']}")
    for k in ('inputs', 'derived_from', 'code', 'outputs', 'notes'):
        if info[k]:
            print(f'  {k.replace("_", " ")}:')
            for p in info[k]:
                print(f'    {p}')
    if info['needs']:
        print(f"  needs: {', '.join(info['needs'])}")
    if after:
        print(f"  made after it: {', '.join(after)}")
    for k in ('build', 'check'):
        b = info[k]
        if b:
            print(f"  {k.replace('build', 'make')}: {b if isinstance(b, str) else ' '.join(repr(x) if ' ' in x else x for x in b)}  (from {root(t.repo)})")
    if info['derive']:
        print(f"  derive: {info['derive']}")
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


def reads(t, written):
    """True when a file written this run is one the target reads."""
    for r, f in written:
        for pat in t.inputs():
            p = pat[len('exists:'):] if pat.startswith('exists:') else pat
            repos, q = where(fill(p, t.values), t.repo)
            if r in repos and matches(q, f):
                return True
    return False


def cmd_make(a):
    ts = [t for t in assess(targets(present())) if t.buildable()]
    chosen = select([t for t in ts if t.repo in scope(a) or a.targets], a.targets)
    todo = order([t for t in chosen if (a.force and a.targets) or any(w in ('data', 'code', 'after') for w, _ in t.reasons)])
    if todo and not a.dry_run and stop('make', [t.id for t in todo], a, None if a.targets or a.changed else
                                       'Nothing made: name what you are working on, or --changed makes all of these.'):
        return 3 if a.targets or a.changed else 0
    if a.dry_run or not todo:
        if a.json:
            print(json.dumps([dict(t.json(), build=t.spec.get('make') or t.command()) for t in todo], indent=1))
        elif not todo:
            print('Nothing to make.')
        else:
            for t in todo:
                print(show(t))
                b = t.spec.get('make') or ' '.join(repr(x) if ' ' in x else x for x in t.command())
                print(f'    would run: {b}')
        return 0
    if any(t.makes() for t in todo):
        in_venv()
    results, written = [], set()
    for t in todo:
        if not a.force and all(w == 'after' for w, _ in t.reasons if w != 'derive') and not reads(t, written):
            results.append({'target': t.id, 'ok': True, 'wrote': [], 'skipped': True})
            if not a.json:
                print(f'== {t.id}: skipped, nothing it reads was written', flush=True)
            continue
        if not a.json:
            print(f'== {t.id}', flush=True)
        t0 = time.time()
        if t.makes():
            try:
                wrote, ok = write(t, produce(t)), True
            except Exception as e:     # noqa: BLE001  a failed part stops the run, as a failed command does
                wrote, ok = [], False
                print(f'   {type(e).__name__}: {e}', flush=True)
        else:
            before = snapshot(t.repo)
            ok = subprocess.run(t.command(), cwd=root(t.repo)).returncode == 0
            after = snapshot(t.repo)
            wrote = sorted(p for p in after if after[p] != before.get(p))
        if ok:
            record('make', t, time.time() - t0)
        written |= {(t.repo, p) for p in wrote}
        results.append({'target': t.id, 'ok': ok, 'wrote': wrote})
        if not a.json:
            print(f"   {'wrote ' + ', '.join(wrote[:3]) + (f' and {len(wrote) - 3} more' if len(wrote) > 3 else '') if wrote else 'nothing new'}"
                  + ('' if ok else '; FAILED'), flush=True)
        if not ok:
            break
    if a.json:
        print(json.dumps(results, indent=1))
    return 0 if all(x['ok'] for x in results) else 1


def due(t):
    """A check is due when its inputs, code or outputs changed since origin/main (a generated file edited by hand is
    checked too), or a kind it needs is due."""
    return any(w in ('data', 'code', 'after') for w, _ in t.reasons) or \
        bool(hits(t.inputs() + t.spec.get('code', []) + t.outputs(), t.repo, t.values))


def run_check(t):
    """(faults, seconds) of one target's check: its function's faults, or its command's output when it fails."""
    t0 = time.time()
    c = t.spec['check']
    try:
        if isinstance(c, str):
            faults = list(function(c)(Ctx(t)))
        else:
            v = {**t.values, 'repo': t.repo}
            cmd = [t.path(x) if x.startswith(('Tools/', 'Tests/')) else x for x in (plain(x, v) for x in c)]
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=t.path(t.spec.get('cwd', '.')))
            faults = [] if r.returncode == 0 else [(r.stdout + r.stderr).strip()[-600:] or f'exit {r.returncode}']
    except Exception as e:     # noqa: BLE001  a check that breaks is a fault, not a crash of the rest
        faults = [f'{type(e).__name__}: {e}']
    return faults, time.time() - t0


def cmd_check(a):
    """The checks of what changed since origin/main (or of every target, --every): a make kind made in memory and
    compared with its files; every other kind's check run, the audit first, the commands four at a time."""
    import concurrent.futures
    ts = assess(targets(present()))
    chosen = select([t for t in ts if (t.repo in scope(a) or a.targets) and t.checkable()], a.targets)
    if not a.targets and not a.every:
        chosen = [t for t in chosen if due(t)]
    if chosen and stop('check', [t.id for t in order(chosen)], a, None if a.targets or a.changed or a.every else
                       'Nothing checked: name what you worked on, or --changed checks all of these.'):
        return 3 if a.targets or a.changed or a.every else 0
    # a check that reads the audit's report has the audit run first
    wants = {t.repo for t in chosen if 'audit' in t.spec.get('needs', [])}
    chosen += [t for t in ts if t.kind == 'audit' and t.repo in wants and t not in chosen]
    chosen = order(chosen)
    if any(t.makes() for t in chosen):
        in_venv()
    results = []

    def note(t, faults, dt):
        record('check', t, dt)
        results.append({'target': t.id, 'ok': not faults, 'faults': faults, 'seconds': round(dt, 1)})
        if not a.json and faults:
            print(f'{t.id}:\n' + '\n'.join('    ' + l for f in faults for l in f.splitlines()), flush=True)
    first = [t for t in chosen if t.kind == 'audit']
    makes = [t for t in chosen if t.makes()]
    # a make kind is checked by making it in memory, and by its own check too where it names one (a README section's
    # generator also checks every jumper is listed)
    funcs = [t for t in chosen if t not in first and isinstance(t.spec.get('check'), str)]
    cmds = [t for t in chosen if t not in first and isinstance(t.spec.get('check'), list)]
    for t in first:
        note(t, *run_check(t))
    # the commands are other processes: they run four at a time while this one checks the rest
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        running = [(t, ex.submit(run_check, t)) for t in cmds]
        for t in funcs:
            note(t, *run_check(t))
        for t in makes:
            t0 = time.time()
            try:
                diff = differs(t, produce(t))
                faults = [f'differs from its data: {", ".join(diff)} (forge make {t.id})'] if diff else []
            except Exception as e:     # noqa: BLE001
                faults = [f'{type(e).__name__}: {e}']
            note(t, faults, time.time() - t0)
        for t, f in running:
            note(t, *f.result())
    if a.json:
        print(json.dumps(results, indent=1))
    else:
        bad = [r for r in results if not r['ok']]
        slow = ', '.join('%s %.0f s' % (r['target'], r['seconds'])
                         for r in sorted(results, key=lambda r: -r['seconds'])[:5] if r['seconds'] >= 1)
        print(f"{len(results) - len(bad)} of {len(results)} checks pass" + (f'; slowest: {slow}' if slow else '')
              + ('.' if results else ' (nothing changed since origin/main).'))
    return 0 if all(r['ok'] for r in results) else 1


def unmeasured(repos):
    """[(repo, board/rev, why)]: the boards CAD uses whose outline, holes or parts changed in the PCB, or whose 3D models did, since
    they were measured. Only the PCBs and models git says changed are looked at."""
    sys.path.insert(0, os.path.join(TOOLS, 'measure'))
    import measure
    out = []
    for r in repos:
        ch = changes(r)
        models = {os.path.basename(f): f for f in ch if f.startswith('Models/')}
        for f in repo_files(r):
            m = re.match(r'CAD/Boards/([^/]+)/Rev ([^/]+)/Parts\.json$', f)
            if not m:
                continue
            b, v = m.groups()
            pcb = f'Hardware/{b}/Rev {v}/{b}.kicad_pcb'
            why = measure.moved(f'{root(r)}/{pcb}', os.path.dirname(f'{root(r)}/{f}')) if pcb in ch and ch[pcb] != 'D' else []
            if models:
                used = {os.path.basename(x) for p in json.load(open(f'{root(r)}/{f}'))['parts'] for x in p['models']}
                why += [f'its model {n} changed' for n in sorted(used & models.keys()) if (mtime(r, models[n]) or 0) > mtime(r, f)]
            if why:
                out.append((r, f'{b}/{v}', why))
    return out


def cmd_measure(a):
    """One board, its outline, holes and parts, into CAD/Boards/: the only command that reads a STEP."""
    m = REPO_PREFIX.match(a.board)
    repo, name = (m.group(1), m.group(2)) if m else (THIS, a.board)
    if '/' not in name:
        raise SystemExit('forge measure: name one board and its revision: "ACE Board/1.1"')
    b, v = name.rsplit('/', 1)
    d = root(repo)
    pcb, step = f'Hardware/{b}/Rev {v}/{b}.kicad_pcb', f'CAD/Models/{b}/Rev {v}/{b}.step'
    for f in (pcb, step):
        if not os.path.exists(f'{d}/{f}'):
            raise SystemExit(f'forge measure: no {f} in 6502-{repo}')
    sys.path.insert(0, os.path.join(TOOLS, 'measure'))
    import measure
    out = f'{d}/CAD/Boards/{b}/Rev {v}'
    if not a.again and not measure.moved(f'{d}/{pcb}', out):
        print(f'{b}/{v}: nothing moved. Its outline, holes and parts are as measured, so it is not measured again.')
        return 0
    t = [t for t in assess(targets([repo])) if t.id == f'{repo}:step/{b}/{v}']
    if t and any(w in ('data', 'code') for w, _ in t[0].reasons):
        raise SystemExit(f'forge measure: {b}/{v}\'s STEP is older than its PCB. First: forge make "step/{b}/{v}"')
    if stop('measure', [f'{repo}:measure/{b}/{v}'], a):
        return 3
    t0 = time.time()
    ok = subprocess.run([VENV, os.path.join(TOOLS, 'measure', 'measure.py'), f'{d}/{pcb}', f'{d}/{step}', out] + (['--again'] if a.again else [])).returncode
    if not ok:
        record('measure', f'{repo}:measure/{b}/{v}', time.time() - t0)
    return ok


def cmd_derive(a):
    ts = targets(present())
    chosen = [t for t in select(ts, a.targets) if t.spec.get('derive')]
    if chosen and stop('derive', [t.id for t in chosen], a, None if a.targets else 'Nothing derived: name the top.'):
        return 3
    if not chosen:
        raise SystemExit('forge derive: none of those targets is derived (forge explain says which are)')
    in_venv()
    out = []
    for t in chosen:
        t0 = time.time()
        wrote = write(t, produce(t, 'derive'))
        record('derive', t, time.time() - t0)
        out.append({'target': t.id, 'wrote': wrote})
        if not a.json:
            print(f"{t.id}: {'wrote ' + ', '.join(wrote) if wrote else 'its data is unchanged'}")
    if a.json:
        print(json.dumps(out, indent=1))
    return 0


def cmd_apply(a):
    ops = {k: v for k, v in registry('apply').items() if not k.startswith('_')}
    if not a.name:
        for k, v in ops.items():
            print(f'{k:24}{v["about"]}')
        return 0
    if a.name not in ops:
        raise SystemExit(f'forge apply: no editor {a.name} (forge apply lists them)')
    repo = a.repo or THIS
    cmd = [x if not x.startswith('Tools/') else os.path.join(root(repo), x) for x in ops[a.name]['run']] + a.args
    return subprocess.run(cmd, cwd=root(repo)).returncode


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
    def go(s):
        s.add_argument('--go', action='store_true', help='run it although it is long, or its cost is not known')

    def changed(s):
        s.add_argument('--changed', action='store_true', help='everything out of date, with no names')
    s = sub.add_parser('measure', help='measure one board into CAD/Boards/')
    s.add_argument('board', metavar='BOARD/REV')
    s.add_argument('--again', action='store_true', help='although nothing moved: a 3D model changed')
    s.add_argument('--json', action='store_true', help=argparse.SUPPRESS)
    s.add_argument('--fetch', action='store_true', help=argparse.SUPPRESS)
    go(s)
    s = sub.add_parser('make', help="make what's out of date of what's named")
    common_args(s)
    changed(s)
    go(s)
    s.add_argument('--dry-run', action='store_true', help='say what would be made, and make nothing')
    s.add_argument('--force', action='store_true', help='make the targets named even if nothing changed')
    s = sub.add_parser('check', help="check what's named; writes nothing")
    common_args(s)
    changed(s)
    go(s)
    s.add_argument('--every', action='store_true', help='every target in scope: long')
    s = sub.add_parser('apply', help='run an editor by name; none: list them')
    s.add_argument('name', nargs='?')
    s.add_argument('args', nargs=argparse.REMAINDER)
    s.add_argument('--repo', choices=ALL, help='the repository to run it from')
    s.add_argument('--fetch', action='store_true', help=argparse.SUPPRESS)
    s = sub.add_parser('derive', help="propose a top's data from its board's, for review")
    common_args(s)
    go(s)
    old = (sys.argv[1:] if argv is None else argv)[:1]
    if old in (['build'], ['verify']):
        raise SystemExit('forge build is now forge make NAME, and forge verify is forge check NAME')
    a = p.parse_args(argv)
    if a.fetch:
        for r in present():
            subprocess.run(['git', '-C', root(r), 'fetch', '-q'])
    return {'status': cmd_status, 'list': cmd_list, 'explain': cmd_explain, 'make': cmd_make,
            'measure': cmd_measure, 'check': cmd_check, 'apply': cmd_apply, 'derive': cmd_derive}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
