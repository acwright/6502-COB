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
| `revision-audit/` | `audit.py` checks every revision against the family's standard, including the IC silk rule (on a revision not yet made, a through-hole IC shows its value and a surface-mount IC hides it; designators and values sit centered at the footprint's short ends) and the reference size (1.0 mm, 0.15 mm stroke); `register.py` writes `REVISIONS.md`; `labels.py` gives each revision its label; `newrev.py` starts a new revision; `gproof.py` compares two revisions' Gerbers (`--no-fill` without the pours' fills); `jumper.py` sets a solder jumper's default as made (bridged or open) on a revision not yet made; `cadcheck.py` checks the top panels fit their boards. |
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
