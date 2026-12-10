#!/usr/bin/env python3
"""The printed build guides: one per computer for each revision line, at
Docs/Build Guide/Rev <rev>/<computer> Build Guide.pdf. forge makes each (guide(ctx)), from its module.

A guide is a module in this repository's Tools/data/build-notes/, named rev<line>.py (rev10.py, rev11.py). It defines
GUIDE, a dict:
  computer   'ACE'
  rev        '1.0'
  boards     [(repo, board, rev)]: every board the guide covers, in the order it lists them
  svgs       {key: (repo, board, rev)}: the boards its figures draw, exported as Tools/work/build-notes/<repo>/svg/<key>-F.svg
             and the rest (figs.py), with their parts and pads in figs.BOARDS[key]
and pages(G), which returns the guide's pages as HTML, written with guide.py's blocks and figs.py's figures. Modules in
that folder whose names start with '_' are its helpers, such as a computer's own figures.

Building needs KiCad (kicad-cli and its Python) and Google Chrome, which prints the HTML to PDF. Chrome stamps the
time into the PDF, so a guide whose pages come out the same keeps the PDF that's there (forge/same.py).
"""
import importlib.util, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
from common import K, KC, kicad  # noqa: E402
import figs  # noqa: E402
from guide import html as guide_html  # noqa: E402
sys.path.insert(0, os.path.join(TOOLS, 'forge'))

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'


def pcb_path(repo, board, rev):
    return f'{K}AC6502-{repo}/Hardware/{board}/Rev {rev}/{board}.kicad_pcb'

def load(repo, name):
    """A guide's module, under a name of its own, so two repositories' rev10.py never meet. Its helpers are imported
    by their own names, which carry the computer's (_ace_figs.py)."""
    d = f'{K}AC6502-{repo}/Tools/data/build-notes'
    if d not in sys.path:
        sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location(f'guide_{repo}_{name}', f'{d}/{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def out_path(repo, G):
    return f"{K}AC6502-{repo}/Docs/Build Guide/Rev {G['rev']}/{G['computer']} Build Guide.pdf"


def pcb_data(pcb):
    """pcb.py's JSON for a figure board: KiCad's Python run once per PCB content (forge/kicad.py)."""
    return json.loads(kicad.pcb_script(os.path.join(HERE, 'pcb.py'), pcb))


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


def guide(ctx):
    """forge make: one guide's PDF, from its module, its boards' PCBs and images, and the records it reads."""
    import same
    repo, name = ctx.repo, f"rev{ctx.values['line']}"
    mod = load(repo, name)
    G = {**mod.GUIDE, 'repo': repo}
    work = f'{K}AC6502-{repo}/Tools/work/build-notes'
    export(repo, G, work)
    pages = mod.pages(G)
    page = f'{work}/{name}.html'
    open(page, 'w', encoding='utf8').write(guide_html(G, pages))
    over = overflow(page)
    if over:
        raise SystemExit(f"{repo} {name}: " + '; '.join(f'page {i} runs {px} px into its footer' for i, px in over))
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--allow-file-access-from-files',
                        f'--user-data-dir={t}/chrome', f'--print-to-pdf={t}/out.pdf', '--virtual-time-budget=8000', f'file://{page}'],
                       capture_output=True)
        if not os.path.exists(f'{t}/out.pdf'):
            raise SystemExit(f'Chrome printed nothing for {page}')
        pdf = open(f'{t}/out.pdf', 'rb').read()
    rel = os.path.relpath(out_path(repo, G), ctx.root)
    return {rel: same.keep(ctx, rel, pdf, same.pdf_same)}
