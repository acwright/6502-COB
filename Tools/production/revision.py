"""What forge makes from one board revision's KiCad files: four make kinds, each returning its files.

  production(ctx)   Production/<Board>/Rev X/: for a revision drawn and not yet ordered, the zip, bom.csv,
                    positions.csv, designators.csv and netlist.ipc, from the Fabrication Toolkit run headlessly on a
                    scratch copy (toolkit.py), with the same settings and plugin as its window, so both give the same
                    files (README.md). The plugin names the zip from the title block, as the window does; a zip under
                    an older name goes. For a revision made or ordered, only bom.csv: its zip is what JLCPCB received
                    and never changes.
  schematic_pdf(ctx)  Schematics/<Board>/Rev X/<Board>.pdf
  step(ctx)           CAD/Models/<Board>/Rev X/<Board>.step
  images(ctx)         CAD/Images/<Board>/Rev X/: Front and Back, fully populated; Front SMD and Back SMD, as it comes
                      from the factory, for a revision whose bom.csv has an LCSC Part #; Front PCB and Back PCB, the
                      bare board (board-images/render.py). An SMD pair a revision no longer has goes.

KiCad stamps the time into the zip's files and the PDF, OpenCASCADE orders a STEP model as it pleases, and an image
saved by another Pillow compresses differently, so the file that's there is kept when the new one is the same in all
else (forge/same.py).
"""
import glob, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
for p in (TOOLS, os.path.join(TOOLS, 'bom'), os.path.join(TOOLS, 'forge'), os.path.join(TOOLS, 'board-images')):
    if p not in sys.path:
        sys.path.insert(0, p)
from common import KC, KPY, MODELS  # noqa: E402
import same  # noqa: E402

ENV = dict(os.environ, KICAD10_3DMODEL_DIR=MODELS, KICAD9_3DMODEL_DIR=MODELS)
NEED = ['bom.csv', 'positions.csv', 'designators.csv', 'netlist.ipc']


def _run(*c, **k):
    x = subprocess.run(c, capture_output=True, text=True, env=ENV, **k)
    if x.returncode:
        raise RuntimeError(f'failed: {" ".join(map(str, c[:4]))}…\n{x.stdout[-800:]}\n{x.stderr[-800:]}')
    return x


def _paths(ctx):
    b, r = ctx.values['board'], ctx.values['rev']
    src = ctx.path(f'Hardware/{b}/Rev {r}')
    return b, r, src, f'{src}/{b}.kicad_pcb', f'{src}/{b}.kicad_sch'


def production(ctx):
    from apply import status, gen_bom
    b, r, src, pcb, _ = _paths(ctx)
    pd = f'Production/{b}/Rev {r}'
    if status(ctx.repo, b, r) != 'drawn':
        # the zip is what JLCPCB received and never changes; bom.csv is BOM data, so it follows the PCB
        if not os.path.exists(ctx.path(f'{pd}/bom.csv')):
            return {}
        return {f'{pd}/bom.csv': gen_bom(open(pcb, encoding='utf-8', newline='').read()).encode()}
    with tempfile.TemporaryDirectory() as tmp:
        t = f'{tmp}/Hardware/{b}/Rev {r}'
        shutil.copytree(src, t)
        for d in ('Libraries', 'Models'):
            if os.path.exists(ctx.path(d)):
                os.symlink(ctx.path(d), f'{tmp}/{d}')
        _run(KPY, os.path.join(HERE, 'toolkit.py'), f'{t}/{b}.kicad_pcb')
        out = f'{t}/production'
        made = sorted(os.listdir(out))
        zips = [n for n in made if n.endswith('.zip')]
        if len(zips) != 1 or any(n not in made for n in NEED):
            raise RuntimeError(f'toolkit wrote {made}')
        files = {f'{pd}/{n}': open(f'{out}/{n}', 'rb').read() for n in NEED}
        z = f'{pd}/{zips[0]}'
        files[z] = same.keep(ctx, z, open(f'{out}/{zips[0]}', 'rb').read(), same.zip_same)
    for old in glob.glob(ctx.path(f'{pd}/*.zip')):
        rel = os.path.relpath(old, ctx.root)
        if rel != z:
            files[rel] = None     # renamed with the title block: the old name goes
    return files


def schematic_pdf(ctx):
    b, r, _, _, sch = _paths(ctx)
    rel = f'Schematics/{b}/Rev {r}/{b}.pdf'
    with tempfile.TemporaryDirectory() as tmp:
        _run(KC, 'sch', 'export', 'pdf', '-o', f'{tmp}/{b}.pdf', sch)
        return {rel: same.keep(ctx, rel, open(f'{tmp}/{b}.pdf', 'rb').read(), same.pdf_same)}


def step(ctx):
    b, r, _, pcb, _ = _paths(ctx)
    rel = f'CAD/Models/{b}/Rev {r}/{b}.step'
    with tempfile.TemporaryDirectory() as tmp:
        _run(KC, 'pcb', 'export', 'step', '--subst-models', '--force', '-o', f'{tmp}/{b}.step', pcb)
        return {rel: same.keep(ctx, rel, open(f'{tmp}/{b}.step', 'rb').read(), same.step_same)}


def images(ctx):
    import render
    b, r = ctx.values['board'], ctx.values['rev']
    with tempfile.TemporaryDirectory() as tmp:
        render.one(ctx.repo, b, r, tmp)
        out = {}
        for n in render.NAMES:
            rel = f'CAD/Images/{b}/Rev {r}/{n}.png'
            f = f'{tmp}/{n}.png'
            out[rel] = same.keep(ctx, rel, open(f, 'rb').read(), same.png_same) if os.path.exists(f) else None
        return out
