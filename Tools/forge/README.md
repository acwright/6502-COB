# forge

One command for every file derived from this repository's data: the production files, board images, BOMs, build
guides, generated README sections, `REVISIONS.md`, the board logos and every CAD part. It makes only what changed.

```sh
Tools/forge/forge status            # what's stale here, and why
Tools/forge/forge status --all      # in all five repositories, cloned side by side
Tools/forge/forge build             # make what's stale, in order; --dry-run says what it would make
Tools/forge/forge explain TARGET    # what a target is made from, what it writes, what is made after it
Tools/forge/forge list              # every target
```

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

## The registry

`registry.json`, beside this file, says for each kind of target what it reads (`inputs`), what it writes (`outputs`),
which tooling makes it (`code`), which kinds it needs first (`needs`) and the command that makes it (`build`). It's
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
