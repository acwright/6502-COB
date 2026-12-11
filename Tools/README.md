# Tools

The scripts that keep this repository's files consistent: the BOMs, the revision register, the generated README
sections, the board images and the checks that hold it all together. They are the same in all five AC6502 KiCad
repositories ([AC6502-ACE](https://github.com/AC6502/AC6502-ACE), [AC6502-COB](https://github.com/AC6502/AC6502-COB),
[AC6502-DEV](https://github.com/AC6502/AC6502-DEV), [AC6502-KIM](https://github.com/AC6502/AC6502-KIM) and
[AC6502-VCS](https://github.com/AC6502/AC6502-VCS)).

They need Python 3, KiCad 10 in `/Applications/KiCad`, Node.js for the repository's `Tests/`, Pillow for the
board images, and fontTools with brotli for the board logos (`pip3 install --user pillow fonttools brotli`). forge's
Python environment (`Tools/forge/setup.sh`) needs Python 3.12 from Homebrew (`brew install python@3.12`). They are
written for macOS.

## This repository, or all five

A tool works on this repository by default. Add `--all` to work on all five, which must then be cloned side by side
in one folder (any name; the other AC6502 repositories can sit beside them):

```text
AC6502/
  AC6502-ACE/  AC6502-COB/  AC6502-DEV/  AC6502-KIM/  AC6502-VCS/
```

## forge

[`forge/`](forge/README.md) is the one command for everything derived from the repositories' data, and for every
check. Name what you're working on:

```sh
Tools/forge/forge status              # what's out of date, and why; which boards need measuring
Tools/forge/forge make "Cart Shell"   # make what's out of date of what's named
Tools/forge/forge check "Cart Shell"  # check it: 0 faults before a push
```

With no name, `make` and `check` only list what's out of date and what each would cost, and `--changed` runs that list. A long run stops
and says what it costs first. A board is measured once, by `forge measure "Board/Rev"`, and again only when its outline, holes or parts change.

## What's here

| Folder | What it does |
|---|---|
| `bom/` | `gen_bom.py` writes `BOM.md` and the carts; `apply.py` writes the parts catalog (`catalog.json`) into the KiCad files; `check.py` checks they all agree. `digikey.py` and `mouser.py` look parts up, with API keys from `Tools/.env`, which git ignores. |
| `production/` | The production files' one set of settings (`options.json`), the pinned Fabrication Toolkit (`plugin.json`), and the rotations its table gets wrong (`rotations.json`). `toolkit.py` runs the plugin headlessly for `forge make` (`revision.py` makes each revision's production files, schematic PDF, STEP model and images); `production.py --sync` writes the settings into every revision's folder, where the plugin's window reads them, and the plugin's `FT Rotation Offset` field onto each part `rotations.json` names on every revision not yet made. `--check` fails on a drifted setting, an unpinned plugin, a missing or stray offset field, or a placement file whose rotations aren't the plugin's. Every setting is explained in its README. |
| `revision-audit/` | `audit.py` checks every revision against the family's standard, including the IC silk rule (on a revision not yet made, a through-hole IC shows its value and a surface-mount IC hides it; designators and values sit centered at the footprint's short ends) and the reference size (1.0 mm, 0.15 mm stroke); `register.py` writes `REVISIONS.md`; `labels.py` gives each revision its label; `newrev.py` starts a new revision; `gproof.py` compares two revisions' Gerbers (`--no-fill` without the pours' fills); `jumper.py` sets a solder jumper's default as made (bridged or open) on a revision not yet made; `cadcheck.py` checks the top panels fit their boards. Its [README](revision-audit/README.md) gives the rules for mounting holes. |
| `jumpers/` | Writes `Hardware/README.md`'s *Jumpers* section, and checks every jumper on every revision is in it. |
| `offboard/` | Writes `Hardware/README.md`'s *Off-board headers* section from the newest PCBs. |
| `bios/` | Writes `Hardware/README.md`'s *Works with the stock BIOS* section from `Tools/data/bios.json`, and checks every revision has an entry. `gen.py --all --out PATH` writes the family's chart. |
| `schematic/` | Draws and checks the 6502 bus, cart and card connectors (`busfix.py`, `check.py`), and sets each global label's shape from the signal's flow (`flow.py`). |
| `library/` | Checks the KiCad libraries are the same in all five repositories, and renames parts across them. |
| `board-images/` | Renders the board images in `CAD/Images/`, for `forge make`. |
| `cad/` | The CAD parts and their drawings: each plate and each top from its own data file beside it, the jigs, the enclosure bases and the keycap sheets, made by `forge` and checked against the PCBs. `forge derive` proposes a top's shape from its board by the rules in `cad/tops.py`. The family's standards for plates and tops are in its README. `chips.py` puts each socketed chip into its socket in a board's 3D models, by the one rule in `chips.json` (a socket's size gives its chip, KiCad's plain chip seated on the socket's top; a module's socket is left for the module's own model), so the images, the STEP and the measured data show the board as built; `forge apply chips` runs it. |
| `consistency/` | `table.py --all` prints every board's newest revision against the family's rules. |
| `firmware/` | `twins.json` lists the firmware kept as copies in more than one repository, such as the Storage Card Pro's SCP Controller (AC6502-COB) and the ACE SD Adapter's ASDA Controller (AC6502-ACE). `twins.py` fails if a copy differs from its twin anywhere but the files it may differ in, or if a tracked `.uf2` wasn't built from the sources beside it. |
| `measure/` | Measures one board, from its PCB and its STEP, into `CAD/Boards/`: the data every CAD part is made from. `forge measure` runs it. |
| `printed/` | The printed parts, each from a data file that lists its shape as plain steps (a block, a boss, a hole, a cut). `printed.py` makes the STL, `drawing.py` the dimensioned drawing. A new part needs a data file and no new script. |
| `cardedge/` | `standard.json` is the one card edge every card and cart shares: the outline, a cart's shell holes, no mask on the tab and no paste on the fingers. `cardedge.py` applies it to a revision not yet made, and checks every newest revision against it; revisions still waiting for their fix are listed in `Tools/data/cardedge.json`. |
| `logos/` | `standard.json` is where a board's logo goes: on a card or cart, reading bottom to top on the left, 2.5 mm from the edge and centered on the body; on a breadboard helper, flat under the pin rows and centered on them; on any other board, along an edge on the line of its corner holes. `placement.py` moves the logo of a revision not yet made to its place, and checks every newest revision not yet made; logos still waiting for their move, and the owner's exceptions, are listed in `Tools/data/logos.json`. `generate.py` draws a logo, "6502" and the board's name in Bebas Neue (`OFL.txt`), from the font's outlines to the design in `design.json`: `generate.py "Board" H --png` writes the footprint `6502 <Board> Logo <H>mm` and its picture in `CAD/Logos/`, and `--check` compares every footprint in the `6502 Logos` libraries with the logo drawn from its name. KiCad copies a footprint into the PCB when it is placed, so a redrawn logo reaches a board only through `embed.py`: `embed.py --apply` puts the library's logo into every revision not yet made, keeping the print's center (run `placement.py --check` after), and `--check` fails on any whose embedded logo differs from the library's. Made revisions keep the logo they were made with. |
| `build-notes/` | Builds the printed build guides, one for each computer and revision line, into `Docs/Build Guide/Rev X/<computer> Build Guide.pdf`. A guide's pages are written in `Tools/data/build-notes/rev10.py` and `rev11.py`, with the blocks in `guide.py` and figures drawn from the boards' PCB files (`figs.py`, `pcb.py`); its jumper table comes from `jumpers.json` and its labels from `BOM.md`. `guides.py` builds each guide for `forge make`, through KiCad and Google Chrome; a guide whose pages come out the same keeps its PDF. |
| `bench/` | The bench's test programs and runners. A runner builds its program with cc65, sends it to a machine over the serial port (or to AC6502-EMULATOR with `--emulator`), and logs the run in the machine's repository: `Bench/LOG.md`, with the raw logs in `Bench/logs/<date>-<session>/` and a pointer in each other repository whose board was used. A run can't be made without being logged. `index.py --board NAME` gathers one board's entries from all five logs. Its README has the whole of a session. |

## Data

`Tools/data/` holds this repository's own records, and is the one part of `Tools/` that differs between the
repositories:

| File | What it holds |
|---|---|
| `orders.json` | Each revision's order, status, test result and label. |
| `assignment.json` | Which catalog part each reference on each revision is. |
| `jumpers.json` | What each jumper is for, how it's shipped and what to do with it. |
| `offboard.json` | Exceptions to the off-board header rules. |
| `bios.json` | Whether each revision works with the stock BIOS: its category, a one-line reason and the reason's source. |
| `tindie.json` | Stock on each board's Tindie listing, as last read. |
| `cardedge.json` | Newest revisions that don't meet the card edge standard yet, and the item that fixes each. Only in the repositories with cards or carts. |
| `logos.json` | Newest revisions not yet made whose logo isn't in its place yet, with the item that moves each (`pending`), and the boards the owner ruled keep their logo where it is, with the reason (`exceptions`). |
| `build-notes/` | This repository's build guides: `rev10.py` and `rev11.py`, the pages of each revision line's guide, with any helpers named `_<computer>_*.py`, and `built.json`, the digest each guide was last built from. |

A change to one board's records is a commit to this repository only. `Tools/work/` holds generated files, such as
the audit and the cache, and git ignores it.

## Changing a tool

Everything else in `Tools/` is shared. Edit it in any repository, then copy it to the other four and commit all five:

```sh
python3 Tools/sync.py           # copy this repository's shared files to the four beside it
python3 Tools/sync.py --check   # are all five the same? forge check runs this
```

## Recording an order and an arrival

`Tools/data/orders.json` records what has happened to each revision, under keys of the form `"ACE|ACE Board|1.1"`.
`revision-audit/register.py` writes `REVISIONS.md` and the README's *Which revision to make* table from it.

When a revision is ordered:

1. **Move its key** in `orders.json` from `drawn` into `ordered`, with a note such as "JLCPCB order Y104, 2026-11-28
   (PCBs only); not yet arrived". `register.py` looks in `drawn` before `ordered`, so the key must leave `drawn`.
2. **Take the board out of `pending`** in `Tools/data/logos.json`, if it is there.
3. **Make and check the board:** `Tools/forge/forge make "Board/Rev"`, then `Tools/forge/forge check "Board/Rev"`.
   The audit runs, and `REVISIONS.md`, `BOM.md` and the rest are made again.
4. **Read the `BOM.md` diff.** An ordered board gains the *Known issues* rows written for made boards. By hand,
   change the README's "drawn and not yet made" wording and the revision's heading in `REVISIONS.md`'s History.

An ordered revision counts as made from then on: the production check stops comparing its placement files.

When the boards arrive:

1. **Compare the order with the files.** Download JLCPCB's order zip (`AC6502_<Board>_<Rev>_Y105.zip`, with the
   Gerbers and drill files under `<id>/yg/`). Extract it, and the tracked production zip
   (`git show HEAD:"Production/<Board>/Rev X/<file>.zip"`), into two separate empty folders, and `cmp` every file.
2. **Move the key** from `ordered` to `made`, as `["Y105", "<order date>", "<commit of the production zip>"]`, when
   every file is the same. If JLCPCB won't serve the zip, move it to `made_unchecked` with a note instead, and
   `REVISIONS.md` shows "Made, not compared".
3. **Update the label's reason** under `labels` in `orders.json`: "Not yet made" becomes what is now true. Then
   `forge make` and `forge check` the board.
4. **Change the hand-written text:** the revision's History heading in `REVISIONS.md` ("drawn, not yet made" becomes
   `**Rev X**`) and its last bullet; the board's **Status** line in `Hardware/README.md`; the revision's reason
   ("Not yet built") and source in `Tools/data/bios.json`; and the firmware READMEs that name the revision. Then
   `forge make` again, because `bios.json` feeds `Hardware/README.md`'s *Works with the stock BIOS* section.

## Parts for a new board

Every through-hole board in the family is built from one kit of common parts, which hobbyists already have. A new
through-hole design takes each part's value and footprint from this table; a part the table doesn't cover is raised
with the change. The reference boards are the ACE Board 1.1 (the computer core and the I/O decode) and the COB's
Backplane Pro 1.1 (the oscillator, the LM555 and 2N3904 reset, the barrel jack and the power switch). Made revisions
keep the parts they were made and tested with.

| Part | Values | Footprint | Part number |
|---|---|---|---|
| Resistor, 1/6 W | 330, 1k, 10k, 47k, 100k, 1M (4.7k in the catalog) | `R_Axial_DIN0204_L3.6mm_D1.6mm_P5.08mm_Horizontal` | Yageo `MFR-12FTF52-*` |
| Ceramic capacitor | 100 nF, 1 µF, 2.2 nF, 22 pF (3.3 nF, 33 pF in the catalog) | `C_Disc_D5.0mm_W2.5mm_P2.50mm` | KYOCERA AVX SR series: SR205C104KAR, SR205E105MAR, SR155C222KAR, SR151A220JAR |
| Electrolytic | 10 µF | `CP_Radial_D4.0mm_P1.50mm` | Panasonic EEA-GA1C100 |
| Small-signal diode | BAT85 (Schottky), 1N914 | `D_DO-35_SOD27_P7.62mm_Horizontal` | Vishay BAT85S-TR, onsemi 1N914 |
| NPN transistor | 2N3904 | `TO-92_Inline` | onsemi 2N3904BU |
| LED | 3 mm, color the builder's choice | `LED_D3.0mm` | Würth 151031VS06000 |
| Logic and other ICs | 74HC00, '02, '30, '138, '163, '573, LM555, MM74C922, MAX232 … | `DIP-n_W7.62mm_Socket_LongPads` / `DIP-n_W15.24mm_Socket_LongPads`, socketed | 3M 4800-series sockets (`socket-dip-*`) |
| BIOS ROM (AT28C256) | | `DIP_Socket-28_W11.9mm_W12.7mm_W15.24mm_W17.78mm_W18.5mm_3M_228-1277-00-0602J`: takes a ZIF or an ordinary socket | the only part in a ZIF socket |
| Other EEPROMs (the KC Monitor's AT28C64) | | `DIP-28_W15.24mm_Socket_LongPads` | |
| CPU oscillator | 1 MHz DIP-14 can, soldered (the ACE: 16 MHz, divided) | `Oscillator_DIP-14` | ECS-100AX-010 (16 MHz: ECS-100AX-160) |
| ACIA crystal | 1.8432 MHz | `Crystal_HC49-U_Vertical` | Abracon AB-1.8432MHZ-B2 |
| Power input | 5 V, center positive | `BarrelJack_Horizontal` | Same Sky PJ-102AH |
| Power switch | | `6502 Parts:Power Switch` | E-Switch 400MSP1R6BLKM6QE |
| Reset button | | `SW_PUSH_6mm_H5mm` | Same Sky TS02-66-50-BK-160-LCR-D (5 mm tall) |
| Off-board header, single-board machine | | `PinHeader_1x02_P2.54mm_Vertical` | cut from a Sullins PRPC040SAAN-RC strip |
| Off-board header, multi-board machine | | `JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical` | JST B2B-XH-A |
| DIP switch (IO ENABLE) | 8-way | `SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm` | CTS 206-8 |
| Trimmer | 10k | `6502 Parts:Trimmer 3386F` | Bourns 3386F-1-103LF |
| Test points | VCC, GND; CLK | `TestPoint_Pad_2.5x2.5mm`; `TestPoint_Pad_1.0x1.0mm` | |
| Card slot, 6502 BUS header | | `6502 Parts:6502 Card Slot`, `6502 Parts:6502 Bus Connector` | TE 5-5530843-4; Würth 61204021621 (keyed box header) |
| GPIO port | 2×6 | `6502 Parts:6502 GPIO Connector` | Adam Tech BHR-12-VUA |
| Pin headers, sockets, shunts | | `Connector_PinHeader_2.54mm` / `Connector_PinSocket_2.54mm` | Sullins PRPC040SAAN-RC / PRPC040DAAN-RC strips; shunt Amphenol 63429-202LF |

- **A value names the part as fitted:** "1 MHz", not "OCXO-14"; "W65C21N", not "65C21"; "BAT85", not "D_Schottky".
  The BOM reads the value. A part that isn't fitted says so in its value ("DNP: …").
- **No board has a diode in its power path,** so the table has no power diode: every board runs at the supply's full
  5 V. Power comes in on the barrel jack, never a screw terminal, wired straight to the power switch. The COB's
  Clock Card takes the jack straight to `VCC`, with no switch, and the VCS Main Board, a surface-mount board, keeps
  its USB-C input.
- **A backplane carries no decoupling capacitors.** Each card that plugs in has 100 nF on each of its own chips.
- **The 5.00 mm-pitch disc capacitors** (the SR215 series) are only on made boards, such as the Keypad Helper Rev 1.0.
- **Which off-board header a board takes** follows the kind of build: the rule is under *Off-board headers* in each
  repository's `Hardware/README.md`.

## Scripting a board with pcbnew

`pcbnew` is only in KiCad's own Python:
`/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3`. In KiCad 10.0.3 it
crashes easily, and a crash puts a macOS crash window on the screen. A script that edits a board follows these rules:

- **Read before you remove.** After `board.Remove(item)`, any object read earlier in the same process can dangle
  (pcbnew prints `detected a memory leak of type 'PCB_TRACK *'`), and the process segfaults, often during Python's
  shutdown. Read every list and every footprint first, collect what goes, remove it all last, then save.
- **Skip Python's shutdown.** End with `sys.stdout.flush()` and `os._exit(0)` after `pcbnew.SaveBoard(...)`, on the
  error path too, so the interpreter's final clean-up never touches a dangling object.
- **Hold the board.** Keep `LoadBoard()`'s result in a variable for as long as its footprints are used.
- **Never call `pcbnew.WriteDRCReport`.** It always segfaults outside KiCad. Run `kicad-cli pcb drc` instead.

After any run, `ls ~/Library/Logs/DiagnosticReports/Python-*.ips` shows whether it crashed, even if its output looked
fine.

### Other traps in KiCad's files and tools

- **Never write a file KiCad has open.** A `~*.lck` lock file beside it means KiCad has it open.
- **More calls segfault:** the zone filler (`ZONE_FILLER`), editing a zone's outline, and `Flip()` on a footprint
  that isn't on the loaded board. A pipe into `grep` hides the crash's exit status, 139: check `pipestatus` in zsh.
- **After a `Remove`, do the next step in a new process.** Delete dangling tracks with `Tools/schematic/drcprune.py`,
  which asks KiCad's DRC for them round by round. A hand-written test misses tracks that end inside a via, and cuts
  real routes.
- **A pcbnew save rewrites more than the board.** It rewrites `.kicad_pro` and `.kicad_prl` with defaults (restore
  them from git), and it rewrites a KiCad 9 file in KiCad 10's format, reordering its items. Compare Gerbers as
  geometry or as sorted lines, with `revision-audit/gproof.py`, which ignores pad and drill sizes; for a swap that
  changes those, count the drill hits per tool, or trust only gproof's byte-wise `DIFF` lines. Every save also
  reorders a logo's polygons, so run `Tools/forge/forge apply logo-embed REPO "Board" REV` after the last save, and
  edit logos only as text. Check the saved file (its footprints, tracks and pads, DRC and parity), not the exit code.
- **Moving parts or tracks by editing the `.kicad_pcb` text** leaves the project files alone, but makes the saved pour
  fill stale. Refill it with `kicad-cli pcb drc --refill-zones --save-board`.
- **There is no headless "Update PCB from Schematic".** Build a board by `FootprintLoad(lib_dir, name)` for each
  component in the netlist, with `SetPath(KIID_PATH('/'+tstamp))`, `SetSheetname('/')`, `SetSheetfile(...)`, its
  fields and its pads' nets; then `kicad-cli pcb drc --schematic-parity` proves the link. The family's PCBs put the
  board's corner at (100, 75).
- **In KiCad's own "Update PCB from Schematic", tick "Update footprint fields from symbols",** or parity reports
  `footprint_symbol_field_mismatch` (the dialog's own count leaves these out).
- **Swapping or updating a footprint by script:** `FOOTPRINT` has no `GetFieldByName` (use `HasField` and
  `GetField`). After `FootprintLoad`, copy the position, orientation, path, sheet name and file, attributes, fields,
  each pad's net and each pad's `SetPinFunction` and `SetPinType`, or the copper Gerbers' pad attributes differ.
  There is no headless "Update Footprints from Library" either: set the library copy's orientation and position to the
  board's, `Duplicate()` its graphics in, and set each pad's shape, size, corner ratio, drill and layers from the
  library's pad (stop if any pad would move); add the new items, and remove the old ones last. For a part on the
  bottom side, flip it to the top, update it, and flip it back.
- **Footprint snap points** (`(point (at X Y) …)` on F.Fab, in DIP sockets, D-subs and others) are in board
  coordinates: moving or rotating a footprint as text must move its points too.
- **A script that writes a `.kicad_sch`** must keep three UUIDs the same: the file's top-level `(uuid …)`, every
  symbol's `(instances (project … (path "/<uuid>")))`, and the `sheets` and `top_level_sheets` UUID in the
  `.kicad_pro`. Otherwise every unlabeled net vanishes from the netlist and ERC calls those wires dangling. Grep the
  three UUIDs, and count the nets in a fresh `kicad-cli sch export netlist`.
- **When parsing a kicadsexpr netlist,** end the components section at `(libparts`.
- **`.kicad_pro` `drc_exclusions` entries** are `[ "type|x_nm|y_nm|mainUuid|auxUuid", "" ]`, matched exactly and
  kept sorted. kicad-cli's JSON gives the UUIDs but not the marker's position: for `pth_inside_courtyard` it is
  `pad.GetPosition()`; for `courtyards_overlap` it is `A.Collide(B, 0, None, loc)` with
  `A = fpA.GetCourtyard(pcbnew.F_CrtYd)`. Prove an exclusion with `kicad-cli pcb drc --exit-code-violations` at the
  default severities.
- **`kicad-cli` reads only `KICAD10_3DMODEL_DIR` reliably,** and KiCad 10's library has `.step` models, not `.wrl`.
