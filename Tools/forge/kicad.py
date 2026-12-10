#!/usr/bin/env python3
"""KiCad's exports, each made once per file content and shared by every tool.

  netlist(sch)                 the schematic's netlist, as a file path
  netlists(schs)               many at once, in parallel; {sch: path}
  pcb_script(script, pcb)      what a script run with KiCad's Python (pcbnew) prints for a PCB, as text
  drc(pcb, args)               kicad-cli pcb drc's JSON report, as text (the PCB's schematic, project and rules count)
  gerbers(pcb, args)           a folder of kicad-cli pcb export gerbers (and drill, with drill=True)
  render(pcb, args, like)      a kicad-cli pcb render, as a PNG path (like: a text keyed in the PCB's place)
  version()                    KiCad's version, from its Info.plist: no process started
  parallel(fn, items)          fn over items in parallel, to warm many exports at once
  kept(kind, files, extra, fn) any slow result (JSON), kept by what it's made from: the 3D bodies of a STEP model, a
                               flat part's STL

  kicad.py netlist FILE        prints the path of FILE's netlist, for the Node test suites
  kicad.py prefetch-netlists [--all]   makes every schematic's netlist, in parallel

An export is keyed by what it's made from, never by where: the content of each file it reads, the script that made
it (for pcb_script), its options and KiCad's version. So a file moved, or the same file in another repository, is
exported once. The results live in Tools/work/extract/ (ignored by git) in each repository, and a lookup tries all
five. Deleting them costs time, never correctness: they're KiCad's output for exact inputs, not a record of anything.
A netlist's header names the schematic it was first made from and when; no tool reads those two lines.
"""
import concurrent.futures, glob, hashlib, json, os, plistlib, re, shutil, subprocess, sys, tempfile

APP = '/Applications/KiCad/KiCad.app'
KC = f'{APP}/Contents/MacOS/kicad-cli'
KPY = f'{APP}/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'
SHARED = f'{APP}/Contents/SharedSupport'     # KiCad's own libraries
MODELS = f'{SHARED}/3dmodels'
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(TOOLS, 'work', 'extract')
K = os.path.dirname(os.path.dirname(TOOLS))
STORES = [STORE] + [f'{K}/AC6502-{r}/Tools/work/extract' for r in ('ACE', 'COB', 'DEV', 'KIM', 'VCS')
                    if os.path.realpath(f'{K}/AC6502-{r}/Tools') != os.path.realpath(TOOLS)]
WORKERS = 8
_version = None


def version():
    global _version
    if _version is None:
        _version = plistlib.load(open(f'{APP}/Contents/Info.plist', 'rb'))['CFBundleShortVersionString']
    return _version


def _sha(path):
    try:
        return hashlib.sha1(open(path, 'rb').read()).hexdigest()
    except OSError:
        return 'missing'


def key(kind, files, *extra):
    h = hashlib.sha1(f'{kind}\0{version()}\0'.encode() + '\0'.join(map(str, extra)).encode())
    for f in files:
        h.update(b'\0' + _sha(f).encode())
    return f'{kind}/{h.hexdigest()}'


def find(k):
    """The stored result for a key, in any repository's store; None if there's none."""
    for s in STORES:
        p = os.path.join(s, k)
        if os.path.exists(p):
            return p
    return None


def _store(k, make):
    """make(tmp) writes the result to tmp (a file or a folder); it's moved into this repository's store whole."""
    p = find(k)
    if p:
        return p
    dest = os.path.join(STORE, k)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = f'{dest}.{os.getpid()}.{id(make)}.tmp'
    make(tmp)
    if not os.path.exists(tmp):
        raise RuntimeError(f'kicad.py: {k} made nothing')
    try:
        os.replace(tmp, dest)
    except OSError:          # a folder another process stored first
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def _run(args, **kw):
    r = subprocess.run(args, capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(f"{' '.join(args[:4])}… failed: {r.stderr.strip()[-500:]}")
    return r


def netlist(sch):
    pro = sch[:-len('.kicad_sch')] + '.kicad_pro'
    return _store(key('netlist', [sch, pro]), lambda t: _run([KC, 'sch', 'export', 'netlist', '-o', t, sch]))


def netlists(schs):
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as ex:
        return dict(zip(schs, ex.map(netlist, schs)))


def pcb_script(script, pcb):
    def make(t):
        open(t, 'w').write(_run([KPY, script, pcb]).stdout)
    return open(_store(key('pcbnew', [script, pcb], os.path.basename(script)), make)).read()


def drc(pcb, args=()):
    base = pcb[:-len('.kicad_pcb')]
    files = [pcb, base + '.kicad_sch', base + '.kicad_pro', base + '.kicad_dru']
    return open(_store(key('drc', files, *args), lambda t: _run([KC, 'pcb', 'drc', *args, '--format', 'json', '-o', t, pcb]))).read()


def gerbers(pcb, args=(), drill=False, drill_args=()):
    def make(t):
        os.makedirs(t)
        _run([KC, 'pcb', 'export', 'gerbers', *args, '-o', t + '/', pcb])
        if drill:
            _run([KC, 'pcb', 'export', 'drill', *drill_args, '-o', t + '/', pcb])
    return _store(key('gerbers', [pcb], *args, drill, *drill_args), make)


def models(pcb):
    """The repository's own 3D models a PCB shows (${KIPRJMOD} paths), which a render is kept by as well as the PCB: a
    model changed in Models/ (a module made again from its data) changes the picture with no change to the PCB.
    KiCad's library models change only with KiCad, whose version is in every key."""
    t = open(pcb, encoding='utf8', errors='surrogateescape').read()
    d = os.path.dirname(os.path.abspath(pcb))
    out = []
    for m in sorted(set(re.findall(r'\(model "\$\{KIPRJMOD\}/([^"]+)"', t))):
        f = os.path.normpath(os.path.join(d, m))
        if os.path.exists(f):
            out.append(f)
    return out


def render(pcb, args, like=None):
    """like, when given, stands for the PCB in the key: the board images give what a render shows of it, so a PCB
    changed only where no render looks (a part's supplier field, a UUID) reuses its render. Either way the key holds
    the repository's models the PCB shows (models())."""
    def make(t):
        _run([KC, 'pcb', 'render', *args, '-o', t + '.png', pcb])
        os.replace(t + '.png', t)
    ms = models(pcb)
    if like is None:
        return _store(key('render', [pcb] + ms, *args), make)
    have = find(key('render', [pcb] + ms, *args))     # this very file rendered already
    return _store(key('render-like', ms, hashlib.sha1(like.encode()).hexdigest(), *args),
                  (lambda t: shutil.copyfile(have, t)) if have else make)


def kept(kind, files, extra, fn):
    """Any slow result as JSON, kept the same way as KiCad's exports, by the content of what it's made from (give the
    script that makes it among files): the parts' bodies read from a STEP model, which take minutes on a large board."""
    def make(t):
        open(t, 'w').write(json.dumps(fn()))
    return json.loads(open(_store(key(kind, files, *extra), make)).read())


def parallel(fn, items):
    """fn over items in parallel, for warming many exports at once: [fn(item)], in order."""
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as ex:
        return list(ex.map(fn, items))


def _schematics(repos):
    return sorted(p for r in repos for p in glob.glob(f'{K}/AC6502-{r}/Hardware/*/Rev */*.kicad_sch'))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['netlist'] and len(a) == 2:
        print(netlist(os.path.abspath(a[1])))
    elif a[:1] == ['prefetch-netlists']:
        here = os.path.basename(os.path.dirname(TOOLS)).split('-')[-1]
        made = netlists(_schematics(['ACE', 'COB', 'DEV', 'KIM', 'VCS'] if '--all' in a else [here]))
        print(f'{len(made)} netlists')
    else:
        sys.exit(__doc__)
