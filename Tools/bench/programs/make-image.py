"""The loader cart's fingerprinted loader image, 1 MB or 512 KB (from the linked size).

Usage: make-image.py <linked.crt> <linked.map> <out.crt>

- Window banks (every bank value except $3F): seeded random bytes from $00-$DF.
- The fixed bank (U1's bank 63, $E000-$FFFF): the linked code and vectors as they are;
  every other byte holds its own page number ($E0-$FE), and page $FF's spare bytes hold $FE.

So no flash byte outside the code is $FF or $E0 and above, except the fixed bank's page
numbers. A bad read that returns $E0-$FE names the fixed-bank page it came from; one that
returns $FF didn't come from the flash.
"""
import random
import re
import sys
import zlib

src, mapfile, out = sys.argv[1:4]
d = bytearray(open(src, 'rb').read())
assert len(d) in (0x100000, 0x80000), len(d)
NBANKS = 0x80 if len(d) == 0x100000 else 0x40
BANK = 0x2000
FIXED = 0x3F


def offset(value):
    chip, bank = value >> 6, value & 0x3F
    return chip * 0x80000 + bank * BANK


# The linked code's extent, from ld65's map: the FIXED segment's start and end.
seg = re.search(r'^FIXED\s+([0-9A-F]{6})\s+([0-9A-F]{6})', open(mapfile).read(), re.M)
code_start, code_end = int(seg.group(1), 16), int(seg.group(2), 16)
assert code_start == 0xE000, hex(code_start)

for value in range(NBANKS):
    if value == FIXED:
        continue
    rng = random.Random(0xC0DE + value)
    base = offset(value)
    d[base:base + BANK] = bytes(rng.randrange(0xE0) for _ in range(BANK))

fb = offset(FIXED)
for addr in range(code_end + 1, 0xFFFA):
    page = addr >> 8
    d[fb + addr - 0xE000] = page if page != 0xFF else 0xFE

ff_outside_code = sum(1 for i, b in enumerate(d) if b == 0xFF and not (fb <= i < fb + BANK))
ff_in_code = sum(1 for b in d[fb:fb + BANK] if b == 0xFF)
open(out, 'wb').write(d)
print(f'{out}: crc32 {zlib.crc32(d):08x}; code $E000-${code_end:04X}; '
      f'$FF bytes: {ff_outside_code} outside the fixed bank, {ff_in_code} in its code and vectors')
