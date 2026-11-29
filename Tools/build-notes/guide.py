"""The parts every build guide shares: the page style, the building blocks a guide's pages are written with, and the
tables read from a repository's records. A guide itself is a module in Tools/data/build-notes/ (see make.py).

  page blocks   h2(n, title), step(n, title, body), boxes(*items), fig(svg, caption), warn(text), info(text),
                table(head, rows), md(text)
  records       jumpers(boards): the jumpers to set on these boards, from each repository's Tools/data/jumpers.json
                labels(boards): each board's status and label, from Tools/data/orders.json through the register
  document      html(G, pages): the whole guide, each page with its footer
"""
import html as _html, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from common import K  # noqa: E402

CSS = '''
@page{size:Letter;margin:0}
*{box-sizing:border-box}
html,body{margin:0;padding:0;font-family:-apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;color:#000;font-size:10.2pt;line-height:1.3;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{width:8.5in;height:11in;padding:.45in .5in .55in;position:relative;page-break-after:always;overflow:hidden}
.page:last-child{page-break-after:auto}
h1{font-size:19pt;margin:0 0 3pt;line-height:1.15}
.sub{font-size:10pt;color:#222;margin:0 0 7pt}
h2{font-size:12.5pt;margin:10pt 0 4pt;border-bottom:1.4pt solid #000;padding-bottom:1.5pt;display:flex;align-items:center;gap:6pt}
h2:first-child{margin-top:0}
h2 .n{display:inline-flex;width:17pt;height:17pt;border-radius:50%;background:#c8102e;color:#fff;font-size:10pt;align-items:center;justify-content:center;flex:none}
h3{font-size:10.6pt;margin:7pt 0 2pt}
p{margin:0 0 4pt}
ul{margin:0 0 4pt;padding-left:0;list-style:none}
ul li{padding-left:16pt;text-indent:-16pt;margin-bottom:2pt}
ul.dots li{padding-left:10pt;text-indent:-10pt}
ul.dots li:before{content:"•";display:inline-block;width:10pt;text-indent:0}
.step{display:grid;grid-template-columns:27pt 1fr;column-gap:5pt;margin:7pt 0 0}
.step>div{min-width:0}
.num{width:23pt;height:23pt;border:1.4pt solid #000;border-radius:3pt;font-size:12pt;font-weight:700;display:flex;align-items:center;justify-content:center}
.step h3{margin:0 0 2pt;font-size:10.8pt}
.fig{margin:4pt 0 2pt}
.cap{font-size:8.7pt;color:#222;margin:1pt 0 4pt}
.cap b{color:#000}
.warn{border:1.4pt solid #c8102e;border-radius:3pt;padding:3.5pt 7pt;margin:4pt 0}
.warn b:first-child{color:#c8102e}
.info{border:1pt solid #444;border-radius:3pt;padding:3.5pt 7pt;margin:4pt 0;background:#f3f3f3}
.none{border:1.4pt solid #17803d;border-radius:3pt;padding:5pt 8pt;margin:6pt 0;background:#eef7f0}
.none b:first-child{color:#17803d}
.foot{position:absolute;left:.5in;right:.5in;bottom:.28in;font-size:8pt;color:#333;display:flex;justify-content:space-between;border-top:.5pt solid #666;padding-top:2pt}
.box{display:inline-block;width:10pt;height:10pt;border:1.1pt solid #000;margin-right:6pt;vertical-align:-1.2pt;text-indent:0}
table{border-collapse:collapse;width:100%}
td,th{border:.7pt solid #000;padding:2.4pt 4.5pt;font-size:9.1pt;text-align:left;vertical-align:top;line-height:1.22}
th{background:#e8e8e8}
.c{text-align:center;font-weight:700;color:#c8102e}
.w{width:40pt}
.two{display:grid;grid-template-columns:1fr 1fr;column-gap:.2in}
.side{display:grid;column-gap:.2in;align-items:start}
code,pre{font-family:Menlo,Consolas,monospace;font-size:8.8pt}
pre{margin:3pt 0;padding:4pt 7pt;border:.7pt solid #666;border-radius:3pt;line-height:1.28;background:#fafafa}
.render{display:block;margin:2pt auto 0;max-width:100%}
'''


def md(s):
    """The small part of Markdown the repositories' records use: `code`, **bold**, *italic* and [text](link), whose
    link is dropped, since a printed page can't follow it."""
    s = _html.escape(s, quote=False)
    s = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<![\w*])\*([^*]+)\*(?![\w*])', r'<i>\1</i>', s)
    return s


def box(t):
    return f'<li><span class="box"></span>{t}</li>'


def boxes(*a):
    return '<ul>' + ''.join(box(x) for x in a) + '</ul>'


def dots(*a):
    return '<ul class="dots">' + ''.join(f'<li>{x}</li>' for x in a) + '</ul>'


def step(n, title, body):
    return f'<div class="step"><div class="num">{n}</div><div><h3>{title}</h3>{body}</div></div>'


def fig(s, cap, style=''):
    return f'<div class="fig" style="{style}">{s}<div class="cap">{cap}</div></div>'


def h2(n, t):
    return f'<h2><span class="n">{n}</span>{t}</h2>' if n is not None else f'<h2>{t}</h2>'


def warn(t):
    return f'<div class="warn">{t}</div>'


def info(t):
    return f'<div class="info">{t}</div>'


def none(t):
    return f'<div class="none">{t}</div>'


def table(head, rows, widths=None, style=''):
    """rows are lists of cells; a row that is a string is a heading across the table."""
    w = widths or [None] * len(head)
    th = ''.join(('<th style="width:%s">' % x if x else '<th>') + f'{h}</th>' for h, x in zip(head, w))
    def tr(r):
        if isinstance(r, str):    # a heading across the whole table
            return f'<tr><td colspan="{len(head)}" style="background:#f3f3f3"><b>{r}</b></td></tr>'
        return '<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>'
    return f'<table style="{style}"><tr>{th}</tr>' + ''.join(tr(r) for r in rows) + '</table>'


def render(repo, board, rev, side='Front', width='100%', style=''):
    """A board's render, from CAD/Images/, which Tools/board-images/render.py makes from the PCB."""
    p = f'{K}6502-{repo}/CAD/Images/{board}/Rev {rev}/{side}.png'
    if not os.path.exists(p):
        raise SystemExit(f'build guide: no render at {p}')
    INPUTS.append(p)
    return f'<img class="render" src="file://{p}" style="width:{width};{style}">'


INPUTS = []   # files read while a guide is built, beyond its module and its PCBs: make.py adds them to its digest
CALLS = []    # [{'fn', 'args', 'sha1'}]: the records a guide read, by the rows it used, not the whole file, so a
              # change to another board's record leaves it current. make.py keeps them and --check calls them again


def _called(fn, args, value):
    import hashlib
    CALLS.append({'fn': fn, 'args': args, 'sha1': hashlib.sha1(json.dumps(value, sort_keys=True).encode()).hexdigest()})
    return value


def _data(repo, name):
    return json.load(open(f'{K}6502-{repo}/Tools/data/{name}'))


def jumpers(boards):
    """[(board, rev, refs, what, do, need)] for every jumper the records list on these boards, in the boards' order.
    boards is [(repo, board, rev)]."""
    out = []
    for repo, board, rev in boards:
        for j in _data(repo, 'jumpers.json'):
            if j.get('repo', repo) == repo and j['board'] == board and rev in j['revs']:
                out.append((board, rev, ', '.join(j['refs']), md(readme_refs(j['what'])), md(readme_refs(j['do'])), j.get('need', '')))
    return _called('jumpers', [list(b) for b in boards], out)


def readme_refs(s):
    """The records point at README sections ("see *Clock*", "See *The KIM enable jumper* above"): on paper, name the
    README."""
    return re.sub(r'\b([Ss])ee \*([^*]+)\*(?: (?:above|below))?', lambda m: f"{m.group(1)}ee the README's *{m.group(2)}*", s)


def jumper_table(boards, empty='None of these boards has a jumper to set.'):
    rows = jumpers(boards)
    if not rows:
        return f'<p>{empty}</p>'
    return table(['Board', 'Jumper', 'What it is', 'Set it'],
                 [[f'{b} {r}', refs, what, do] for b, r, refs, what, do, _ in rows], ['72pt', '44pt', None, None])


def labels(boards):
    """{(repo, board, rev): (status, label)} from each repository's BOM.md revision table, which the register writes
    from Tools/data/orders.json."""
    out, want = {}, {tuple(b) for b in boards}
    for repo in sorted({b[0] for b in boards}):
        p = f'{K}6502-{repo}/BOM.md'
        for m in re.finditer(r'^\| \[([^\]]+)\]\([^)]*\) \| ([\w.]+) \| [^|]*\| ([^|]*) \| \*\*([^*]+)\*\*', open(p).read(), re.M):
            if (repo, m.group(1), m.group(2)) in want:
                out[(repo, m.group(1), m.group(2))] = (m.group(3).strip(), m.group(4).strip())
    _called('labels', [list(b) for b in boards], sorted([list(k) + list(v) for k, v in out.items()]))
    return out


def html(G, pages):
    n = len(pages)
    ft = f"{G['computer']} Rev {G['rev']} build guide · github.com/acwright/6502-{G['repo']}"
    body = ''.join(f'<div class="page">{p}<div class="foot"><span>{ft}</span><span>© 2026 A.C. Wright Design</span>'
                   f'<span>Page {i + 1} of {n}</span></div></div>' for i, p in enumerate(pages))
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{G["computer"]} Rev {G["rev"]}: Build Guide</title>'
            f'<style>{CSS}</style></head><body>{body}{FIT}</body></html>')


# Marks each page whose content runs into its footer, for make.py to read back through Chrome's --dump-dom: a page
# can't scroll, so anything past the footer is lost from the printed guide.
FIT = '''<script>window.addEventListener('load',()=>{document.querySelectorAll('.page').forEach((p,i)=>{
const f=p.querySelector('.foot').getBoundingClientRect().top;let b=0;
for(const c of p.children){if(!c.classList.contains('foot'))b=Math.max(b,c.getBoundingClientRect().bottom);}
if(b>f)p.setAttribute('data-over',Math.max(1,Math.round(b-f)));});document.body.setAttribute('data-fit','done');});</script>'''


# --- blocks every computer's guides share ---------------------------------------------------------------------------

LABEL_NOTE = ('The label says how far each board is proven: <b>Tested</b> on a built board, a <b>Proven design</b> copied '
              'from tested circuits, or <b>Untested</b>.')


def boards_table(G, needs, boards=None):
    """The boards a guide covers, each with its label and status from BOM.md and what it needs: needs is
    {(board, rev): text}, and boards defaults to the guide's."""
    boards = boards or G['boards']
    lab = labels(boards)
    rows = []
    for repo, board, r in boards:
        status, label = lab.get((repo, board, r), ('', ''))
        status = re.sub(r'^Made\. Yes, ', 'Made, tested ', status)
        rows.append([f'<b>{board}</b>' + (f'<br><span style="font-size:8pt">6502-{repo}</span>' if repo != G['repo'] else ''),
                     r, f'<b>{label}</b>. {status}', needs[(board, r)]])
    return table(['Board', 'Rev', 'Label', 'What it needs'], rows, ['100pt', '26pt', '140pt', None])


def changes_table(rows):
    """The numbered hand work: rows of (change, board, who needs it)."""
    body = ''.join(f'<tr><td class="c">{i + 1}</td><td>{c}</td><td>{b}</td><td>{w}</td></tr>' for i, (c, b, w) in enumerate(rows))
    return ('<table><tr><th style="width:17pt"></th><th>Change</th><th style="width:96pt">Board</th><th style="width:130pt">'
            f'Who needs it</th></tr>{body}</table>')


def power_warning(where):
    return warn(f'<b>Power:</b> use a centre-positive 5 V supply only. {where} Nothing protects the boards from a reversed supply.')


def _lines(rows, cpl):
    """Each row's estimated height in text lines, from its cells' lengths and each column's characters per line."""
    import math
    out = []
    for r in rows:
        if isinstance(r, str):
            out.append(1.45)
            continue
        n = max(math.ceil(len(re.sub(r'<[^>]+>', '', str(c))) / w) for c, w in zip(r, cpl))
        out.append(max(n, 1) + .45)    # the cell's padding and border
    return out


def table_pages(head, rows, widths, cpl, first, per):
    """A table too long for one page, split between rows: [html for the rest of this page, html for each next page].
    first and per are the lines a page holds (about 60 on a page of its own), estimated, so make.py's overflow check
    is what proves it fits."""
    out, cur, room = [], [], first
    for r, n in zip(rows, _lines(rows, cpl)):
        if cur and n > room:
            out.append(cur)
            cur, room = [], per
        cur.append(r)
        room -= n
    out.append(cur)
    return [table(head, c, widths) for c in out]


def jumper_tables(boards, first, per=58):
    """The jumper table, split over pages as table_pages() does."""
    rows = [[f'{b} {r}', refs, what, do] for b, r, refs, what, do, _ in jumpers(boards)]
    return table_pages(['Board', 'Jumper', 'What it is', 'Set it'], rows, ['78pt', '44pt', None, None], [14, 7, 40, 44], first, per)
