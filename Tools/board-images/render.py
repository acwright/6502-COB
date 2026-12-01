#!/usr/bin/env python3
"""Front and back images of a board revision, all made the same way: forge builds them (production/revision.py:images).

  one(repo, board, rev, out)   writes Front.png and Back.png (white background) and Front Transparent.png and
                               Back Transparent.png into out, for CAD/Images/<Board>/Rev X/. Each render uses a temporary copy of the project: the copy gets a stackup with
black solder mask and white silk, as every board is made, over FR4 in its own pale colour, which shows wherever
there is no mask, such as a card's tab. The real KiCad files aren't touched.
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
def fit(img):
    box=img.getchannel('A').getbbox()
    if not box: raise SystemExit('empty render')
    b=img.crop(box);W,H=CANVAS;mw=int(W*MARGIN);s=min((W-2*mw)/b.width,(H-2*mw)/b.height)
    b=b.resize((max(1,round(b.width*s)),max(1,round(b.height*s))),Image.LANCZOS)
    o=Image.new('RGBA',CANVAS,(0,0,0,0));o.paste(b,((W-b.width)//2,(H-b.height)//2));return o
def one(repo,board,rev,out):
    root=BASE+'6502-'+repo;src=f'{root}/Hardware/{board}/Rev {rev}';d=tempfile.mkdtemp(prefix='render-')
    try:
        h=f'{d}/Hardware/x/y';os.makedirs(d+'/Hardware/x');shutil.copytree(src,h,ignore=shutil.ignore_patterns('*-backups','production','*.step'))
        for l in('Libraries','Models'):
            if os.path.exists(f'{root}/{l}'): os.symlink(f'{root}/{l}',f'{d}/{l}')
        if os.path.exists(f'{root}/CAD'): os.symlink(f'{root}/CAD',f'{d}/CAD')
        p=f'{h}/{board}.kicad_pcb';t=open(p,encoding='utf8',errors='surrogateescape',newline='').read();open(p,'w',encoding='utf8',errors='surrogateescape',newline='').write(with_stackup(t))
        dest=out;os.makedirs(dest,exist_ok=True)
        for side,name in(('top','Front'),('bottom','Back')):
            # KiCad's render, made once per content of the PCB as staged here (forge/kicad.py)
            try: raw=kicad.render(p,('--side',side,'--width',str(RENDER[0]),'--height',str(RENDER[1]),'--quality','basic','--background','transparent','--use-board-stackup-colors','--zoom','1.0'),like=visible(open(p,encoding='utf8',errors='surrogateescape',newline='').read()))
            except RuntimeError as e: raise SystemExit(f'{board} {rev} {side}: {e}')
            im=fit(Image.open(raw).convert('RGBA'))
            im.save(f'{dest}/{name} Transparent.png',optimize=True)
            w=Image.new('RGBA',CANVAS,'white');w.alpha_composite(im);w.convert('RGB').save(f'{dest}/{name}.png',optimize=True)
    finally: shutil.rmtree(d,ignore_errors=True)
def visible(t):
    """What an image shows: the PCB without UUIDs, supplier fields, the placement's rotation offset (hidden, like them;
    Tools/production/rotations.json; taken out with its line, so a board's stamp is the same with it or without it), the
    title block (drawing-sheet text, which no render shows) and the plot output folder: KiCad's render is kept by
    this, so a PCB changed only where no render shows reuses it (forge/kicad.py)."""
    import hashlib
    return hashlib.sha1(re.sub(r'\(uuid "[^"]*"\)|\(outputdirectory "[^"]*"\)|\(property "(?:Digikey|Mouser|Jameco|LCSC|Other)"[\s\S]*?\n\t\t\)|\n\t\t\(property "FT Rotation Offset"[\s\S]*?\n\t\t\)|\n\t\(title_block\n[\s\S]*?\n\t\)','',t).encode()).hexdigest()
