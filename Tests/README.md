# Checking the COB

One script checks the RAM Card's bank latches, as they are drawn. Run it from the repository's top folder.

## Checking the schematics
`check-schematics.mjs`

The RAM Card's bank latches decide which kilobyte of its 512 KB each window shows, and a latch that loads on the wrong address corrupts a bank without any sign. The ACE's equivalent latch was wrong twice while its gates looked right on paper, so this script checks the logic instead of reading it. It asks KiCad for the card's netlist, builds the glue logic from the gates it finds there, fits the card's jumpers, and drives every address, as a read and as a write, with PHI2 high and low. That is 262,144 bus states. For each one it compares the RAM's chip select, read and write strobes and A18, and each latch's enable and output enable, against the memory map, and checks that the card drives the data bus only on a read of its own window. A net that nothing drives counts as a failure, so a missing wire fails too.

It checks the RAM Card Rev 1.0 with both windows jumpered, IO 1 (`$8000`) and IO 2 (`$8400`), the setting the BIOS expects: R1 and R2 pull Rev 1.0's window selects to ground, so a window left without a jumper is selected at every address. It checks Rev 1.1 in all 16 settings of one jumper per window: window 0 at IO 1, 3, 5 or 7, and window 1 at IO 2, 4, 6 or 8. Rev 1.1's selects have no pull-ups, so a window without its jumper floats, and that setting isn't one a card runs in.

Run it after any change to a checked schematic:

```sh
node Tests/check-schematics.mjs
```

It needs Node.js and KiCad's `kicad-cli`, which it finds on the `PATH`, at the macOS default location, or through a `KICAD_CLI` environment variable. It takes a few seconds, prints `ok` or `FAIL` for each check with example bus states for any failure, and exits non-zero on a failure.
