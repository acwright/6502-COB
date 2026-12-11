"""Where things are, for every tool in Tools/.

Tools/ is the same in all five AC6502 KiCad repositories (AC6502-ACE, -COB, -DEV, -KIM and -VCS), apart from
Tools/data/, which holds this repository's own records, and any folder listed in sync.py as belonging to one
repository. The five repositories sit side by side in one folder, as GitHub clones them.

A tool acts on this repository by default. With --all it acts on all five, which must then be checked out beside this
one.

  ROOT    this repository                       K      the folder that holds the five, ending in '/'
  THIS    'COB' for AC6502-COB                    ALL    the five short names
  SCOPE   the repositories this run acts on: (THIS,), or ALL with --all

Data. Each repository's records live in its own Tools/data/*.json, keyed by repository ('COB|Board|1.0' or an
entry's "repo"), so a change to one board's records commits only that repository. load() merges every repository
checked out beside this one; save() writes each repository's share back, touching only files whose content changed.
Generated files go to Tools/work/, which git ignores.
"""
import os,sys,json,glob,re
# The owner's plans (KICAD.md, CAD.md, PLAN.md, TOOLING.md, BENCH.md, CONSISTENCY.md, the working folder 6502-WORKING
# they sit in, and their item numbers such as K33) live outside the repositories, so text a tool writes into a README,
# REVISIONS.md or BOM.md must never cite them.
PLAN_REF=re.compile(r'\b(?:KICAD|CAD|PLAN|TOOLING|BENCH|CONSISTENCY)\.md\b|\b6502-WORKING\b|\bK\d{1,2}[a-z]?\b')
TOOLS=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(TOOLS)
K=os.path.dirname(ROOT)+'/'
ALL=('ACE','COB','DEV','KIM','VCS')
THIS=os.path.basename(ROOT).split('-')[-1]
if THIS not in ALL: raise SystemExit(f'Tools/ must sit in one of AC6502-{"/".join(ALL)}, not in {ROOT}')
WORK=os.path.join(TOOLS,'work')
# KiCad's paths, and its exports made once per file content (forge/kicad.py): the one place either is named
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'forge'));import kicad;from kicad import KC,KPY,SHARED,MODELS
def present():
    """The five that are checked out beside this one, in the usual order."""
    return tuple(r for r in ALL if os.path.isdir(f'{K}AC6502-{r}/Hardware'))
def scope(argv=None):
    argv=sys.argv if argv is None else argv
    if '--all' in argv:
        missing=[r for r in ALL if r not in present()]
        if missing: raise SystemExit(f'--all needs every repository beside this one; missing: {", ".join("AC6502-"+r for r in missing)}')
        return ALL
    return (THIS,)
SCOPE=scope()
ALLFLAG=['--all'] if SCOPE==ALL else []   # pass on to a tool run as a subprocess
def repo_dir(r): return f'{K}AC6502-{r}'
def files(pattern,repos=None):
    """glob(pattern) inside each repository of the scope, sorted: files('Hardware/*/Rev */*.kicad_pcb')."""
    out=[]
    for r in (repos or SCOPE): out+=glob.glob(f'{K}AC6502-{r}/{pattern}')
    return sorted(out)
def repo_of(path):
    """'COB' for any path inside AC6502-COB."""
    p=os.path.abspath(path)
    for r in ALL:
        if p.startswith(f'{K}AC6502-{r}/'): return r
    return None

# --- data -----------------------------------------------------------------------------------------------------------
# How each data file splits by repository. 'sections': a dict of sections, each a dict or list keyed by repository
# (orders.json). 'flat': a dict keyed by repository. 'list': a list of entries, each with a "repo". Keys that start
# with '_' are notes about the file, kept in every copy.
DATA={'orders.json':'sections','offboard.json':'sections','assignment.json':'flat','bom.json':'flat',
      'tindie.json':'flat','jumpers.json':'list','bios.json':'list','audit.json':'list','cardedge.json':'sections','logos.json':'sections'}
GENERATED={'audit.json'}   # written by a tool into Tools/work/, never committed
def _path(r,name): return f'{K}AC6502-{r}/Tools/{"work" if name in GENERATED else "data"}/{name}'
def _key_repo(k): return k.split('|',1)[0]
def _share(obj,r,kind):
    if kind=='list': return [e for e in obj if e.get('repo')==r]
    if kind=='flat': return {k:v for k,v in obj.items() if k.startswith('_') or _key_repo(k)==r}
    out={}
    for s,v in obj.items():
        if s.startswith('_'): out[s]=v
        elif isinstance(v,dict): out[s]={k:x for k,x in v.items() if _key_repo(k)==r}
        elif isinstance(v,list): out[s]=[k for k in v if _key_repo(k)==r]
        else: out[s]=v
    return out
def load(name,repos=None):
    """One data file, merged across the repositories checked out here (or the ones named)."""
    kind=DATA[name];out=[] if kind=='list' else {}
    for r in (repos or present()):
        p=_path(r,name)
        if not os.path.exists(p):
            if name in GENERATED and r in SCOPE: raise SystemExit(f'{p} is missing: run Tools/revision-audit/audit.py{" --all" if len(SCOPE)>1 else ""} first')
            continue
        d=json.load(open(p,encoding='utf-8'))
        if kind=='list': out+=d
        elif kind=='flat': out.update(d)
        else:
            for s,v in d.items():
                if s.startswith('_') or not isinstance(v,(dict,list)): out.setdefault(s,v)
                elif isinstance(v,dict): out.setdefault(s,{}).update(v)
                else: out.setdefault(s,[]).extend(x for x in v if x not in out.get(s,[]))
    return out
def dumps(obj): return json.dumps(obj,indent=1,ensure_ascii=False)+'\n'
def save(name,obj,repos=None):
    """Write each repository's share of obj into its own file, where that changed. Returns the files written."""
    kind=DATA[name];wrote=[]
    for r in (repos or present()):
        p=_path(r,name);new=dumps(_share(obj,r,kind))
        old=open(p,encoding='utf-8').read() if os.path.exists(p) else None
        if old!=new:
            os.makedirs(os.path.dirname(p),exist_ok=True);open(p,'w',encoding='utf-8').write(new);wrote.append(p)
    return wrote


# Hardware/README.md holds the board-by-board detail and the tables bios/gen.py, jumpers/gen.py and offboard/gen.py
# write. Their text, much of it from Tools/data, is written as if from the repository's top, so it is rewritten here
# for a page one folder down: a path goes up a level, and an anchor that isn't on that page points at the README
# that has it (the front README, or a folder's).
HARDWARE_README = 'Hardware/README.md'
FOLDER_READMES = ('README.md', 'Firmware/README.md', 'Tests/README.md', 'CAD/README.md', 'Production/README.md',
                  'Libraries/README.md')


def hardware_readme(repo):
    return f'{K}AC6502-{repo}/{HARDWARE_README}'


def _slug(heading):
    h = re.sub(r'<[^>]+>', '', heading).strip().lower()
    return re.sub(r'[^\w\- ]', '', h).replace(' ', '-')


def anchors(text):
    """The anchors GitHub gives a Markdown page's headings (# headings and underlined ones)."""
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    heads = re.findall(r'^#{1,6}\s+(.+?)\s*#*\s*$', text, re.M)
    heads += [h for h in re.findall(r'^([^\n|\-\s][^\n]*)\n(?:=+|-+)[ \t]*$', text, re.M)]
    out, seen = set(), {}
    for h in heads:
        s = _slug(h); n = seen.get(s, 0); out.add(s if not n else f'{s}-{n}'); seen[s] = n + 1
    return out


def hardware_links(repo, text, page=''):
    """text's links, rewritten for Hardware/README.md, whose other content is page."""
    root = f'{K}AC6502-{repo}/'
    here = anchors(page + '\n' + text)
    def find(a):
        for f in FOLDER_READMES:
            p = root + f
            if os.path.exists(p) and a in anchors(open(p, encoding='utf-8').read()):
                return '../' + f
        return None
    def fix(m):
        target = m.group(1)
        if re.match(r'[a-z]+:', target) or target.startswith('../'): return m.group(0)
        if target.startswith('#'):
            if target[1:] in here: return m.group(0)
            f = find(target[1:])
            return f'({f}{target})' if f else m.group(0)
        return f'(../{target})'
    return re.sub(r'(?<=\])\(([^)\s]+)\)', fix, text)
