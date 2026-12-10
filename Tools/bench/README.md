# Bench tools

The test programs and runners used at the bench, the same in all five repositories, because the same programs run
on the ACE, the KIM and a COB. A runner builds its program, sends it to the machine over the serial port, saves what
comes back, and writes the session into the log of the machine's repository, `Bench/LOG.md`. So a run can't be made
without being logged. Each repository's `Bench/README.md` says what is in its own record.

They need Node 22 or later, cc65 (`cl65`, `ca65`, `ld65`) and Python 3, and nothing else: the serial driver and the
include and linker files are in `lib/`. The AC6502-EMULATOR command, `6502`, is needed only for `--emulator` runs.

## A session

A session is one sitting at the bench on one machine. It is logged in the repository of that machine: an ACE in
AC6502-ACE, a KIM in AC6502-KIM whatever boards it's built from, a COB in AC6502-COB, a VCS in AC6502-VCS. A board tested on
its own, such as a Flash Cart on the Flash Helper, is logged in that board's repository. Every other repository whose
board the session used gets a one-line pointer in its own `Bench/LOG.md`, under *Sessions on other machines*.

1. **The setup.** Copy `setup.example.json` and fill it in: a title, the machine, the boards with their revisions
   and repositories, the parts that matter with their date codes or lots, the supply, the jumpers and switches, the
   clock and the ROM. Log a chip moved on or off a board by its date, never by the time.
2. **The first run** names the session and gives the setup:

   ```sh
   node Tools/bench/run.mjs romreads --session hitachi-2mhz --setup my-setup.json --label base1
   ```

   That makes `Bench/logs/<today>-hitachi-2mhz/` in the machine's repository, keeps the setup there as
   `setup.json`, adds the session's entry to the top of `Bench/LOG.md`, and adds the pointers.
3. **Later runs** name the same session and need no setup: `--session hitachi-2mhz --label run2`. Each run's raw
   text (`.txt`) and summary (`.json`) go into the session's folder, `runs.jsonl` lists the runs, and the entry's
   *Result* is rewritten after every run, failed runs included. A later `--setup` replaces the setup, for a session
   whose setup changes.
4. **Afterwards,** write the entry's conclusion: set `conclusion` in the session's `setup.json` (the next run writes
   it into the entry), or edit `LOG.md` by hand. Add anything the tools don't capture, such as notes made at the
   bench, to the session's folder, and commit the folder and `LOG.md` together. Only plain text goes in git: card
   images, binary dumps, scope captures, ROM images and builds stay on the bench machine.

`--log-dir DIR` logs somewhere else, with its own `LOG.md`: for a run against the emulator, or a trial run.

## The tools

| File | What it does |
|---|---|
| `run.mjs PROGRAM` | One run: builds, LOADs and RUNs it from BASIC's prompt over XMODEM, or with `--cart` sends it to the loader cart; streams its lines, saves and summarizes them, and logs the run. `--emulator` runs it in AC6502-EMULATOR instead, to prove a program and its summary before the bench. |
| `daemon.mjs` | Holds the serial port for a whole session with the loader cart, which hangs if it prints into a closed port, and runs programs from a queue: `node daemon.mjs queue PROGRAM [--after-boot]`. |
| `soak.mjs` | An unattended soak through the loader cart: the write check, `step4d` and the ACE's banked RAM test, round after round for `--hours`. Its own report, `SOAK.md`, goes in the session's folder. |
| `loadloop.mjs` | XMODEM loads over and over, counting the failed loads and any replayed input. |
| `dumpdecode.mjs` | Decodes the memory a card build saved to the CF card into the serial build's lines, and logs it. |
| `summarize.mjs` | Turns a run's raw text into its summary; on its own, `node summarize.mjs PROGRAM LOG.txt` summarizes a saved log. |
| `build.mjs` | Builds every program, the loader cart's images and, with `--card`, the card builds. |
| `devctl.mjs COMMAND` | The DEV Board's agent port: one command as typed, its answer printed as JSON; `devctl.mjs upload FILE /PATH` puts a file on its SD card. `--net` sends the same over the network, to `--net=HOST[:PORT]`, `DEV_NET`, or devsim's own address. The commands are in AC6502-DEV's `Firmware/DB Controller/README.md`. |
| `index.py --board NAME` | One board's bench history from all five logs: its sessions and the pointers to them. |
| `lib/bench.mjs`, `lib/benchlog.mjs` | Where things are and how a program is built; the session, its log entry and its pointers. |
| `lib/dev.mjs` | The DEV Board's three ports (the menu, the console, the agent port), its agent port's client, and the same client over the network. |
| `lib/ace.mjs` | The serial driver: raw tty, no npm packages, BASIC typed at the prompt, XMODEM. Copied from AC6502-PICOVDP `tools/lib/ace.mjs` at `d43b9c2`. |
| `lib/machine.inc`, `lib/prg.cfg` | The machine's ports and the BASIC stub of a `.prg`, and its linker file. From AC6502-PICOVDP `tests/machine/` at `d43b9c2`. |
| `lib/6502-VDP.inc`, `lib/6502-1M.cfg`, `lib/6502-512K.cfg` | The BIOS entry points and the Flash Cart's linker files, for the loader cart. From AC6502-ASM at `9177db5`. |

`ACE_PORT` names the serial port; without it the first `/dev/cu.usbserial-*` is used. **The DEV Board** has three
USB serial ports; the runners use its console, the second. `DEV_PORTS` names a folder that `devsim --serve FOLDER`
made, and then the runners and `devctl` reach devsim's ports as they would the board's. Every runner reads 19200 8-N-1,
as every AC6502 machine's console is set.

## The programs

Each prints its results over serial as short lines, then `!` on a line of its own when it has finished. The
summaries count failures, decode which bit went wrong which way, and check each bad read against the ROM, RAM or
cart image it came from.

| Program | What it measures | About |
|---|---|---|
| `romreads` | Reads of ROM pages `$C0`–`$FF` through a pointer in zero page, `lda (zp),y`, each read twice: the read fault's measure, with no cart | 2,048 passes; 10 min at 1 MHz, 5 at 2 MHz |
| `busmargin` | The same read, the pointer's low byte swept `$00`–`$FF` and its high byte over RAM `$40`–`$7F` and ROM `$C0`–`$FF`, each RAM page holding its own number | 256 passes; 8 min at 1 MHz |
| `ramwrites` | Six patterns written over RAM `$1000`–`$7FFF` and read back, a wrong byte read again to tell a read fault from a byte stored wrong, and the program's own code summed after every pattern | 64 passes; 4 min at 2 MHz |
| `hctwrites` | The ACE's other parts that take a write: the banked RAM, the RTC's memory and the CF card, written and read back | a few minutes |
| `aciareads` | The R6551's control and command registers read back about a million times each | 15 s |
| `openbus` | Reads of an empty I/O window: what the open bus returns | seconds |
| `cfinit` | Brings up a CF card that the BIOS missed at boot (at 2 MHz the BIOS's probe times out) | seconds |
| `cartloader` | Not a program but a cart: its fixed bank starts the machine, sends the console to serial, then takes programs over XMODEM one after another. `build.mjs` makes its fingerprinted images | — |
| `cartreads`, `step4`, `step4b`, `sweep`, `step4d` | Through the loader cart: reads of the cart's pages in every bank, by addressing mode, by the pointer's place in zero page, and, in `step4d`, with pointers into empty I/O windows as the control | 1–2 min each |
| `writecheck` | Through the loader cart: every part that takes its byte late written from RAM, each write followed at once by one of 252 opcodes, and read back. Its tables come from `gen-writecheck.py` | 50 s at 1 MHz |
| `bankreads` | Through the loader cart: `step4d`'s loop run from main RAM and from each banked window | 75 s |
| `nop` | Returns at once: what `loadloop.mjs` sends | — |
| `stab.bas` | The `romreads` loop in BASIC with `PEEK`, for a machine with no serial port free | — |

Each program prints a banner first, with the name it was written under (`CART-READS STEP 4D`, `STABILITY
RAMWRITES`, `P18 WRITE CHECK`): they are kept, so a new run's log reads as the old ones do. The loader cart's banner,
`CART-READS LOADER`, is what the runners wait for.

Several programs take `--define`: `FAKE=1` builds a version that fails on purpose, to show the summary catches it
(`aciareads`, `busmargin`, `ramwrites`); `PASSES=N` changes the pass count; `VIAON` builds `step4d` to read the cart
instead of the VIA's timers when the VIA is on; `CONSOLE=1 CFSAVE=1` is the card build.

## The images they need

ROM and cart images aren't kept in git, so put them in `Tools/work/bench/`, where the programs are built too (git and
`sync.py` leave `Tools/work/` alone), or name them:

- **The BIOS** the machine runs, which the summaries decode ROM pages from: `Tools/work/bench/BIOS.bin`, `--bios FILE` or
  `BIOS_IMAGE`. Copy it from the AC6502-BIOS release.
- **The loader cart's image**: `node build.mjs` writes `Tools/work/bench/CartReads-1M.crt` (crc32 `c39505a9`) and
  `CartReads-512K.crt` (`5747c0f7`), the images the sessions of 2026-11-09 to 2026-11-27 ran. Program it with
  `6502-flash program --verify`.
- **The ACE's banked RAM test** for `soak.mjs` is AC6502-ACE's `Tests/check-ram.asm`, found beside this repository;
  without it, the soak leaves that job out.
