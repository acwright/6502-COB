# The revision audit

`audit.py` checks every board revision against the family's standard. [Tools/README.md](../README.md) says what each
script in this folder does. This file gives the rules for the parts of a board the audit reads that the boards' own
files don't explain.

## Mounting holes

- **A mounting hole is never in a schematic.** Each is a `MountingHole:` footprint placed on the PCB only, marked
  `board_only`, linked to no symbol, with its own hidden reference: H1, H2 and on. A symbol for a hole, a reference
  used twice or a `REF**` confuses the tools and anyone reading the board. The audit finds a hole by its
  `MountingHole` library or its `H` reference.
- **Numbering.** The ACE Board, the Keyboard Helper and the VCS Board number their corner holes H1 front-right, H2
  back-right, H3 back-left and H4 front-left. A new board numbers its holes in reading order, back row first and left
  to right. A hole keeps its number from one revision to the next, as every designator does.
- **Corner holes sit 6 mm from the board's edges** on every new board. The ACE Board, the ACE CF Adapter, the ACE SD
  Adapter and the Keyboard Helper keep 5 mm. A card or cart has no corner holes. The audit checks the distance and
  `REVISIONS.md` shows it in its *Holes* column.
- **The VERA Helper's 4 mm holes** are `MountingHole_4mm` footprints, H5 to H8, each with its 1.5 mm pad clearance.
