# Bench

The COB's bench record: every bench session on the COB, what it ran on, what it found, and where its logs are.

- **[LOG.md](LOG.md):** the running log, newest first, one entry per session, and a pointer to each session on
  another machine that used a board from this repository.
- **`logs/<date>-<label>/`:** each session's raw logs and summaries, as the tools wrote them.

What the COB's session of 2026-11-23 showed belongs to a fault found on the ACE, whose record is AC6502-ACE's
[`Bench/ALLIANCE-RAM.md`](https://github.com/AC6502/AC6502-ACE/blob/main/Bench/ALLIANCE-RAM.md).

## What a log entry holds

The date; the machine and its boards, with their revisions; the parts that matter (chip, maker, date code or lot);
the jumpers and switches; the clock; the ROM; the program; the result; the log folder; and a one-line conclusion. A
session is logged in the repository of the machine it ran on, so a COB card used in the ACE or the KIM has its
session there, and a pointer here.

The bench tools in forge's `bench/` write this log themselves: each run needs a session and its setup, saves its raw
text and summary in the session's `logs/<date>-<label>/`, rewrites the session's entry at the top of `LOG.md`, and
adds the pointers ([forge's `bench/README.md`](https://github.com/AC6502/AC6502-FORGE/blob/main/bench/README.md)).

## The folders

| Folder | What it holds |
|---|---|
| `logs/2026-11-23-as-built/` | The read fault as built, by supply: one folder a setup, each with `SOAK.md`, every run's text and summary, the runner's log and `serial.raw`, and the void start |

Only plain text goes in git. The EEPROM and ATmega reads stay on the bench machine.
