"""The COB Rev 1.1 build guide: every COB board with a Rev 1.1, by its part in the machine. Rev 1.1 makes on its PCBs
every change the Rev 1.0 guide makes by hand, so the guide has no fixes: it gives the parts that matter, the RTC
Adapter's build, the jumpers, the programmed parts and the first power-on. forge's build-notes/guides.py builds it into
Docs/Build Guide/Rev 1.1/COB Build Guide.pdf."""
from guide import *  # noqa: F401,F403
from figs import marked
from _cob_common import boards, board_pages, jumper_pages, programmed, power_on

GUIDE = {
    'computer': 'COB',
    'rev': '1.1',
    'boards': boards('1.1'),
    'svgs': {'rtca': ('COB', 'RTC Adapter', '1.1'), 'bpro': ('COB', 'Backplane Pro', '1.1')},
}
BLUE_ = '#1f5fbf'

NONE_ = none('<b>Hand work: none.</b> Build each board from its Rev 1.1 parts list in <code>BOM.md</code>, set the jumpers in the jumper table, and program the parts on the last page. The RTC Adapter, which has only a Rev 1.1, is built as page 2 says.')
NOT_MADE = info("<b>Most Rev 1.1 boards haven't been made yet.</b> This guide comes from their files and the tested Rev 1.0 boards they copy. The boards table gives each board's label: how far it is proven.")
PARTS = [
    ['Memory Card U3, the RAM', 'Hitachi HM62256LP-70, from Jameco (82472)', 'The parts list orders it. The Alliance AS6C62256 has misread on the family\'s machines. The Video Card\'s video RAM keeps its AS6C62256.'],
    ['Serial Card U3, Serial Card Pro U4', 'Rockwell R6551AP, from Jameco', 'Out of production. Leave each card\'s JP2 and JP3 open for it; close both only for a Rockwell R65C51P1 or R65C51P2.'],
    ['Sound Card U1, J3, J4', 'ARMSID; two RCA jacks', 'J3 and J4 carry the SID\'s one output, so either alone gives all of it.'],
    ['VGA Card U1', 'A pico9918', 'Its own firmware runs BIOS 1.x. Rev 1.1 wires <code>A1</code> to its <code>MODE1</code>, so a PICO9918 PRO running AC6502-PICOVDP, with a pin in its <code>MDE1</code> pad, runs BIOS 2.x. Its VGA adapter fits the card\'s notch.'],
    ['Video Card U1, C1, C2', 'TMS9918A, from eBay; 33 pF', 'Out of production; the VGA Card is the recommended alternative.'],
    ['RTC Card U1, Y1', 'DS1511Y+, a DS1501YN+, or the RTC Adapter', 'Y1, the DS1501\'s 6 pF crystal, is fitted with any of them: lay its can flat on its pad. With a DS1501 or the adapter, keep the CR2032 in, and use BIOS 1.8 or later.'],
    ['Storage Card Pro', 'Its Pico 2 and flash, assembled', 'An SD card the stock BIOS takes for the Storage Card\'s CompactFlash card, with a built-in drive. Untested.'],
    ['Backplane Pro, Clock Card', 'A 1 MHz oscillator can', 'Serial is tested at 1 MHz. A faster can is at the builder\'s risk.'],
]


def pages(G):
    p1 = f'''
<h1>COB Rev 1.1: Build Guide</h1>
<p class="sub">How to build a COB from Rev 1.1 boards. Rev 1.1 makes on its PCBs every change the Rev 1.0 guide makes by hand. The tables that follow list every board, its jumpers and the programmed parts.</p>
{NONE_}
{NOT_MADE}
{power_warning("The Backplane Pro and the Clock Card take it through a barrel jack, straight to <code>VCC</code>: Rev 1.1 has no diode in the power path.")}
<h2>The parts that matter</h2>
{table(["Where", "Fit", "Why"], PARTS, ["118pt", "126pt", None])}
<h3>The Backplane Pro boards on sale</h3>
<p>The Backplane Pro boards sold today were made as Rev 1.1 before today's Rev 1.1 files (order Y93). They have R5, a 1 kΩ pull-up on <code>RESB</code>, in parallel with the CPU Card's: <b>leave R5 unfitted</b>. The CPU Card's pull-up is the only one a COB needs. Today's Rev 1.1 parts list has no R5.</p>
'''
    p2 = f'''
<h2>Building the RTC Adapter</h2>
<p>The RTC Adapter is a DS1501 and its 32.768 kHz crystal on a DIP-28 plug, in place of the DS1511Y on any RTC Card or ACE Board, Rev 1.0 included. It is untested.</p>
<div class="side" style="grid-template-columns:2.8in 1fr"><div>{fig(marked('rtca', [{'ref': 'U1', 'at': 'above'}, {'ref': 'Y1', 'color': BLUE_, 'at': 'right'}, {'ref': 'C1', 'color': BLUE_, 'at': 'right'}], margin=4, size=1.5), "<b>Figure 1.</b> The RTC Adapter: U1, the DS1501 in SOIC, its crystal Y1 and C1.")}</div>
<div>{boxes("Solder U1 first: the DS1501, in SOIC, at 1.27 mm pitch.", "Then Y1, laid flat with its can soldered to its pad, and C1. Clip their leads short underneath.", "The plug, J1: two 14-pin pieces of machined pin strip, one per row, with their plastic under the board. Push them into a spare DIP-28 socket, set the board on them face up, and solder them from the top, so the rows stay straight and 15.24 mm apart.", "Fit the adapter in the DS1511Y's socket with its notch, on the silkscreen, where the DS1511Y's notch goes.", "Keep the board's CR2032 fitted: it is the DS1501's only backup. Use BIOS 1.8 or 2.2.0 or later, which clears the DS1501's Crystal Select bit at every boot.")}</div></div>
'''
    last = f'''
{programmed(G)}
{power_on(G)}
'''
    return [p1, p2] + board_pages(G) + jumper_pages(G, 58) + [last]
