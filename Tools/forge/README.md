# forge

One command for every file derived from this repository's data: the production files, board images, BOMs, build
guides, generated README sections, `REVISIONS.md`, the board logos and every CAD part. It makes only what changed,
and checks only what changed.

```sh
Tools/forge/forge status            # what's stale here, and why
Tools/forge/forge status --all      # in all five repositories, cloned side by side
Tools/forge/forge build             # make what's stale, in order; --dry-run says what it would make
Tools/forge/forge check             # check what changed since origin/main: 0 faults before a push
Tools/forge/forge check --every     # every check, whatever changed
Tools/forge/forge verify            # make the CAD parts in memory and compare them with their files
Tools/forge/forge derive TARGET     # propose a top's shape from its board, by the rules, for review
Tools/forge/forge explain TARGET    # what a target is made from, what it writes, how it's checked
Tools/forge/forge list              # every target
Tools/forge/forge apply             # the editors, by name; forge apply NAME ARGS… runs one
```

`forge derive` is for a board that changed, or a new one. To change one opening in a top, edit the top's data file and
run `forge build` (`cad/README.md`).

Every command takes `--json`. `--fetch` runs `git fetch` first.

## Targets

A target is `REPO:kind`, or `REPO:kind/instance` for a kind with one target a board revision:
`COB:bom`, `ACE:production/ACE Board/1.1`. On the command line `REPO:` may be left out for this repository, and `*` and
`?` match: `production/ACE Board/*`, `*:cad`.

## What's stale

Git is the record. Every commit pushed to `origin/main` holds generated files that match its data, so a target may be
stale only if a file it depends on differs from `origin/main`: changed in a commit not yet pushed, staged, changed on
disk, deleted or new.

- **data**: one of its inputs changed. It's made again.
- **code**: the tooling that makes it changed. It's made again, and a file is written only where it comes out
  different.
- **after**: a kind it needs is stale. It's made after that one, and only if that one wrote a file it reads.

Nothing is stamped into the files and nothing is cached to decide this.

## Checks

`forge check` checks every target whose inputs, tooling or outputs changed since `origin/main`, or that needs a kind
that did: a CAD part is made in memory and compared with its files; each board revision's derived files are checked
against its PCB; the README sections, `REVISIONS.md`, the build guides and the logos are checked by their own tools'
`--check`; and the checks that make nothing (the BOM, the libraries, the schematics, the label shapes, the card edges,
the logos' places, the production settings, the firmware twins, `Tools/` in sync, each machine's assembly file and
its shared parts) run as they are. The machine's own test suite, `Tests/check-schematics.mjs` in the ACE, COB and KIM,
runs when its schematics change. The revision audit runs first. A check never writes a file the repository tracks.

## The same file, made again

Some tools never write the same bytes twice: KiCad stamps the time into every Gerber, drill file and schematic PDF,
Chrome into a build guide, OpenCASCADE orders a STEP model's colours as it pleases, and an image saved by another
Pillow compresses differently. Their generators keep the file that's there when the new one is the same in all but
that (`same.py`): so a file changes in git only when the board, the guide or the picture really did, and a production
zip made from the Fabrication Toolkit's button in KiCad stays as good as one made here.

## Editors

Some tools change the KiCad files or the data themselves: the BOM fields, the production settings, the logos, a card
edge, a new revision, a solder jumper, the bus connectors, the libraries. They aren't made from anything, so forge never
runs one because something changed: `forge apply NAME ARGS…` runs one by name, from the repository's root, and
`forge apply` lists them. Then `forge build` and `forge check`.

Two tools only report, and run on their own: `revision-audit/gproof.py` compares two revisions' Gerbers, and
`consistency/table.py` prints every board's newest revision against the family's rules.

## The registry

`registry.json`, beside this file, says for each kind of target what it reads (`inputs`), what it writes (`outputs`),
which tooling makes it (`code`), which kinds it needs first (`needs`), the command that makes it (`build`) and how
it's checked (`check`). Its `apply` section names the editors. It's
data: edit it, not `cli.py`, to change what forge knows. A path is this repository's; `ALL:path` is that path in every
repository, `REPO:path` one repository's; a path ending in `/` is everything under it, and `*` matches across folders.
`exists:path` counts only a file added or deleted, for a kind that reads which files there are but not what's in them.

## The Python environment

`setup.sh` builds `Tools/work/venv` (ignored by git) from `requirements.txt`, the packages pinned, the same in every
repository. The tools that read and write 3D models and render the drawings run in it; `status`, `list` and
`explain` don't need it. Run it once, and again after `requirements.txt` changes:

```sh
zsh Tools/forge/setup.sh
```
