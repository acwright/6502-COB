# forge

One command for the files derived from this repository's data: the production files, board images, BOMs, build guides,
generated README sections, `REVISIONS.md`, the board logos and every CAD part. **You name what you're working on.** It makes that, checks
that, and touches nothing else.

```sh
Tools/forge/forge status                    # what's out of date here, and why; which boards need measuring
Tools/forge/forge make "Cart Shell"         # make what's out of date of what's named
Tools/forge/forge check "Cart Shell"        # check it: 0 faults before a push
Tools/forge/forge measure "ACE Board/1.1"   # measure one board, when its outline, holes or parts changed
Tools/forge/forge derive "top-cut/ACE Board/1.1"   # propose a top's shape from its board's data, by the rules, for review
Tools/forge/forge explain "plate-stl/ACE Single-Board Plate"   # what it's made from, what it writes, how it's checked
Tools/forge/forge list                      # every target
Tools/forge/forge apply                     # the editors, by name; forge apply NAME ARGS… runs one
```

A name is a part or a board as its files are named: `"Corner"`, `"ACE Board/1.1"`, `"KIM Single-Board Plate"`; or a kind (`top-stl`); or one
target (`"top-stl/ACE Board/1.1"`). `REPO:` in front names another repository. **With no name, `make` and `check` only list** what is out of
date and what each would cost. `--changed` runs that list, before a push that touched several things. `--all` is all five
repositories, and `--every` is every check there is: neither is ever for work on one thing.

## Measuring a board

`forge measure "Board/Rev"` reads one board's PCB and STEP into two files, `CAD/Boards/<Board>/Rev X/Outline.json` (its outline, holes and
named areas) and `Parts.json` (its parts and their 3D bodies). Every CAD part is made from those files and its own data; nothing else
reads a STEP, and only the mock-ups, which are pictures of the board, read a PCB.

A board is measured again only when its outline, holes or parts changed, or a 3D model on it did. `forge status` says so, by
comparing the PCB with the files, and `forge measure` stops at once when nothing moved. A trace, the silkscreen, a production export:
none of these needs it.

There are two files so that a moved part can't reach what uses only the outline and the holes: a plate and its drawings read `Outline.json`, and a
top's rules, a jig and the keycap sheets read `Parts.json` as well.

## The cost stop

`forge` records how long each target took and how much memory (`Tools/work/costs.json`, not tracked). A command that would take over 30 seconds,
or that has a target never timed on this computer, prints its list with the cost of each and **stops without running**. Decide
whether you need all of it. Then name less, or add `--go`.

## What's out of date

Git is the record. Every commit pushed to `origin/main` holds generated files that match its data, so a target may be
out of date only if a file it depends on differs from `origin/main`: changed in a commit not yet pushed, staged, changed on
disk, deleted or new.

- **data**: one of its inputs changed. It's made again.
- **code**: the tooling that makes it changed. It's made again, and a file is written only where it comes out
  different.
- **after**: a kind it needs is out of date. It's made after that one, and only if that one wrote a file it reads.
- **derive**: the measured data a top's shape came from changed. `forge derive` proposes it again, for review.
- **measure**: a board's outline, holes or parts changed in its PCB.

Nothing is stamped into the files and nothing is cached to decide this. One target is one output (a plate's cut file, its STL and its two
drawings are four targets), so approving a drawing remakes that drawing and nothing else. The boards a part uses come from its own
data file.

## Checks

A target `forge` makes is checked by making it in memory and comparing it with its files. Each board revision's derived files are checked
against its PCB (`revision-files`); the README sections, `REVISIONS.md`, the build guides and the logos by their own tools'
`--check`; and the checks that make nothing (the BOM, the libraries, the schematics, the label shapes, the card edges,
the logos' places, the production settings, the firmware twins, `Tools/` in sync, each plate's data and
its shared parts) run as they are. The machine's own test suite, `Tests/check-schematics.mjs` in the ACE, COB and KIM,
runs when its schematics change. The revision audit runs first. A check never writes a file the repository tracks.

`forge-scope` is the check on `forge` itself. `scope.json` lists edits and exactly what each may mark (the Cart Shell's data, a part moved
on the ACE Board, a plate's data). It fails if an edit marks more or less, or if a target's listed tooling isn't what it loads.

## The same file, made again

Some tools never write the same bytes twice: KiCad stamps the time into every Gerber, drill file and schematic PDF,
Chrome into a build guide, OpenCASCADE orders a STEP model's colors as it pleases, and an image saved by another
Pillow compresses differently. Their generators keep the file that's there when the new one is the same in all but
that (`same.py`): so a file changes in git only when the board, the guide or the picture really did, and a production
zip made from the Fabrication Toolkit's button in KiCad stays as good as one made here.

## Editors

Some tools change the KiCad files or the data themselves: the BOM fields, the production settings, the logos, a card
edge, a new revision, a solder jumper, the bus connectors, the libraries. They aren't made from anything, so forge never
runs one because something changed: `forge apply NAME ARGS…` runs one by name, from the repository's root, and
`forge apply` lists them. Then `forge make` and `forge check`.

Two tools only report, and run on their own: `revision-audit/gproof.py` compares two revisions' Gerbers, and
`consistency/table.py` prints every board's newest revision against the family's rules.

## The registry

`registry.json`, beside this file, says for each kind of target what it reads (`inputs`), which of its boards' measured data it reads
(`boards`), what it writes (`outputs`), which tooling makes it (`code`), which kinds it needs first (`needs`), how it's made (`make` or `build`) and how
it's checked (`check`). Its `apply` section names the editors. It's
data: edit it, not `cli.py`, to change what forge knows. A path is this repository's; `ALL:path` is that path in every
repository, `REPO:path` one repository's; a path ending in `/` is everything under it, and `*` matches across folders.
`exists:path` counts only a file added or deleted, for a kind that reads which files there are but not what's in them.

## The Python environment

`setup.sh` builds `Tools/work/venv` (ignored by git) from `requirements.txt`, the packages pinned, the same in every
repository. The tools that read and write 3D models and render the drawings run in it; `status`, `list` and
`explain` don't need it. It needs Python 3.12 from Homebrew (`brew install python@3.12`), since the pinned packages
need 3.12 or newer. Run it once, and again after `requirements.txt` changes:

```sh
zsh Tools/forge/setup.sh
```
