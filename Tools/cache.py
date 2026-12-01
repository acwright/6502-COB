"""A result cache for the slow checks, keyed by the bytes of every file a result depends on.

A result is reused only while every input file, the checking script's own source and the KiCad version are
byte-for-byte the same, so a cached answer is the answer a fresh run would give. Delete cache.json, or pass
--no-cache to derived-check.py or audit.py, to recompute everything.

Each repository keeps its own Tools/work/cache.json, and a lookup reads all five: a key is the inputs' bytes and the
script's (the same in every repository, sync.py sees to that), so a result one repository's run saved is good in any
other's. Without that, a --all run from a repository that hadn't run --all lately recomputed the other four's results,
the revision audit's DRC on every board among them (minutes, not seconds). A run saves only what it computed itself,
into its own repository's file."""
import os,json,hashlib,subprocess,sys
H=os.path.dirname(os.path.abspath(__file__));FILE=os.path.join(H,'work','cache.json')
_K=os.path.dirname(os.path.dirname(H))   # the folder that holds the five repositories
SIBLINGS=[f'{_K}/6502-{r}/Tools/work/cache.json' for r in ('ACE','COB','DEV','KIM','VCS')
          if os.path.realpath(f'{_K}/6502-{r}/Tools/work/cache.json')!=os.path.realpath(FILE)]
sys.path.insert(0,os.path.join(H,'forge'));import kicad;from kicad import KC
def kicad_version():
    """KiCad's version, read from its Info.plist (forge/kicad.py): the same string kicad-cli version prints, without
    starting it."""
    return kicad.version()
def digest(*paths,extra=''):
    h=hashlib.sha1(extra.encode())
    for p in paths:
        h.update(p.encode())
        try: h.update(open(p,'rb').read())
        except OSError: h.update(b'<missing>')
    return h.hexdigest()
class Cache:
    def __init__(self,name,script):
        self.off='--no-cache' in sys.argv;self.name=name
        self.salt=hashlib.sha1(open(script,'rb').read()).hexdigest()+kicad_version()
        self.d={};self.new={};self.hits=self.misses=0
        # the other repositories' results first, so this repository's own win where both have a key
        for f in sorted(SIBLINGS)+[FILE]:
            try: self.d.update(json.load(open(f)).get(name,{}))
            except (OSError,ValueError): pass
    def get(self,key,fn):
        """fn() computes the value when the key is new; values must be JSON."""
        k=hashlib.sha1((self.salt+key).encode()).hexdigest()
        if not self.off and k in self.d: self.hits+=1;return self.d[k]
        self.misses+=1;v=fn();self.d[k]=v;self.new[k]=v;return v
    def save(self):
        """Merges this cache's results into the file under a lock, so checks run in parallel don't lose each other's."""
        import fcntl
        os.makedirs(os.path.dirname(FILE),exist_ok=True)
        with open(FILE+'.lock','w') as lk:
            fcntl.flock(lk,fcntl.LOCK_EX)
            try: cur=json.load(open(FILE))
            except (OSError,ValueError): cur={}
            mine=cur.setdefault(self.name,{});mine.update(self.new);self.d.update(mine)
            tmp=f'{FILE}.{os.getpid()}.tmp';json.dump(cur,open(tmp,'w'));os.replace(tmp,FILE)
