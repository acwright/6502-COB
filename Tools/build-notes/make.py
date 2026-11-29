#!/usr/bin/env python3
"""Builds the printed build guides: one per computer for each revision line, at
Docs/Build Guide/Rev <rev>/<computer> Build Guide.pdf.

  make.py              build this repository's guides that are out of date (or every repository's with --all)
  make.py --force      build them all, current or not
  make.py --check      build nothing: exit 1 if a guide is missing or out of date. derived-check.py runs it

A guide is a module in this repository's Tools/data/build-notes/, named rev<line>.py (rev10.py, rev11.py). It defines
GUIDE, a dict:
  computer   'ACE'
  rev        '1.0'
  boards     [(repo, board, rev)]: every board the guide covers, in the order it lists them
  svgs       {key: (repo, board, rev)}: the boards its figures draw, exported as Tools/work/build-notes/<repo>/svg/<key>-F.svg
             and the rest (figs.py), with their parts and pads in figs.BOARDS[key]
and pages(G), which returns the guide's pages as HTML, written with guide.py's blocks and figs.py's figures. Modules in
that folder whose names start with '_' are its helpers, such as a computer's own figures.

Out of date means: the digest of everything a guide was built from (the shared tools here, the guide's folder, the
PCBs it names and the images it shows) differs from the one Tools/data/build-notes/built.json keeps for it, or a record
it read (a jumper table, a board's label) now gives other rows than it gave then.
Building needs KiCad (kicad-cli and its Python) and Google Chrome, which prints the HTML to PDF.
"""
import hashlib, importlib.util, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
from common import K, KC, KPY, SCOPE  # noqa: E402
import figs, guide  # noqa: E402

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
REQUIRED = ('rev10', 'rev11')   # a guide for each revision line, even one with no hand work (owner)


def rel(p):
    """A path as the digest records it: from the folder that holds the five repositories, so every checkout agrees.
    The shared tools here are the same bytes in all five, so they are recorded by their place in Tools/, whichever
    repository's copy ran."""
    if os.path.abspath(p).startswith(HERE + os.sep):
        return 'Tools/build-notes/' + os.path.relpath(p, HERE)
    return os.path.relpath(p, K)


def sha(paths):
    h = hashlib.sha1()
    for p in sorted(set(paths), key=rel):
        h.update(rel(p).encode())
        h.update(open(p, 'rb').read() if os.path.exists(p) else b'<missing>')
    return h.hexdigest()


def pcb_path(repo, board, rev):
    return f'{K}6502-{repo}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'


def guides(repo):
    d = f'{K}6502-{repo}/Tools/data/build-notes'
    return sorted(f[:-3] for f in os.listdir(d) if f.startswith('rev') and f.endswith('.py')) if os.path.isdir(d) else []


def load(repo, name):
    """A guide's module, under a name of its own, so two repositories' rev10.py never meet. Its helpers are imported
    by their own names, which carry the computer's (_ace_figs.py)."""
    d = f'{K}6502-{repo}/Tools/data/build-notes'
    if d not in sys.path:
        sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location(f'guide_{repo}_{name}', f'{d}/{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def static_inputs(repo, G):
    d = f'{K}6502-{repo}/Tools/data/build-notes'
    shared = [os.path.join(HERE, f) for f in sorted(os.listdir(HERE)) if f.endswith('.py')]
    own = [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith('.py')]
    pcbs = [pcb_path(*b) for b in G['boards']] + [pcb_path(*b) for b in G.get('svgs', {}).values()]
    return shared + own + pcbs


def out_path(repo, G):
    return f"{K}6502-{repo}/Docs/Build Guide/Rev {G['rev']}/{G['computer']} Build Guide.pdf"


def built(repo):
    p = f'{K}6502-{repo}/Tools/data/build-notes/built.json'
    return (json.load(open(p)) if os.path.exists(p) else {}), p


def pcb_data(pcb):
    from cache import Cache, digest
    c = Cache('build-notes', os.path.join(HERE, 'pcb.py'))

    def run():
        x = subprocess.run([KPY, os.path.join(HERE, 'pcb.py'), pcb], capture_output=True, text=True)
        if x.returncode:
            raise SystemExit(f'pcb.py failed on {pcb}:\n{x.stderr[-1500:]}')
        return json.loads(x.stdout)
    v = c.get('pcb ' + digest(pcb), run)
    c.save()
    return v


def export(repo, G, work):
    """Each figure board's SVGs into work/svg/, and its parts into figs.BOARDS."""
    os.makedirs(f'{work}/svg', exist_ok=True)
    figs.SVGDIR = f'{work}/svg'
    figs.BOARDS.clear()
    with tempfile.TemporaryDirectory() as t:
        for key, b in G.get('svgs', {}).items():
            pcb = pcb_path(*b)
            bare = f'{t}/{key}.kicad_pcb'
            subprocess.run(['python3', os.path.join(HERE, 'strip_models.py'), pcb, bare], check=True)
            for s in 'FB':
                m = ['--mirror'] if s == 'B' else []
                for suffix, layers in (('', f'{s}.Silkscreen,{s}.Mask,Edge.Cuts'), ('-cu', f'{s}.Cu,{s}.Silkscreen,Edge.Cuts')):
                    subprocess.run([KC, 'pcb', 'export', 'svg', '--mode-single', '--black-and-white', '--exclude-drawing-sheet',
                                    '--page-size-mode', '2', *m, '--layers', layers, '-o', f'{work}/svg/{key}-{s}{suffix}.svg', bare],
                                   check=True, capture_output=True)
            d = pcb_data(pcb)
            bx = d['box']
            figs.BOARDS[key] = {'cx': (bx[0] + bx[2]) / 2, 'cy': (bx[1] + bx[3]) / 2, 'parts': {p['ref']: p for p in d['parts']}}


def overflow(page):
    """[(page number, px)] for every page whose content runs into its footer, as Chrome lays it out."""
    import re
    with tempfile.TemporaryDirectory() as t:
        x = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--allow-file-access-from-files', f'--user-data-dir={t}/chrome',
                            '--window-size=816,1056', '--virtual-time-budget=8000', '--dump-dom', f'file://{page}'],
                           capture_output=True, text=True)
    if 'data-fit="done"' not in x.stdout:
        raise SystemExit(f'Chrome did not lay out {page}')
    pages = re.findall(r'<div class="page"( data-over="(\d+)")?', x.stdout)
    return [(i + 1, int(px)) for i, (_, px) in enumerate(pages) if px]


def build(repo, name):
    mod = load(repo, name)
    G = {**mod.GUIDE, 'repo': repo}
    work = f'{TOOLS}/work/build-notes/{repo}'
    export(repo, G, work)
    guide.INPUTS.clear()
    guide.CALLS.clear()
    pages = mod.pages(G)
    html = guide.html(G, pages)
    page = f'{work}/{name}.html'
    open(page, 'w', encoding='utf8').write(html)
    over = overflow(page)
    if over:
        raise SystemExit(f"{repo} {name}: " + '; '.join(f'page {i} runs {px} px into its footer' for i, px in over))
    out = out_path(repo, G)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--allow-file-access-from-files',
                        f'--user-data-dir={t}/chrome', f'--print-to-pdf={t}/out.pdf', '--virtual-time-budget=8000', f'file://{page}'],
                       capture_output=True)
        if not os.path.exists(f'{t}/out.pdf'):
            raise SystemExit(f'Chrome printed nothing for {page}')
        shutil.move(f'{t}/out.pdf', out)
    return G, len(pages), static_inputs(repo, G) + guide.INPUTS


def recall(c):
    """Does a record a guide read still give what it gave then?"""
    n = len(guide.CALLS)
    getattr(guide, c['fn'])([tuple(a) for a in c['args']])
    now = guide.CALLS[n]['sha1']
    del guide.CALLS[n:]
    return now == c['sha1']


def main():
    check, force = '--check' in sys.argv, '--force' in sys.argv
    bad = 0
    for repo in SCOPE:
        record, rp = built(repo)
        names = guides(repo)
        for need in REQUIRED:
            if need not in names:
                print(f'{repo}: no Tools/data/build-notes/{need}.py: every computer has a guide for each revision line')
                bad += 1
        for name in names:
            mod = load(repo, name)
            G = mod.GUIDE
            out = out_path(repo, G)
            entry = record.get(name)
            current = (entry and os.path.exists(out) and sha(static_inputs(repo, G) + [K + p for p in entry['read']]) == entry['sha1']
                       and all(recall(c) for c in entry.get('calls', [])))
            if check:
                if not current:
                    print(f"{repo}: {os.path.relpath(out, K + '6502-' + repo)} is out of date: run Tools/build-notes/make.py")
                    bad += 1
                continue
            if current and not force:
                continue
            G, n, inputs = build(repo, name)
            read = sorted({rel(p) for p in guide.INPUTS})
            calls = []
            for c in guide.CALLS:
                if c not in calls:
                    calls.append(c)
            record[name] = {'pdf': os.path.relpath(out, f'{K}6502-{repo}'), 'pages': n, 'read': read, 'calls': calls,
                            'sha1': sha(static_inputs(repo, G) + [K + p for p in read])}
            print(f"{repo}: wrote {record[name]['pdf']}, {n} pages")
        for gone in set(record) - set(names):
            del record[gone]
        if not check and names:
            json.dump(record, open(rp, 'w'), indent=1, sort_keys=True)
            open(rp, 'a').write('\n')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
