"""The COB Rev 1.0 build guide: every COB board with a Rev 1.0, by its part in the machine. forge's build-notes/guides.py
builds it into Docs/Build Guide/Rev 1.0/COB Build Guide.pdf. The text follows BOM.md's build notes; the figures are
drawn from the boards' PCB files."""
from guide import *  # noqa: F401,F403
from figs import marked
from _cob_common import boards, board_pages, jumper_pages, programmed, power_on

GUIDE = {
    'computer': 'COB',
    'rev': '1.0',
    'boards': boards('1.0'),
    'svgs': {'bpro': ('COB', 'Backplane Pro', '1.0'), 'bbh': ('COB', 'Breadboard Helper', '1.0'),
             'clock': ('COB', 'Clock Card', '1.0'), 'cpu': ('COB', 'CPU Card', '1.0'), 'ram': ('COB', 'RAM Card', '1.0'),
             'video': ('COB', 'Video Card', '1.0'), 'vga': ('COB', 'VGA Card', '1.0'), 'vera': ('COB', 'VERA Helper', '1.0'),
             'keh': ('COB', 'Keyboard Encoder Helper', '1.0')},
}
BLUE_ = '#1f5fbf'
S = 'grid-template-columns:3.3in 1fr'

PARTS = [
    ['Memory Card U3, the RAM', 'Hitachi HM62256LP-70, from Jameco (82472)', 'The parts list orders it. The Alliance AS6C62256 has misread on the family\'s machines, now and then returning a byte with one bit wrong. The Video Card\'s video RAM keeps its AS6C62256.'],
    ['Serial Card U3, Serial Card Pro U4', 'Rockwell R6551AP, from Jameco', 'Out of production. The silkscreens say 6551. Leave each card\'s JP2 and JP3 open for it.'],
    ['Sound Card U1', 'ARMSID', 'The silkscreen says 6581. Leave J2, <code>VDD</code>, empty: it is only for a real SID\'s 12 V supply.'],
    ['Video Card U1, C1, C2', 'TMS9918A, from eBay; 33 pF', 'The TMS9918A is out of production; the VGA Card is the recommended alternative. C1 and C2 are 32 or 33 pF.'],
    ['PS2 Helper U1', 'MT8808, from eBay', 'Out of production. The Keyboard Encoder Helper is the recommended way to take a keyboard.'],
    ['RTC Card BT1', 'CR2032 holder', 'The tested cards\' BAT-HLD-001-THM is obsolete; the parts list orders its listed continuation.'],
    ['Backplane Pro, Clock Card', 'A 1 MHz oscillator can', 'Serial is tested at 1 MHz. A faster can is at the builder\'s risk.'],
]


def side(figure, cap, *items):
    return f'<div class="side" style="{S}"><div>{fig(figure, cap)}</div><div>{boxes(*items)}</div></div>'


def pages(G):
    p1 = f'''
<h1>COB Rev 1.0: Build Guide</h1>
<p class="sub">How to build a COB from Rev 1.0 boards. Most need nothing beyond their parts lists; the changes below are the ones that do, and Rev 1.1 makes each on its PCB. The tables that follow list every board, its jumpers and the programmed parts.</p>
{changes_table([
    ("Leave R3 off", "Backplane Pro 1.0", "Every board"),
    ("A box header at J10", "Backplane Pro 1.0", "Every board"),
    ("Optional: D1 off and its pads bridged, for a full 5 V", "Backplane Pro 1.0", "A machine that needs a full 5 V"),
    ("A box header at J1", "Breadboard Helper 1.0", "Every board"),
    ("A wire link in place of D2, not a 1N5819", "Clock Card 1.0", "Every card"),
    ("R1–R6 are 10 kΩ, not 1 kΩ", "CPU Card 1.0", "Every card"),
    ("A jumper for each window on J3, never none", "RAM Card 1.0", "Every card"),
    ("Fit D1 or bridge JP7, and fit J1's shunt", "Video Card 1.0", "Every card"),
    ("Cut JP1", "VGA Card 1.0", "Every card"),
    ("Optional, untried: wire A1 to the pico9918's MODE1", "VGA Card 1.0", "Only for BIOS 2.x"),
    ("Cut JP2 before fitting a shunt on J5", "VERA Helper 1.0", "Any board with J5's shunt"),
    ("Optional, untried: PS/2 pull-ups", "Keyboard Encoder Helper 1.0, PS2 Helper 1.0", "Nobody, with this repository's firmware"),
])}
{power_warning("The Backplane Pro and the Clock Card take it through a barrel jack, the Backplane Pro 1.0 through USB-C as well.")}
<h2>The parts that matter</h2>
{table(["Where", "Fit", "Why"], PARTS, ["118pt", "126pt", None])}
'''
    c1 = f'''
{h2(1, "Backplane Pro: leave R3 off")}
<p>R3 is a 1 kΩ pull-up on <code>RESB</code>, in parallel with the CPU Card's, and the CPU Card's pull-up is the only one a COB needs. Leave it unfitted, or remove it from a built board. Without a CPU Card on the bus, <code>RESB</code> then has no pull-up, so whatever drives the bus instead, a Mega Helper for example, must hold <code>RESB</code> high itself.</p>
{side(marked('bpro', [{'ref': 'R3', 'grow': .4}], margin=4, size=1.3), "<b>Figure 1.</b> R3 on the Backplane Pro 1.0.", "R3 empty.")}
{h2(2, "Backplane Pro: a box header at J10")}
<p>J10 is the 6502 BUS header. The silkscreen shows a plain header, but the holes are the same. Pin 1 is the square pad, and the notch faces the even-numbered pins.</p>
{boxes("J10 is a box header, notch toward the even-numbered pins.")}
{h2(3, "Optional: Backplane Pro D1 off, for a full 5 V")}
<p>D1 is the 1N5819 that JLCPCB fits between the USB-C port and <code>VCC</code>, and it drops <code>VCC</code> to about 4.6 V. Remove D1 and bridge its two pads with solder. Then power the machine from one USB port at a time: a board that feeds <code>VCC</code> from its own USB, such as a Mega Helper's Arduino, would otherwise feed back into the backplane's USB supply.</p>
{side(marked('bpro', [{'ref': 'D1', 'grow': .4}], margin=4, size=1.3), "<b>Figure 2.</b> D1 on the Backplane Pro 1.0.", "D1 removed, and its pads bridged.")}
{h2(4, "Breadboard Helper: a box header at J1")}
<p>Fit a box header for J1, as the parts list says. The silkscreen shows a plain 2×20 header, but the holes are the same. The box header runs 1.3 mm past the top of the board and 1.8 mm past the bottom, which does no harm.</p>
{boxes("J1 is a box header, notch toward the even-numbered pins.")}
'''
    c2 = f'''
{h2(5, "Clock Card: a wire link in place of D2")}
<p>D2, a 1N5819 between the barrel jack and <code>VCC</code> in Rev 1.0's files, dropped <code>VCC</code> to about 4.6 V, and Rev 1.1 has none. Fit a wire link from one of its pads to the other; on a card already built with the diode, remove it and fit the link.</p>
{side(marked('clock', [{'ref': 'D2', 'label': 'D2: the link'}, {'pad': 'J2:1', 'label': 'J2 pin 1', 'color': BLUE_, 'at': 'right'}], margin=4, size=1.3), "<b>Figure 3.</b> D2, beside the barrel jack, J2.", "A wire link across D2's two pads.", "With the meter, power off: J2 pin 1, the jack's center, beeps to <code>VCC</code>.")}
{h2(6, "CPU Card: R1–R6 are 10 kΩ")}
<p>Rev 1.0's files first said 1 kΩ (0805) for R1–R6, the pull-ups on the shared lines; Rev 1.1 has 10 kΩ. With a 1 kΩ pull-up, a device that pulls <code>IRQB</code> low sinks 5 mA, more than the 3.2 mA that the W65C22's and W65C21's IRQ outputs are rated for. If your card came with 1 kΩ fitted, replace them.</p>
{side(marked('cpu', [{'ref': r, 'grow': .3, 'label': ''} for r in ('R1', 'R2', 'R3', 'R4', 'R5', 'R6')], margin=3, size=1.2), "<b>Figure 4.</b> R1–R6 on the CPU Card 1.0, highlighted.", "All six read 10 kΩ (103). Replace any 1 kΩ (102).")}
{h2(7, "RAM Card: a jumper for each window on J3")}
<p>Rev 1.0 is deprecated, and still works with the BIOS and BASIC. Jumper both windows on J3 and nothing else: 1–2 for IO 1 (<code>$8000</code>) and 3–4 for IO 2 (<code>$8400</code>). R1 and R2 pull the window selects low, and they are active low, so a window left without a jumper is selected at every address and the card drives the data bus on every read. Never two jumpers for one window: it ties two 74HC138 outputs together. One bank latch serves both windows, so both always show the same bank, each in its own half of the RAM. Leave JP1, <code>LATCH EN</code>, as shipped, and J4, <code>BANK ADDR</code>, unused: it is an untested experiment.</p>
{side(marked('ram', [{'pad': 'J3:1', 'label': '1', 'at': 'left'}, {'pad': 'J3:2', 'label': '2', 'at': 'right'}, {'pad': 'J3:3', 'label': '3', 'at': 'left'}, {'pad': 'J3:4', 'label': '4', 'at': 'right'}], margin=4, size=1.4), "<b>Figure 5.</b> J3's pins 1–4 on the RAM Card 1.0.", "A shunt on J3 pins 1 and 2.", "A shunt on J3 pins 3 and 4.", "No other shunt on J3.")}
'''
    c3 = f'''
{h2(8, "Video Card: D1 or JP7, and J1's shunt")}
<p>JP7 is open on the card as made, so the TMS9918A's interrupt reaches J1 only through D1, which the parts list orders: a card built without D1 never interrupts. Bridging JP7 with solder, as Rev 1.1 ships it, does the same without D1, because the TMS9918A's interrupt output is open-drain. Then fit J1's shunt on <code>IRQB</code>, where the BIOS expects the interrupt. Leave JP1–JP6 as shipped.</p>
{side(marked('video', [{'ref': 'D1'}, {'ref': 'JP7', 'at': 'right'}, {'ref': 'J1', 'color': BLUE_}], margin=4, size=1.3), "<b>Figure 6.</b> D1, JP7 and J1 on the Video Card 1.0.", "D1 fitted, or JP7 bridged.", "J1's shunt on <code>IRQB</code>.")}
{h2(9, "VGA Card: cut JP1")}
<p>The pico9918 drives its <code>/INT</code> (U1 pin 16) high as well as low. D1 is meant to let it only pull <code>IRQB</code> (or <code>NMIB</code>, through J2) low, but JP1, bridged on the card as made, shorts across D1. With JP1 bridged, the pico9918 holds <code>IRQB</code> high against every other interrupt source, and the keyboard and serial input stop working. Leave JP2 and JP3 as shipped. On a Rev 1.0, U1's pin 1 faces away from the pico9918's VGA adapter, so its flat cable leaves the left side, runs under the card, twists and reaches the adapter: use a cable long enough. The adapter mounts on its own two holes.</p>
{side(marked('vga', [{'ref': 'JP1'}, {'ref': 'D1', 'color': BLUE_, 'at': 'below'}], margin=4, size=1.3), "<b>Figure 7.</b> JP1, across D1, on the VGA Card 1.0.", "Cut the trace between JP1's pads with a sharp blade.", "With the meter, power off: JP1's two pads no longer beep.")}
'''
    c4 = f'''
{h2(10, "Optional, for BIOS 2.x: VGA Card A1 to the pico9918's MODE1")}
<p>On Rev 1.1, <code>A1</code> reaches U1 pin 11 (<code>MODE1</code>), as on the ACE, which opens the pico9918's second port pair; with a PICO9918 PRO running AC6502-PICOVDP, a COB can then run BIOS 2.x. A Rev 1.0's U1 pin 11 connects to nothing, and no track on the card carries <code>A1</code>, so take it from its finger. Without the wire a COB with a Rev 1.0 runs BIOS 1.x. <b>This wire hasn't been tried on a card yet.</b></p>
{side(marked('vga', [{'pad': 'J1:A1', 'label': 'the A1 finger', 'at': 'above'}, {'pad': 'U1:11', 'label': 'U1 pin 11', 'at': 'above'}, {'wire': ('J1:A1', 'U1:11')}], side='B', margin=4, size=1.8), "<b>Figure 8.</b> The back of the card, mirrored: the <code>A1</code> finger, the fourth from the <code>VCC</code> end, and the wire to U1 pin 11.",
      "On the back, count the fingers from the <code>VCC</code> end: <code>VCC</code>, <code>GND</code>, <code>A0</code> (the one with a track), then <code>A1</code>.",
      "Solder a thin insulated wire to the top end of the <code>A1</code> finger, the end the slot doesn't reach. Keep the joint small and flat.",
      "Run the wire across the back to U1 pin 11 and solder it there.",
      "With the meter, power off: the <code>A1</code> finger beeps to U1 pin 11, and to neither <code>A0</code> nor <code>A2</code>.",
      "On the PICO9918 PRO, a header pin in its <code>MDE1</code> pad. JP1 cut, as change 9.")}
{h2(11, "VERA Helper: cut JP2 before fitting a shunt on J5")}
<p>The VERA module drives its interrupt high as well as low. JP2, bridged on the board as made, shorts across D1, so with a shunt on J5 the module holds <code>IRQB</code> (or <code>NMIB</code>) high against every other interrupt source. Without a shunt on J5 the interrupt reaches neither line, and JP2 doesn't matter. Leave JP1 and JP3 as shipped.</p>
{side(marked('vera', [{'ref': 'JP2'}, {'ref': 'D1', 'color': BLUE_, 'at': 'below'}, {'ref': 'J5', 'color': BLUE_, 'at': 'right'}], margin=4, size=1.3), "<b>Figure 9.</b> JP2, D1 and J5 on the VERA Helper 1.0.", "Cut the trace between JP2's pads.", "With the meter, power off: JP2's pads no longer beep.")}
'''
    c5 = f'''
{h2(12, "Optional, untried: PS/2 pull-ups on the Keyboard Encoder Helper and the PS2 Helper")}
<p>Rev 1.1 adds 10 kΩ pull-ups from <code>PS2CLK</code> and <code>PS2DATA</code> to VCC on both helpers. A Rev 1.0 needs nothing with this repository's firmware, which ignores the false clock edges they guard against. To add them anyway, the same circuit on either board: <b>untried.</b></p>
{side(marked('keh', [{'pad': 'J3:5', 'label': '5: PS2CLK', 'at': 'above'}, {'pad': 'J3:4', 'label': '4: VCC', 'at': 'right'}, {'pad': 'J3:1', 'label': '1: PS2DATA', 'at': 'below'}], side='B', margin=4, size=1.4), "<b>Figure 10.</b> J3 on the Keyboard Encoder Helper's underside, mirrored. The PS2 Helper's J3 has the same pins.", "A 10 kΩ on the underside across J3 pins 5 and 4.", "Another across J3 pins 1 and 4.")}
'''
    last = c5 + f'''
{programmed(G)}
{power_on(G)}
'''
    return [p1] + board_pages(G) + jumper_pages(G, 58) + [c1, c2, c3, c4, last]
