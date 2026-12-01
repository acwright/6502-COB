# Production files

Every board's production files (`Production/<Board>/Rev X/`: the Gerber zip, `bom.csv`, `positions.csv`,
`designators.csv` and `netlist.ipc`) are made by one tool, the **Fabrication Toolkit** (bennymeg's JLC plugin for
KiCad), with one set of settings. They're made in one of two ways, and both must give the same files:

- **In KiCad's PCB editor**, from the plugin's button. The plugin reads its settings from
  `fabrication-toolkit-options.json` in the revision's folder.
- **Headlessly**, by `forge build` (`production/revision.py`), which runs `toolkit.py` on a scratch copy of the
  revision.

`options.json` here is the one set of settings. `production.py --sync` writes it, byte for byte, as every
revision's `fabrication-toolkit-options.json`, and `toolkit.py` reads it directly. `plugin.json` pins the plugin
itself. `rotations.json` corrects the plugin's rotation for the package its table gets wrong, through a field that
`production.py --sync` writes onto each part of that package (see *Rotations the plugin's table gets wrong*).
`production.py --check`, run by `forge check`, fails if any of them drift.

Why it matters: until 2026-11-13 the headless runner hard-coded **AUTO TRANSLATE** off while the
window had it on. The placement files of 22 unmade revisions came out with their surface-mount chips rotated 90° to
180° from what JLCPCB's assembly needs. No board was made from them.

## The settings

| Setting (key in the file) | Value | What it does, and why this value |
|---|---|---|
| `AUTO TRANSLATE` | `true` | Adds the plugin's `transformations.csv` corrections to `positions.csv`: rotations for SOIC, SOT-23, TSSOP and other packages whose zero angle in KiCad differs from JLCPCB's. **Must be on.** Every made board's placement file was written with it on (checked against the plugin on 2026-11-13: 999 of 1,002 placed parts agree; the three that don't are below). For `SOT-23-5` the table is 90° short, and a field on each part makes up the difference: see *Rotations the plugin's table gets wrong*. |
| `AUTO FILL` | `false` | Off: the plugin exports the zone fills saved in the board. Refill before making production files: `kicad-cli pcb drc --refill-zones --save-board`. Then the saved board and the Gerbers always agree. |
| `EXCLUDE DNP` | `true` | Leaves parts marked *Do not populate* out of `bom.csv`. They're left out of `positions.csv` either way. |
| `ALL_ACTIVE_LAYERS` | `false` | Off: the zip holds what JLCPCB uses, namely copper, mask, paste, silkscreen, the outline and the drill files. On, it also adds Fab, Courtyard, User and Adhesive layers, which JLCPCB ignores. Some older made zips have them. |
| `EXTRA_LAYERS` | `""` | No extra layers. |
| `EXTEND_EDGE_CUT` | `false` | Would send User.1 as a V-cut layer. No board is panelised. |
| `ALTERNATIVE_EDGE_CUT` | `false` | Would send User.2 as the outline instead of Edge.Cuts. The outline is Edge.Cuts. |
| `ARCHIVE_NAME` | `""` | Empty: the plugin names the zip `<title>_<rev>.zip` from the title block, with spaces as `_`, and the CSVs plainly. This is the name the window and `forge build` both give. When the title changes (to `AC6502 <Board>`, for example), a regenerated revision's zip takes the new name, and `forge build` removes the old one. A made revision's zip is never regenerated. |
| `BACKUP_OPT` | `true` | In plugin 5.3.0 the logic is inverted: it makes a timestamped backup zip when this is **false** (`thread.py`, `if not self.options[BACKUP_OPT]`). `true` means no backups. The git history keeps every version. |
| `OPEN BROWSER` | `true` | Opens the output folder after a run from the window. It changes no file, and `toolkit.py` never opens one. |

The window rewrites the file every time it runs, with Python's `json.dump`, in the same form `options.json` is
written in. A run that changes nothing leaves the file unchanged. If you untick a box in the window, the file
changes and `production.py --check` fails: put it back with `production.py --sync`, or change the standard here
for every board.

## Rotations the plugin's table gets wrong

The plugin's `transformations.csv` gives each package one rotation correction, and for `SOT-23-5` that correction is
90° short. On 2026-11-28 the owner ordered the ACE SD Adapter Top 1.1 with JLCPCB assembly. Its U5, an AP2112K-3.3 on
KiCad's `Package_TO_SOT_SMD:SOT-23-5`, sits at 0° with pad 1 at top left, where the silkscreen's pin-1 mark is. The
table's `^SOT-23` row, which also matches `SOT-23-5`, sent U5 at 180°. JLCPCB's placement preview then showed the
chip's pin-1 dot at top right. One turn left (90° counter-clockwise, to 270°) put the dot at top left, over pad 1. So
JLCPCB needs KiCad's angle plus 270° for this footprint, where the table gives KiCad's angle plus 180°.

The plugin takes a correction for a single part from a field on its footprint: `FT Rotation Offset`, or, failing
that, `Rotation Offset` or `RotOffset` (`process.py`, `_get_rotation_offset_from_footprint`). It adds the field's value
last, after the bottom side's `180 - r` and after the table's row, whether `AUTO TRANSLATE` is on or off, and takes the
sum modulo 360 (`generate_tables`). The window and `toolkit.py` both read the field from the PCB, so both give the same
file. `rotations.json` lists the footprints that need the field, each with its reason:

| Footprint | `FT Rotation Offset` | JLCPCB's rotation, top side |
|---|---|---|
| `SOT-23-5`, and `SOT-23-5_HandSoldering`, which has the same pads in the same order | `90` | KiCad's angle + 270° |

`production.py --sync` writes the field onto every part with one of these footprints, on every revision not yet
made, in both the schematic symbol and the PCB footprint. With the field in both,
`kicad-cli pcb drc --schematic-parity` stays clean and *Update PCB from Schematic* has nothing to change. The field is
hidden, on the Fab layer like the supplier fields, so no silkscreen, fab drawing or schematic prints it. `--sync` also
takes any rotation offset field off every other part of those revisions. Made and ordered revisions keep the files
JLCPCB received, so their parts get no field.

After adding a part with one of these footprints to a revision, run `production.py --sync` before making the
revision's production files. The check fails until you do.

The evidence covers `SOT-23-5` on the top side only. On the bottom side the plugin adds the field after `180 - r`, as
it adds the table's row, so a bottom-side `SOT-23-5` would go out at `(180 - r) + 270`. No board has one. The table's
`^SOT-23` row also catches the three-pin `SOT-23` (Q1 on the VCS Main Board), `SOT-23-6` and `SOT-23-8`. Those keep
the table's 180° until a board shows otherwise. A new row in `rotations.json` is a reviewed change, like a plugin
update: give its reason in `why`, run `production.py --sync`, regenerate each revision it changes with `forge build`,
and run `forge check`.

## The plugin

`plugin.json` records the plugin's version (5.3.0) and a SHA-256 of each of its files, in the copy KiCad 10's
window runs: `~/Documents/KiCad/10.0/3rdparty/plugins/com_github_bennymeg_JLC-Plugin-for-KiCad/`. The 8.0 and 9.0
folders hold older copies with different code. Nothing uses them.

KiCad's Plugin and Content Manager can update the plugin on its own. Pin it there (*Pin* on the installed
package), so it stays at the version recorded here.

### Updating the plugin

1. Update it in the Plugin and Content Manager.
2. Read its changes, especially `process.py` (`generate_tables`, `generate_positions`), `thread.py` and
   `transformations.csv`. If the new table corrects `SOT-23-5` itself, or the plugin reads `FT Rotation Offset`
   differently, change `rotations.json` to match.
3. Regenerate one surface-mount card with `forge build --force production/<Board>/<rev>`, and compare its `positions.csv` with the last one. Then
   regenerate every revision that isn't made, and run `production.py --all --check`.
4. Record it: `Tools/forge/forge apply production-pin VERSION` rewrites `plugin.json` from the installed
   files. Change this README if a setting changed meaning. Then sync and commit all five repositories.

Steps 3 and 4 go in that order on purpose: `toolkit.py` refuses an unpinned plugin. For step 3, pin it in a scratch
checkout first, or compare by running the plugin's window on one board.

## The check

`production.py --check` (`--all` for the five repositories):
- every revision folder's `fabrication-toolkit-options.json` is `options.json`, byte for byte;
- the plugin's files match `plugin.json`;
- on every revision not yet made, each part whose footprint `rotations.json` names carries `FT Rotation Offset`
  with that row's value, in the schematic and in the PCB, and no other part carries a rotation offset field
  (`FT Rotation Offset`, `Rotation Offset` or `RotOffset`). No part carries the plugin's position offset or layer
  override fields (`FT Position Offset`, `FT Layer Override` and their short forms), which the check doesn't model;
- every revision not yet made has a `positions.csv` whose parts and rotations are what the plugin gives. The check
  recomputes them from the PCB and the pinned `transformations.csv`, following the plugin's own rules (`process.py`,
  `generate_tables`): a part is placed unless it's `exclude_from_pos_files` or DNP, or its designator contains `**`.
  Its rotation is the footprint's (`180 - r` on the bottom), plus the first matching row of the table, plus the
  part's `FT Rotation Offset`, modulo 360.

Made and ordered revisions keep what JLCPCB received, so the check doesn't compare them.

## Made and ordered boards whose placement file differs from the standard

The MAX232 (U1) on the Serial Card 1.0, and both MAX232s (U1, U2) on the Serial Card Pro 1.0, were sent at 0°. The
standard gives 270°. Their footprint was then `6502 Parts:MAX232D`, which no row of the table matches. The library
rename to `6502 Parts:SOIC-16` (by shape, not part number) now matches `^SOIC-`. The footprint has KiCad's SOIC-16
orientation (pin 1 top left, pads within 0.02 mm of `Package_SO:SOIC-16_3.9x9.9mm_P1.27mm`). So 270°, which is what
the 74HC138 beside it on the same cards was sent at, is right for it. Both cards are tested, so the 0° was corrected
at JLCPCB's review or the chip was fitted by hand. The unmade Rev 1.1s carry 270°.

The AP2112K-3.3 (U5, `SOT-23-5`, at 0° in KiCad) on the ACE SD Adapter Top 1.1 was sent at 180°, the table's angle.
The standard now gives 270°. The owner turned U5 to 270° in JLCPCB's placement review on 2026-11-28 (order Y106); that
turn is the evidence for `rotations.json`. The revision's files stay as JLCPCB received them.

The 74HC1G04 (U8, `SOT-23-5`, at 180° in KiCad) on the Flash Cart 1.0 is at 0° in its `positions.csv`, the table's
angle. The standard now gives 90°. No assembly has used that row: the cart was drawn to be built at home with a
stencil, the tested carts were built by hand, and its `bom.csv` had no LCSC numbers when the boards were ordered
(order Y97, 2026-09-20; they were added on 2026-11-09). A Rev 1.0 assembled by JLCPCB from these files needs U8 turned
to 90° in the placement review. The unmade Rev 1.1 carries 90°.
