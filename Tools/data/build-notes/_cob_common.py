"""What both COB build guides print: the boards by their part in the machine, the jumpers, the programmed parts and
the first power-on. The COB is cards on backplanes, so its guides cover every board in the repository, grouped."""
from guide import *  # noqa: F401,F403

GROUPS = [
    ('Backplanes and the clock', ['Backplane', 'Backplane Pro', 'Backplane Helper', 'Clock Card']),
    ('The CPU and memory', ['CPU Card', 'CPU Card Pro', 'Memory Card', 'RAM Card']),
    ('The I/O cards the BIOS uses', ['RTC Card', 'RTC Adapter', 'Storage Card', 'Storage Card Pro', 'Serial Card',
                                     'Serial Card Pro', 'GPIO Card', 'Sound Card', 'Video Card', 'VGA Card']),
    ('Other cards', ['LCD Card', 'Blinkenlights Card', 'Prototype Card']),
    ('Helpers', ['Keyboard Encoder Helper', 'PS2 Helper', 'Keyboard Helper', 'Joystick Helper', 'GPIO Helper',
                 'GPIO Breadboard Helper', 'Clock Helper', 'DB25 Helper', 'Breadboard Helper', 'Mega Helper', 'VERA Helper']),
]
OWN_TOP = 'Mount it with its own Rev 1.0 top and enclosure: Rev 1.1 moved the holes'

NEEDS = {
    ('Backplane', '1.0'): 'Nothing', ('Backplane', '1.1'): 'Nothing by hand',
    ('Backplane Pro', '1.0'): 'Changes 1 and 2; 3 is optional. Its power and clock jumpers are in the jumper table',
    ('Backplane Pro', '1.1'): 'Nothing by hand. On a board made as Rev 1.1 and sold before today\'s files (order Y93), leave R5 off. Its clock jumper is in the jumper table',
    ('Backplane Helper', '1.0'): 'Nothing', ('Backplane Helper', '1.1'): 'Nothing by hand',
    ('Clock Card', '1.0'): 'Change 5: a wire link for D2', ('Clock Card', '1.1'): 'Nothing by hand',
    ('CPU Card', '1.0'): 'Change 6: R1–R6 are 10 kΩ', ('CPU Card', '1.1'): 'Nothing by hand',
    ('CPU Card Pro', '1.1'): 'Nothing by hand. Never made: a 65816, for a builder\'s own project',
    ('Memory Card', '1.0'): 'Nothing beyond its parts list, whose RAM at U3 is the Hitachi', ('Memory Card', '1.1'): 'Nothing by hand',
    ('RAM Card', '1.0'): 'Change 7: a jumper for each window on J3, never none. Deprecated, but it still works',
    ('RAM Card', '1.1'): 'Nothing by hand: one jumper per window on J3, as the jumper table says',
    ('RTC Card', '1.0'): 'Nothing: a DS1511Y or the RTC Adapter, never a bare DS1501',
    ('RTC Card', '1.1'): 'Nothing by hand: a DS1511Y, a DS1501YN+ on its crystal Y1, or the RTC Adapter',
    ('RTC Adapter', '1.1'): 'Its build, on page 2: a SOIC chip, a crystal and a plug',
    ('Storage Card', '1.0'): 'Nothing', ('Storage Card', '1.1'): 'Nothing by hand',
    ('Storage Card Pro', '1.1'): 'Nothing by hand. Flash the SCP Controller firmware into its Pico 2',
    ('Serial Card', '1.0'): 'Nothing: the R6551AP its parts list orders, where the silkscreen says 6551', ('Serial Card', '1.1'): 'Nothing by hand',
    ('Serial Card Pro', '1.0'): 'Nothing: the R6551AP its parts list orders, where the silkscreen says 6551', ('Serial Card Pro', '1.1'): 'Nothing by hand',
    ('GPIO Card', '1.0'): 'Nothing', ('GPIO Card', '1.1'): 'Nothing by hand',
    ('Sound Card', '1.0'): 'Nothing: an ARMSID, where the silkscreen says 6581. Leave J2, VDD, empty',
    ('Sound Card', '1.1'): 'Nothing by hand. Either RCA jack alone gives all the sound',
    ('Video Card', '1.0'): 'Change 8: D1 or JP7, and J1\'s shunt. C1 and C2 are 33 pF',
    ('Video Card', '1.1'): 'Nothing by hand. JP7 ships bridged; C1 and C2 are 33 pF',
    ('VGA Card', '1.0'): 'Change 9: cut JP1. Change 10 is optional and untried',
    ('VGA Card', '1.1'): 'Nothing by hand',
    ('LCD Card', '1.0'): 'Nothing', ('LCD Card', '1.1'): 'Nothing by hand',
    ('Blinkenlights Card', '1.0'): 'Nothing to build, but fit it to watch the bus, not in a machine that relies on its interrupts: its LEDs load IRQB, NMIB and RESB',
    ('Blinkenlights Card', '1.1'): 'Nothing by hand: its interrupt LEDs run from inverters',
    ('Prototype Card', '1.0'): 'Nothing', ('Prototype Card', '1.1'): 'Nothing by hand',
    ('Keyboard Encoder Helper', '1.0'): OWN_TOP + ', and the plate needs two holes drilled wider (the plate mounting drawing). Change 12 is optional',
    ('Keyboard Encoder Helper', '1.1'): 'Nothing by hand',
    ('PS2 Helper', '1.0'): OWN_TOP + '. Change 12 is optional', ('PS2 Helper', '1.1'): 'Nothing by hand',
    ('Keyboard Helper', '1.0'): 'Nothing', ('Keyboard Helper', '1.1'): 'Nothing by hand',
    ('Joystick Helper', '1.0'): OWN_TOP, ('Joystick Helper', '1.1'): 'Nothing by hand',
    ('GPIO Helper', '1.0'): OWN_TOP, ('GPIO Helper', '1.1'): 'Nothing by hand',
    ('GPIO Breadboard Helper', '1.0'): 'Nothing', ('GPIO Breadboard Helper', '1.1'): 'Nothing by hand',
    ('Clock Helper', '1.0'): OWN_TOP, ('Clock Helper', '1.1'): 'Nothing by hand',
    ('DB25 Helper', '1.0'): OWN_TOP, ('DB25 Helper', '1.1'): 'Nothing by hand',
    ('Breadboard Helper', '1.0'): 'Change 4: a box header at J1', ('Breadboard Helper', '1.1'): 'Nothing by hand',
    ('Mega Helper', '1.0'): 'Nothing. Its firmware drives the bus lines open-drain (BOM.md)', ('Mega Helper', '1.1'): 'Nothing by hand. Its firmware drives the bus lines open-drain (BOM.md)',
    ('VERA Helper', '1.0'): 'Change 11: cut JP2 before fitting a shunt on J5', ('VERA Helper', '1.1'): 'Nothing by hand',
}


def boards(rev):
    """The guide's boards, in GROUPS' order: every COB board that has this revision."""
    import os
    from guide import K
    out = []
    for _, names in GROUPS:
        for n in names:
            if os.path.isdir(f'{K}AC6502-COB/Hardware/{n}/Rev {rev}'):
                out.append(('COB', n, rev))
    return out


def board_pages(G):
    """The boards, by group, over as many pages as they take."""
    lab = labels(G['boards'])
    rows = []
    for title, names in GROUPS:
        group = [b for b in G['boards'] if b[1] in names]
        if not group:
            continue
        rows.append(title)
        for repo, board, r in group:
            status, label = lab.get((repo, board, r), ('', ''))
            rows.append([f'<b>{board}</b>', r, f'<b>{label}</b>. {status}', NEEDS[(board, r)]])
    intro = (f'<p>The COB is cards on backplanes: a machine takes the boards its builder chooses. Every COB board with a '
             f'Rev {G["rev"]} is here, by its part in the machine. {LABEL_NOTE}</p>')
    tables = table_pages(['Board', 'Rev', 'Label', 'What it needs'], rows, ['110pt', '24pt', '130pt', None], [18, 4, 24, 46], 46, 60)
    first = h2(None, 'The boards') + intro + tables[0]
    return [first] + tables[1:]


def jumper_pages(G, first=56):
    t = jumper_tables(G['boards'], first)
    return [h2(None, 'Jumpers to set before the first power-on') + t[0]] + t[1:]


def programmed(G):
    rows = [
        ['Memory Card U4, AT28C256', 'BIOS 1.x, from the <code>v1.x</code> branch of AC6502-BIOS, the COB\'s BIOS', 'An EEPROM programmer, such as a TL866, before the chip goes in its socket. A COB with a VGA Card ' + ('1.1' if G['rev'] == '1.1' else '1.0 and change 10') + ' and a PICO9918 PRO can run BIOS 2.x instead'],
        ['Keyboard Encoder Helper U1, ATmega1284', 'The KEH Controller firmware in this repository', 'Out of its socket, in a TL866-class programmer, with PlatformIO, in <code>Firmware/KEH Controller/</code>: <code>pio run -e atmega1284 -t upload</code>. It writes the fuses too'],
        ['PS2 Helper U2, ATmega328P', 'The PS2 Keyboard Controller firmware in this repository', 'With PlatformIO, in <code>Firmware/PS2 Keyboard Controller/</code>: <code>pio run -e atmega328p --target upload</code>'],
        ['VGA Card U1, the pico9918', 'Its own firmware, as it comes, for BIOS 1.x', 'For BIOS 2.x: a PICO9918 PRO running AC6502-PICOVDP, set up as the AC6502-ACE firmware README\'s <i>Video card</i> section says'],
    ]
    if G['rev'] == '1.1':
        rows.append(['Storage Card Pro, its Pico 2', 'The SCP Controller firmware in this repository', 'Hold the Pico 2\'s BOOTSEL button, plug it into a computer, and copy <code>SCP Controller.uf2</code> to the drive that appears'])
    return h2(None, 'The programmed parts') + table(['Part', 'Program it with', 'How'], rows, ['116pt', '150pt', None])


def power_on(G):
    return f'''
{h2(None, "First power-on")}
<p>For a COB with the cards the BIOS uses: a CPU Card and a Memory Card, a RAM Card on IO 1 and IO 2, an RTC Card on IO 3, a Storage Card on IO 4, a Serial Card on IO 5, a GPIO Card on IO 6 with the Keyboard Encoder Helper, a Sound Card on IO 7 and a Video Card or VGA Card on IO 8, on a Backplane Pro, or on a Backplane with a Clock Card.</p>
{boxes("Every card's window jumper on its own window, as the jumper table says. No two cards on one window.", "A monitor on the video card, and a keyboard on the Keyboard Encoder Helper.", "A center-positive 5 V supply in the Backplane Pro's or the Clock Card's barrel jack. Switch on.")}
<p>The screen shows the BIOS's start screen, <code>-- 6502 BIOS v1.8 --</code> and <code>ENTER=BASIC  ESC=MONITOR</code>, and the Sound Card beeps. After about five seconds, or ENTER, BASIC starts. With no video card, the same start screen comes on the Serial Card's port.</p>
<h3>Which cards did the BIOS find?</h3>
<p>Type <code>PRINT PEEK(781)</code> at BASIC. With every card above it prints <b>255</b>. Each card the BIOS doesn't find takes its own value off that total:</p>
<table style="width:auto"><tr><th>RAM, IO 1</th><th>RAM, IO 2</th><th>RTC</th><th>Storage</th><th>Serial</th><th>GPIO</th><th>Sound</th><th>Video</th></tr>
<tr><td>1</td><td>2</td><td>4</td><td>8</td><td>16</td><td>32</td><td>64</td><td>128</td></tr></table>
<p style="margin-top:5pt">A value missing from the total is a card the BIOS didn't find: check its window jumper, and that it is seated in its slot.</p>
'''
