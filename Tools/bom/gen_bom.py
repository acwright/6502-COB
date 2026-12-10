#!/usr/bin/env python3
"""BOM.md and the Digi-Key and Mouser cart files of a repository, from its PCB files, assignment.json, catalogue.json,
rules.json and Tools/data/bom.json. forge makes them (bom(ctx)); gen_bom.py [--all] writes them directly."""
import re,os,sys,glob,json,csv,io,math,collections,urllib.parse
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','revision-audit'));import labels
from apply import footprints,props,fp_ref,silk_value,FIT,DNP_REF,H,K,C,O,status,RULES,BOMDATA
from common import load,SCOPE
A=load('assignment.json');AUD={(r['repo'],r['board'],r['rev']):r for r in load('audit.json')}
TEST=O.get('tested',{});REP=json.load(open(H+'/known-values.json')) if os.path.exists(H+'/known-values.json') else []
JAM=RULES['jameco_urls']
def nat(s): return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)',s)]
def ranges(R):
    R=sorted(set(R),key=nat);out=[];i=0
    while i<len(R):
        m=re.fullmatch(r'([A-Za-z_]+)(\d+)',R[i]);j=i
        if m:
            while j+1<len(R):
                n=re.fullmatch(r'([A-Za-z_]+)(\d+)',R[j+1])
                if n and n.group(1)==m.group(1) and int(n.group(2))==int(m.group(2))+(j+1-i): j+=1
                else: break
        out.append(R[i] if j==i else (f'{R[i]}, {R[j]}' if j==i+1 else f'{R[i]}–{R[j]}'));i=j+1
    return ', '.join(out)
def L_dk(p): return f"[{p}](https://www.digikey.com/en/products/filter?keywords={urllib.parse.quote(p,safe='')})" if p else ''
def L_mo(p): return f"[{p}](https://www.mouser.com/ProductDetail/{urllib.parse.quote(p,safe='-')})" if p else ''
def L_lc(p): return f"[{p}](https://www.lcsc.com/search?q={p})" if p else ''
def L_ot(o):
    if not o: return ''
    if not o.startswith('http'): return o
    u=urllib.parse.urlparse(o);h=u.netloc.replace('www.','');n=RULES['shops'].get(h,h)
    # A through-hole part the builder buys from LCSC keeps its number here, not in the catalogue's lcsc: that one becomes
    # the KiCad LCSC field, which puts the part in the JLCPCB bom.csv for the factory to fit. It reads as an lcsc one does.
    q=urllib.parse.parse_qs(u.query).get('q')
    if h=='lcsc.com' and q: return 'LCSC '+L_lc(q[0])
    return f'[{n}]({o})'
def other_cell(e):
    c=[]
    if e.get('jameco'): c.append(f"[Jameco {e['jameco']}]({JAM.get(e['jameco'],'https://www.jameco.com/z/'+e['jameco'])})")
    if e.get('lcsc'): c.append('LCSC '+L_lc(e['lcsc']))
    if e.get('other'): c.append(L_ot(e['other']))
    return '; '.join(c)
def part_name(e,fb=None):
    if e.get('mpn'):
        m=e.get('mfr') or '';m=RULES['makers'].get(m,m)
        return (m+' '+e['mpn']).strip()
    return (e.get('desc') or e['id']).split('|')[0]
STRIP=re.compile(r'pinheader-([12])x(\d+)-2\.54-vertical')
# Machined round pins for a DIP plug, cut from one strip: a footprint's pins are counted from its name (DIP-28 ...)
MACHINED=re.compile(r'pinstrip-machined-1x(\d+)-2\.54');MPINS={}
SOCK=re.compile(r'^DIP-(\d+)_W([\d.]+)mm_Socket');ZIF=re.compile(r'^DIP_Socket-(\d+)_')
# each revision's rows, notes and strips the PCB can't hold, from Tools/data/bom.json
def _per(field,f=lambda v:v):
    return {tuple(k.split('|')):f(v[field]) for k,v in BOMDATA.items() if field in v}
EXTRA=_per('extra',lambda rows:[(x['part'],x['digikey'],x['mouser'],x['qty'],x['refs'],x['other']) for x in rows])
SKIP=_per('skip',set);EXTRA_NOTE=_per('note');EXTRA_STRIP=_per('strip')
REF_NOTE={(*k,ref):t for k,v in _per('notes').items() for ref,t in v.items()}
REF_ISSUE={(*k,ref):t for k,v in _per('issues').items() for ref,t in v.items()}
# Shunts, from Tools/data/jumpers.json: one row per revision, for every header a builder fits a shunt on; the part is the
# catalogue's "shunt-2.54"
def _shunts():
    S=C['shunt-2.54'];row=(f"Shunt, 2.54 mm, white: {part_name(S)}",S['digikey'],S['mouser'])
    acc=collections.OrderedDict()
    for e in load('jumpers.json'):
        if not e.get('shunts'): continue
        ref=[r for r in e['refs'] if r.startswith('J') and not r.startswith('JP')][0]
        for rev in e['revs']:
            n,refs=acc.get((e['repo'],e['board'],rev),(0,[]));acc[(e['repo'],e['board'],rev)]=(n+e['shunts'],refs+[ref])
    for k,(n,refs) in acc.items():
        EXTRA[k]=[x for x in EXTRA.get(k,[]) if not x[0].startswith('Shunt')]+[(*row,n,', '.join(sorted(refs,key=nat)),'')]
_shunts()
def rev_rows(repo,board,rev,path):
    t=open(path,encoding='utf-8',newline='').read();rows=collections.OrderedDict();socks=collections.defaultdict(list);dnp=[];pins=collections.Counter();MPINS[(repo,board,rev)]=0
    for s,e in footprints(t):
        b=t[s:e];ref=fp_ref(b);i=A.get(f'{repo}|{board}|{rev}|{ref}')
        if not i: continue
        P={n:v.replace('\\"','"') for n,v,_,_ in props(b,'\t\t')};at=re.search(r'\n\t\t\(attr ([^)]*)\)',b);a=at.group(1).split() if at else [];name=re.match(r'\n\t\(footprint "([^"]*)"',b).group(1).split(':')[-1]
        if 'dnp' in a: dnp.append((ref,P.get('Value','')));continue
        skip=ref in SKIP.get((repo,board,rev),())
        m=SOCK.match(name);z=ZIF.match(name)
        if m:
            n,w=m.group(1),float(m.group(2));sid=f"socket-dip-{n}"+(('-w7' if w<8 else '-w15') if n in('24','28','32','40') else '')
            socks[(sid,f"IC socket, {n}-pin, {'0.3' if w<8 else '0.6'} in")].append(ref)
        elif z: socks[(f'socket-zif-{z.group(1)}',f'{z.group(1)}-pin ZIF socket, or an ordinary {z.group(1)}-pin socket')].append(ref)
        if skip: dnp.append((ref,'SKIP'));continue
        st=STRIP.fullmatch(i)
        if st: pins[st.group(1)]+=int(st.group(2))
        if MACHINED.fullmatch(i): MPINS[(repo,board,rev)]+=int(re.match(r'DIP-(\d+)',name).group(1))
        val='Keyswitch' if i=='keyswitch-mx' else P.get('Value','')
        k=f'{repo}|{board}|{rev}|{ref}'
        if k in FIT and silk_value(b): val=f"10k (the silk says {P.get('Value','')})"
        presold='smd' in a and bool(P.get('LCSC'))
        rows.setdefault((i,val),dict(id=i,val=val,refs=[],presold=presold))['refs'].append(ref)
    R=sorted(rows.values(),key=lambda r:nat(sorted(r['refs'],key=nat)[0]))
    return R,socks,dnp,pins
def cart_lines(repo,board,rev,R,socks,pins,sup,through):
    key=sup;tot=collections.OrderedDict();done=set()
    def add(n,mpn,q,ref):
        if not n: return
        x=tot.setdefault(n,[mpn,0,[]]);x[1]+=q;x[2].append(ref)
    for r in R:
        if through and r['presold']: continue
        if r['id'] not in C: continue
        e=C[r['id']]
        if r['id'].startswith('BREADBOARD HEADERS'): continue
        if STRIP.fullmatch(r['id']): continue
        mc=MACHINED.fullmatch(r['id'])
        if mc:
            if 'pin strip' not in done: add(e.get(key),e.get('mpn') or '',math.ceil(MPINS[(repo,board,rev)]/int(mc.group(1))),'pin strip, cut to size');done.add('pin strip')
            continue
        add(e.get(key),e.get('mpn') or '',len(r['refs']),ranges(r['refs']))
    extra_pins=EXTRA_STRIP.get((repo,board,rev),0)
    for rows_,cols in pins.items():
        cols=cols+(extra_pins if rows_=='1' else 0)
        sid='pinheader-1x02-2.54-vertical' if rows_=='1' else 'pinheader-2x02-2.54-vertical';e=C[sid]
        per={('digikey','1'):40,('digikey','2'):40,('mouser','1'):40,('mouser','2'):20}[(key,rows_)]
        add(e.get(key),e.get('mpn') or '',math.ceil(cols/per),'header strip, cut to size')
    if '1' not in pins and extra_pins:
        e=C['pinheader-1x02-2.54-vertical'];add(e.get(key),e.get('mpn') or '',math.ceil(extra_pins/40),'header strip, cut to size')
    for (sid,txt),refs in socks.items():
        e=C[sid]
        add(e.get(key),e.get('mpn') or '',len(refs),'socket '+ranges(refs))
    for part,dk,mo,q,ref,ot in EXTRA.get((repo,board,rev),[]):
        add(dk if key=='digikey' else mo,'',q,ref)
    return tot
def cart(head,tot):
    o=io.StringIO(newline='');w=csv.writer(o);w.writerow(head)
    for n,(mpn,q,refs) in tot.items():
        ref=', '.join(refs).replace('–','-');ref=ref if len(ref)<=40 else ref[:37]+'...'
        w.writerow([n,mpn,q,ref])
    return o.getvalue()
BS='<!-- Build notes: hand-written. Tools/bom/gen_bom.py keeps everything between these two markers. -->'
BS_OLD=BS.replace('Tools/','tools/')   # the marker before the tools moved into the repositories
BE='<!-- End of build notes. -->'
def build_notes(repo):
    """The build notes are hand-written in BOM.md, between BS and BE. They moved there from the README on 2026-11-05."""
    f=f'{K}AC6502-{repo}/BOM.md'
    t=open(f,encoding='utf-8').read() if os.path.exists(f) else ''
    t=t.replace(BS_OLD,BS)
    if BS not in t: return ''
    return t[t.index(BS)+len(BS):t.index(BE)].strip('\n')
def known(repo):
    Iss=[];S=collections.OrderedDict()
    for f in sorted(glob.glob(f'{K}AC6502-{repo}/Hardware/*/Rev */*.kicad_pcb')):
        p=f.split('/');board,rev=p[-3],p[-2][4:];t=open(f,encoding='utf-8',newline='').read();bad=collections.defaultdict(list)
        for s,e in footprints(t):
            b=t[s:e];ref=fp_ref(b);i=A.get(f'{repo}|{board}|{rev}|{ref}')
            if not i: continue
            P={n:v for n,v,_,_ in props(b,'\t\t')};sv=re.search(r'\(property "Value"[^)]*\)\s*(?:\(unlocked yes\)\s*)?\(layer "[FB]\.SilkS"\)(?!\s*\(hide yes\))',b)
            made=status(repo,board,rev)!='drawn'
            rule=next((x for x in RULES['issues'] if x['part']==i and (made or not x.get('made')) and ((sv and P.get('Value')==i.split('|')[0]) or not x.get('silk_shows_value'))),None)
            if rule: bad[rule['text']].append(ref)
            k=f'{repo}|{board}|{rev}|{ref}'
            if k in FIT: bad[M['fit-10k-smd'] if 'smd' in (re.search(r'\n\t\t\(attr ([^)]*)\)',b) or [0,''])[1] else M['fit-10k']].append(ref)
            if (repo,board,rev,ref) in REF_ISSUE: bad[REF_ISSUE[(repo,board,rev,ref)]].append(ref)
            # The main 32 KB RAM is the Hitachi HM62256LP-70 (owner, 2026-11-28), on a 74HC00 gate with its /OE on RB, on
            # the ACE Board, KIM Board, VCS Main Board and COB Memory Card, every revision; the Video Card's video RAM keeps
            # its AS6C62256. The Alliance AS6C62256 the lists ordered before misread on the owner's ACE, KIM and COB, and the
            # Hitachi never did in the owner's testing. A design choice, not a finding about the fault, whose cause isn't
            # known, so the row names no cause. A made board whose silk prints the old value is told which chip to fit; one
            # whose silk prints the Hitachi was drawn after the change, so it gets no row.
            if i=='HM62256LP-70|DIP-28_W15.24mm' and made and not (sv and P.get('Value')=='HM62256LP-70'): bad[(M['hitachi-silk'] if sv and P.get('Value')=='AS6C62256' else M['hitachi'])+M['hitachi-why']].append(ref)
            if k in DNP_REF: bad[M['dnp']].append(ref)
        for msg,refs in bad.items(): Iss.append((board,rev,ranges(refs),msg))
    for k,v in BOMDATA.items():
        if k.startswith(repo+'|') and v.get('board_issue'): Iss.append((*k.split('|')[1:],'',v['board_issue']))
    return Iss
INTRO=RULES['intro'];M=RULES['messages']
def stat_text(repo,board,rev):
    k=f'{repo}|{board}|{rev}';st=status(repo,board,rev);t=TEST.get(k)
    yes=(t or '').startswith('Yes')   # "Yes" or "Yes, <date>": Tested, as revision-audit/labels.py reads it
    if st=='made': return 'Made, tested' if yes else ('Made, not tested yet' if t=='Not yet' else (f'Made. {t}' if t else 'Made'))
    if st=='ordered': return 'Ordered, built and tested' if yes else 'Ordered, not tested yet'
    if k in O.get('never',{}): return 'Never made'
    return 'Drawn, not made yet'
def gen(repo):
    """{path in the repository: text}: BOM.md and every cart file."""
    d=f'{K}AC6502-{repo}';F=sorted(glob.glob(d+'/Hardware/*/Rev */*.kicad_pcb'));B=collections.OrderedDict();files={}
    for f in F:
        p=f.split('/');B.setdefault(p[-3],[]).append((p[-2][4:],f))
    Notes=build_notes(repo);Iss=known(repo)
    o=[f'# Bill of materials: AC6502-{repo}\n',INTRO]
    o.append('## Which revision do I have?\n\nLook on the board: the silk prints the revision next to the copyright line. [REVISIONS.md](REVISIONS.md) has the facts for each one, and its history lists what changed between them.\n\n**To make a new board, make the newest revision**, and check its label first. The README\'s [Which revision to make](README.md#which-revision-to-make) explains the three labels: **Tested**, **Proven design** and **Untested**.\n\n| Board | Revision | What the silk says | Status | Label |\n|---|---|---|---|---|')
    for b,rs in B.items():
        for rev,f in rs:
            a=AUD.get((repo,b,rev),{});sl=a.get('silk_label') or '';m=re.search(r'Rev\s*\S+',sl);say=m.group(0) if m else '—'
            say=BOMDATA.get(f'{repo}|{b}|{rev}',{}).get('silk_says',say)
            o.append(f'| [{b}](#{re.sub(r"[^a-z0-9 -]","",b.lower()).replace(" ","-")}) | {rev} | {say} | {stat_text(repo,b,rev)} | {labels.cell(repo,b,rev)} |')
    o.append('\n## Known issues\n\nThese change what you buy or fit. The boards themselves stay as they were made.\n')
    if Iss:
        o.append('| Board | Revision | Parts | Issue |\n|---|---|---|---|')
        for b,r,refs,msg in Iss: o.append(f'| {b} | {r} | {refs} | {msg} |')
    else: o.append('None for parts.')
    if Notes:
        o.append('\n### Build notes\n\nHow to build each board, where it needs more than its parts list.\n')
        o.append(BS+'\n\n'+Notes+'\n\n'+BE)
    for b,rs in B.items():
        o.append(f'\n## {b}\n')
        for rev,f in reversed(rs):
            R,socks,dnp,pins=rev_rows(repo,b,rev,f);cd=f'BOM/{b}/Rev {rev}';has=any(r['presold'] for r in R)
            o.append(f'### {b} Rev {rev}\n\n{stat_text(repo,b,rev)}. {labels.cell(repo,b,rev)}.\n')
            tD=cart_lines(repo,b,rev,R,socks,pins,'digikey',False);tM=cart_lines(repo,b,rev,R,socks,pins,'mouser',False)
            files[f'{cd}/digikey.csv']=cart(['Digi-Key Part Number','Manufacturer Part Number','Quantity','Customer Reference'],tD)
            files[f'{cd}/mouser.csv']=cart(['Mouser Part Number','Manufacturer Part Number','Quantity','Reference'],tM)
            enc=lambda s:urllib.parse.quote(s)
            links=f'[digikey.csv]({enc(cd)}/digikey.csv), [mouser.csv]({enc(cd)}/mouser.csv)'
            if has:
                files[f'{cd}/digikey-through-hole.csv']=cart(['Digi-Key Part Number','Manufacturer Part Number','Quantity','Customer Reference'],cart_lines(repo,b,rev,R,socks,pins,'digikey',True))
                files[f'{cd}/mouser-through-hole.csv']=cart(['Mouser Part Number','Manufacturer Part Number','Quantity','Reference'],cart_lines(repo,b,rev,R,socks,pins,'mouser',True))
                links+=f', [digikey-through-hole.csv]({enc(cd)}/digikey-through-hole.csv), [mouser-through-hole.csv]({enc(cd)}/mouser-through-hole.csv)'
            o.append(f'Cart files: {links}\n')
            pre=' Pre-soldered |' if has else '';preb='---|' if has else ''
            o.append(f'| Reference | Qty | Value | Part | Digi-Key | Mouser | Other |{pre}\n|---|---|---|---|---|---|---|{preb}')
            notes=collections.OrderedDict()
            for r in R:
                e=C.get(r['id'],{})
                if r['id'].startswith('BREADBOARD HEADERS'): continue
                st=STRIP.fullmatch(r['id']);name=part_name(e)
                if st: name=f"Pin header {st.group(1)}×{int(st.group(2))}, 2.54 mm, cut from a strip"
                ms=MACHINED.fullmatch(r['id'])
                if ms: name=f"Machined pins, 2.54 mm, cut from a {int(ms.group(1))}-pin strip ({part_name(e)})"
                dk,mo=e.get('digikey'),e.get('mouser')
                o.append(f"| {ranges(r['refs'])} | {len(r['refs'])} | {r['val'].replace('|','/')} | {name} | {L_dk(dk)} | {L_mo(mo)} | {other_cell(e)} |"+((' Yes |' if r['presold'] else ' |') if has else ''))
                if e.get('note') and not st: notes.setdefault(e['note'],[]).extend(r['refs'])
                for x in r['refs']:
                    if (repo,b,rev,x) in REF_NOTE: notes.setdefault(REF_NOTE[(repo,b,rev,x)],[]).append(x)
            for (sid,txt),refs in socks.items():
                e=C[sid];o.append(f"| {ranges(refs)} | {len(refs)} | Socket | {txt} | {L_dk(e.get('digikey'))} | {L_mo(e.get('mouser'))} | |"+(' |' if has else ''))
            for part,dk,mo,q,ref,ot in EXTRA.get((repo,b,rev),[]):
                o.append(f"| {ref} | {q} | | {part} | {L_dk(dk)} | {L_mo(mo)} | {L_ot(ot)} |"+(' |' if has else ''))
            o.append('')
            if pins or MPINS.get((repo,b,rev)) or EXTRA_STRIP.get((repo,b,rev)): o.append('Pin headers are cut from strips, and the cart files count whole strips.\n')
            if (repo,b,rev) in EXTRA_NOTE: o.append(EXTRA_NOTE[(repo,b,rev)]+'\n')
            real=[x for x in dnp if x[1]!='SKIP']
            if real:
                why=real[0][1][5:] if real[0][1].startswith('DNP: ') else 'see the build notes'
                o.append('**Do not fit** '+ranges([x[0] for x in real])+': '+why+'.\n')
            for n,refs in notes.items():
                if n.startswith('Do not fit'): continue
                o.append(f'- **{ranges(refs)}:** {n}')
            if notes: o.append('')
    files['BOM.md']='\n'.join(o).rstrip()+'\n'
    return files
def bom(ctx):
    """forge make: BOM.md and the carts. A cart for a revision that no longer has one goes."""
    files=gen(ctx.repo)
    for p in glob.glob(ctx.path('BOM/*/Rev */*.csv')):
        rel=os.path.relpath(p,ctx.root)
        if rel not in files: files[rel]=None
    return files
if __name__=='__main__':
    for r in SCOPE:
        files=gen(r)
        for rel,text in files.items():
            f=f'{K}AC6502-{r}/{rel}';os.makedirs(os.path.dirname(f),exist_ok=True)
            if not os.path.exists(f) or open(f,encoding='utf-8',newline='').read()!=text: open(f,'w',encoding='utf-8',newline='').write(text)
        print(r,len(files),'files')
