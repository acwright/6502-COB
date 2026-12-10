#!/usr/bin/env python3
"""Front and back images of a board revision, all made the same way: forge makes them (production/revision.py:images).

  one(repo, board, rev, out)   writes the images into out, for CAD/Images/<Board>/Rev X/, all on a white background,
                               the board in three states:
                                 Front.png and Back.png          fully populated: every part fitted
                                 Front SMD.png and Back SMD.png  as it comes from the factory: only the parts JLCPCB
                                                                 fits; only for a revision that has any (factory())
                                 Front PCB.png and Back PCB.png  bare: no parts at all
  factory(bom)                 the designators JLCPCB fits: those of the production bom.csv's rows with an LCSC Part #;
                               none when there's no bom.csv

Each render uses a temporary copy of the project: the copy gets a stackup with black solder mask and white silk, as
every board is made, over FR4 in its own pale colour, which shows wherever there is no mask, such as a card's tab. For
the other two states the copy then loses 3D models (models()): first all but the factory-fitted parts' own models (so
not a memory card in its socket), then every one, so the bare board shows only what the board house makes: mask, silk,
copper, pads, holes, the edge and any tab. All three are rendered with the same camera and lighting, and cropped and
scaled by the box of the fully populated board, so each SMD and PCB image lines up with its Front or Back image pixel
for pixel. The real KiCad files aren't touched.
"""
import os,re,shutil,sys,tempfile
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))));from common import kicad
from common import K as BASE
CANVAS=(2400,1600)     # every image is this size
MARGIN=0.06            # empty space around the board, as a fraction of the canvas
RENDER=(4800,3200)     # rendered larger, then scaled down for clean edges
FINISH=os.environ.get('BOARD_FINISH','HAL lead-free')
MASK='#0C0C0CF4'       # just under opaque: black, with the traces faintly visible, as on the real boards
STACKUP='''(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "%s") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (color "FR4 natural") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "%s") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
\t\t\t(copper_finish "%s")
\t\t\t(dielectric_constraints no)
\t\t)
\t''' % (MASK,MASK,FINISH)
def block_end(t,i):
    d=0;j=i
    while True:
        c=t[j]
        if c=='"':
            j+=1
            while t[j]!='"': j+=2 if t[j]=='\\' else 1
        elif c=='(':d+=1
        elif c==')':
            d-=1
            if d==0:return j+1
        j+=1
def with_stackup(t):
    m=re.search(r'\(stackup\b',t)
    if m: return t[:m.start()]+STACKUP.rstrip()+t[block_end(t,m.start()):]
    m=re.search(r'\(setup\b\s*',t)
    if not m: raise SystemExit('no setup block')
    return t[:m.end()]+STACKUP+t[m.end():]
NAMES=('Front','Back','Front SMD','Back SMD','Front PCB','Back PCB')
def factory(bom):
    import csv
    if not os.path.exists(bom): return set()
    return {d.strip() for r in csv.DictReader(open(bom,encoding='utf-8-sig',newline='')) if (r.get('LCSC Part #') or '').strip()
            for d in r['Designator'].split(',') if d.strip()}
def footprints(t):
    """[(start, end, reference)] of each footprint in a PCB's text."""
    out=[]
    for m in re.finditer(r'\n\t\(footprint "',t):
        s=m.start()+1;e=block_end(t,s);r=re.search(r'\(property "Reference" "([^"]*)"',t[s:e])
        out.append((s,e,r.group(1) if r else ''))
    return out
def _strip(t,first=0):
    """t with its (model …) blocks taken out, each with its line, all but the first `first` of them."""
    for m in reversed(list(re.finditer(r'\n[ \t]*\(model "',t))[first:]):
        t=t[:m.start()]+t[block_end(t,m.end()-len('(model "')):]
    return t
def models(t,keep=()):
    """The PCB with 3D models only on the footprints whose references are in keep, and on each only its first, the
    part's own: a model after it was added for the board in use (Tools/cad: a card in its socket), which the factory
    doesn't fit. With no keep, none at all."""
    for s,e,r in reversed(footprints(t)):
        t=t[:s]+_strip(t[s:e],1 if r in keep else 0)+t[e:]
    return t
def fit(img,box=None):
    """img cropped to box (by default what it shows) and scaled into the canvas; and the box, to frame another render
    of the same view the same way."""
    box=box or img.getchannel('A').getbbox()
    if not box: raise SystemExit('empty render')
    b=img.crop(box);W,H=CANVAS;mw=int(W*MARGIN);s=min((W-2*mw)/b.width,(H-2*mw)/b.height)
    b=b.resize((max(1,round(b.width*s)),max(1,round(b.height*s))),Image.LANCZOS)
    o=Image.new('RGBA',CANVAS,(0,0,0,0));o.paste(b,((W-b.width)//2,(H-b.height)//2));return o,box
def on_white(im,path):
    w=Image.new('RGBA',CANVAS,'white');w.alpha_composite(im);w.convert('RGB').save(path,optimize=True)
def one(repo,board,rev,out):
    root=BASE+'AC6502-'+repo;src=f'{root}/Hardware/{board}/Rev {rev}';d=tempfile.mkdtemp(prefix='render-')
    try:
        h=f'{d}/Hardware/x/y';os.makedirs(d+'/Hardware/x');shutil.copytree(src,h,ignore=shutil.ignore_patterns('*-backups','production','*.step'))
        for l in('Libraries','Models'):
            if os.path.exists(f'{root}/{l}'): os.symlink(f'{root}/{l}',f'{d}/{l}')
        if os.path.exists(f'{root}/CAD'): os.symlink(f'{root}/CAD',f'{d}/CAD')
        p=f'{h}/{board}.kicad_pcb';t=with_stackup(open(p,encoding='utf8',errors='surrogateescape',newline='').read())
        dest=out;os.makedirs(dest,exist_ok=True);boxes={}
        def raw(side,text):
            # KiCad's render, made once per content of the PCB as staged here (forge/kicad.py)
            open(p,'w',encoding='utf8',errors='surrogateescape',newline='').write(text)
            try: return Image.open(kicad.render(p,('--side',side,'--width',str(RENDER[0]),'--height',str(RENDER[1]),'--quality','basic','--background','transparent','--use-board-stackup-colors','--zoom','1.0'),like=visible(text))).convert('RGBA')
            except RuntimeError as e: raise SystemExit(f'{board} {rev} {side}: {e}')
        for side,name in(('top','Front'),('bottom','Back')):
            im,boxes[side]=fit(raw(side,t))
            on_white(im,f'{dest}/{name}.png')
        fitted=factory(f'{root}/Production/{board}/Rev {rev}/bom.csv')
        # the other states, framed by the box of the fully populated board
        for state,keep in(('SMD',fitted),('PCB',())):
            if state=='SMD' and not fitted: continue
            s=models(t,keep)
            for side,name in(('top','Front'),('bottom','Back')):
                on_white(fit(raw(side,s),boxes[side])[0],f'{dest}/{name} {state}.png')
    finally: shutil.rmtree(d,ignore_errors=True)
def visible(t):
    """What an image shows: the PCB without UUIDs, supplier fields, the placement's rotation offset (hidden, like them;
    Tools/production/rotations.json; taken out with its line, so a board's stamp is the same with it or without it), the
    title block (drawing-sheet text, which no render shows) and the plot output folder: KiCad's render is kept by
    this, so a PCB changed only where no render shows reuses it (forge/kicad.py)."""
    import hashlib
    return hashlib.sha1(re.sub(r'\(uuid "[^"]*"\)|\(outputdirectory "[^"]*"\)|\(property "(?:Digikey|Mouser|Jameco|LCSC|Other)"[\s\S]*?\n\t\t\)|\n\t\t\(property "FT Rotation Offset"[\s\S]*?\n\t\t\)|\n\t\(title_block\n[\s\S]*?\n\t\)','',t).encode()).hexdigest()
