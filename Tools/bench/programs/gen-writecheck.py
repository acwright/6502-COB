"""The write check's tables (2026-11-22): the tables writecheck.asm includes (writecheck-tables.inc).

Usage: gen-writecheck.py <CartReads-1M.crt> <out.inc>

The follow table. With the one-wire fix, the RAM starts driving the bus a few tens of ns after
PHI2 falls whenever the cycle after a write is a fetch from RAM, and what it drives is the
opcode at PC. writecheck.asm makes that opcode every value the W65C02S can safely execute
after a store, so the RAM drives every bit pattern against the byte a part is taking. Each
entry is the instruction's bytes, padded to three with NOPs, and a "pre" code for the few
that need the stack prepared (PLP, RTS, RTI). WF runs it with X = Y = 0, the stack pointer
saved and restored, and interrupts off, so:
  - zero-page operands are $F2, a scratch byte; indirect ones are $F0, which points at the
    scratch page $3E00; absolute ones are $3E10; branches have offset 0;
  - JSR, JMP abs, JMP (abs) and JMP (abs,x) go to Next, the code after the padding.
Left out: BRK $00, CLI $58, WAI $CB, STP $DB. Every other value is in the table.

The bank markers: four bytes of each cart bank value's window ($C000, $C555, $DAAA, $DFFF),
read from the image, so a bank register write that latches wrongly reads the wrong bank.
"""
import sys

crt, out = sys.argv[1:3]
img = open(crt, 'rb').read()
assert len(img) == 0x100000, len(img)

ZS, ZI, AS = '$F2', '$F0', '$3E10'

# Addressing mode of every W65C02S opcode, by row (high nibble) and column (low nibble).
IMP, IMM, ZP, ZPX, ZPY, ABS, ABX, ABY, IZX, IZY, IZP, REL, ZREL, X = (
    'imp', 'imm', 'zp', 'zpx', 'zpy', 'abs', 'abx', 'aby', 'izx', 'izy', 'izp', 'rel', 'zrel', 'x')
SPECIAL = {0x00: X, 0x58: X, 0xCB: X, 0xDB: X,          # left out
           0x20: 'jsr', 0x4C: 'jmp', 0x6C: 'jmpi', 0x7C: 'jmpix',
           0x60: 'rts', 0x40: 'rti', 0x28: 'plp'}


def mode(op):
    if op in SPECIAL:
        return SPECIAL[op]
    hi, lo = op >> 4, op & 0x0F
    if lo == 0x0:
        if hi % 2 == 1 or hi == 8:
            return REL                                  # BPL BMI BVC BVS BRA BCC BCS BNE BEQ
        return {0xA: IMM, 0xC: IMM, 0xE: IMM}[hi]      # LDY CPY CPX #
    if lo == 0x1:
        return IZY if hi % 2 else IZX
    if lo == 0x2:
        return IZP if hi % 2 else IMM                   # (zp) ops, and the 2-byte NOPs $02..$E2
    if lo in (0x3, 0xB):
        return IMP                                      # 1-byte NOPs (and DEX/TXS etc. below)
    if lo == 0x4:
        if hi in (0x0, 0x1, 0x2, 0x4, 0x6, 0x8, 0xA, 0xC, 0xE):
            return ZP                                   # TSB TRB BIT NOP STZ STY LDY CPY CPX
        return ZPX                                      # BIT NOP STZ STY LDY NOP NOP ,x
    if lo in (0x5, 0x6):
        if hi % 2 == 0:
            return ZP
        if lo == 0x6 and hi in (0x9, 0xB):
            return ZPY                                  # STX LDX zp,y
        return ZPX
    if lo == 0x7:
        return ZP                                       # RMB SMB
    if lo in (0x8, 0xA):
        return IMP
    if lo == 0x9:
        return ABY if hi % 2 else IMM                   # (the $89 BIT # included)
    if lo == 0xC:
        if hi % 2 == 0:
            return ABS                                  # TSB BIT NOP JMP STY LDY CPY CPX (JMPs special)
        return ABX                                      # TRB BIT NOP(5C) STZ(9C abs!) LDY NOP NOP
    if lo == 0xD:
        return ABX if hi % 2 else ABS
    if lo == 0xE:
        if hi % 2 == 0:
            return ABS
        return ABY if hi == 0xB else ABX                # LDX abs,y; STZ $9E abs,x
    if lo == 0xF:
        return ZREL                                     # BBR BBS
    raise ValueError(hex(op))


def operands(op, m):
    if op in (0x9C,):                                   # STZ abs (column C, odd row)
        return [f'<{AS}', f'>{AS}']
    return {IMP: [], IMM: ['$00'], ZP: [ZS], ZPX: [ZS], ZPY: [ZS], IZX: [ZI], IZY: [ZI], IZP: [ZI],
            ABS: [f'<{AS}', f'>{AS}'], ABX: [f'<{AS}', f'>{AS}'], ABY: [f'<{AS}', f'>{AS}'],
            REL: ['$00'], ZREL: [ZS, '$00'],
            'jsr': ['<Next', '>Next'], 'jmp': ['<Next', '>Next'],
            'jmpi': ['<PtrNext', '>PtrNext'], 'jmpix': ['<PtrNext', '>PtrNext'],
            'rts': [], 'rti': [], 'plp': []}[m]


# The single-byte rows that column 8/A/B hold, checked against the datasheet's map.
assert mode(0x9A) == IMP and mode(0xBA) == IMP and mode(0xEA) == IMP and mode(0x1A) == IMP
assert mode(0x5C) == ABX and mode(0xDC) == ABX and mode(0x44) == ZP and mode(0x54) == ZPX
assert mode(0x1C) == ABX  # TRB abs: listed as abs,x here, the same operand bytes with X = 0
assert mode(0x9E) == ABX and mode(0xBE) == ABY and mode(0x96) == ZPY and mode(0x89) == IMM

entries = []
for op in range(256):
    m = mode(op)
    if m == X:
        continue
    ops = operands(op, m)
    assert len(ops) <= 2
    pre = {'plp': 1, 'rts': 2, 'rti': 3}.get(m, 0)
    b = [f'${op:02X}'] + ops + ['$EA'] * (2 - len(ops))
    entries.append((op, pre, b))

NF = len(entries)
index_of = ['$FF'] * 256
for i, (op, _, _) in enumerate(entries):
    index_of[op] = f'${i:02X}'

def rows(name, items, per=16):
    lines = [f'{name}:']
    for i in range(0, len(items), per):
        lines.append('  .byte ' + ', '.join(items[i:i + per]))
    return '\n'.join(lines)

OFFS = (0x0000, 0x0555, 0x1AAA, 0x1FFF)
marks = []
for k, off in enumerate(OFFS):
    vals = []
    for value in range(128):
        chip, bank = value >> 6, value & 0x3F
        vals.append(f'${img[chip * 0x80000 + bank * 0x2000 + off]:02X}')
    marks.append(rows(f'BankMark{k}', vals))

with open(out, 'w') as f:
    f.write('; Generated by gen-writecheck.py: do not edit.\n\n')
    f.write(f'NF = {NF}\n\n')
    f.write(rows('FTab0', [e[2][0] for e in entries]) + '\n')
    f.write(rows('FTab1', [e[2][1] for e in entries]) + '\n')
    f.write(rows('FTab2', [e[2][2] for e in entries]) + '\n')
    f.write(rows('FPreT', [str(e[1]) for e in entries]) + '\n')
    f.write(rows('FIdxOf', index_of) + '\n')
    for k, off in enumerate(OFFS):
        f.write(f'BANKMARK{k}_OFF = ${0xC000 + off:04X}\n')
    f.write('\n'.join(marks) + '\n')
print(f'{out}: {NF} follow opcodes')
