AC6502-COB
========

![6502-COB.png](./Images/6502-COB.png)

*A render of the COB with Rev 1.1 cards on two Backplanes and a Clock Card, the recommended build. Photos of real builds are under [Photos](#photos).*

An **AC6502** retro-style 8-bit computer based on the **65C02** microprocessor.

> 📖 **Guide:** [AC6502 Documentation](https://acwright.github.io/6502-DOCS/) — the user's and programmer's guide for the whole family.
> See [COB's page in the family appendix](https://acwright.github.io/6502-DOCS/family/cob).

---

**Building one? Every part you need, with supplier numbers and known issues, is in [BOM.md](BOM.md).**

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Systems](#systems)
- [Software](#software)
- [Hardware](#hardware)
  - [Backplanes](#backplanes)
  - [Cards](#cards)
  - [Helpers](#helpers)
  - [Adapters](#adapters)
- [Which revision to make](#which-revision-to-make)
- [Works with the stock BIOS](#works-with-the-stock-bios)
- [Firmware](#firmware)
  - [KEH Controller](#keh-controller)
  - [PS2 Keyboard Controller](#ps2-keyboard-controller)
  - [SCP Controller](#scp-controller)
- [Photos](#photos)
- [CAD](#cad)
- [Production](#production)
- [Schematics](#schematics)
- [Shared lines](#shared-lines)
- [Extra pins: `EXP0`–`EXP3` and `HRDB`](#extra-pins-exp0exp3-and-hrdb)
- [Jumpers](#jumpers)
- [Off-board headers](#off-board-headers)
- [Docs](#docs)
- [Bench](#bench)
- [Checking the schematics](#checking-the-schematics)
- [Libraries](#libraries)
- [Bill of Materials](#bill-of-materials)
- [Purchase](#purchase)
- [License](#license)

---

## Overview

The AC6502 ecosystem is a family of open-source, 65C02-based computers sharing a common architecture, memory map, and [BIOS](https://github.com/AC6502/AC6502-BIOS). Each computer in the family is purpose-built for a different use case but runs the same software and firmware.

The **COB** (Computer on a Backplane) is a full-featured modular desktop computer. It features a real 65C02 CPU, a backplane architecture with expandable card slots, up to 544KB RAM, composite or VGA video output, CompactFlash or SD storage, a real-time clock, and support for PS/2 keyboards, matrix keyboards, and Atari 2600-compatible joysticks.

## Architecture

All AC6502 computers share:

- **CPU**: 65C02 (or accurate emulation)
- **Memory**: 32KB RAM + 32KB ROM, with optional banked RAM expansion
- **Memory Map**: Standardized across the ecosystem — zero page, stack, I/O space ($8000–$9FFF), system ROM, and interrupt vectors at $FFFA–$FFFF
- **Bus**: 16-bit address bus, 8-bit bidirectional data bus, standard 65C02 control signals (RW, PHI2, RESET, IRQ, NMI, RDY, SYNC)
- **BIOS**: A common [BIOS](https://github.com/AC6502/AC6502-BIOS) provides the kernel, monitor, and BASIC interpreter across all systems

## Systems

| Project | Description |
|---------|-------------|
| [AC6502-ACE](https://github.com/AC6502/AC6502-ACE) | All-in-one Computer Experience — A single board computer |
| [AC6502-COB](https://github.com/AC6502/AC6502-COB) | Computer On a Backplane — Modular desktop computer with expandable card slots (YOU ARE HERE) |
| [AC6502-DEV](https://github.com/AC6502/AC6502-DEV) | Development Environment Vehicle — Emulation-based dev system |
| [AC6502-KIM](https://github.com/AC6502/AC6502-KIM) | Keypad Input Monitor - KIM-1 inspired minimal computer |
| [AC6502-VCS](https://github.com/AC6502/AC6502-VCS) | Video Computer System — Cartridge-based retro gaming console |

## Software

| Project | Description |
|---------|-------------|
| [AC6502-BIOS](https://github.com/AC6502/AC6502-BIOS) | The shared BIOS (kernel, monitor, BASIC) for all AC6502 computers |
| [6502-EMULATOR](https://github.com/acwright/6502-EMULATOR) | Emulator for the whole family — desktop app, browser build, and a command line for scripted runs |
| [AC6502-PRG](https://github.com/AC6502/AC6502-PRG) | Template project for writing assembly language programs |
| [AC6502-CRT](https://github.com/AC6502/AC6502-CRT) | Template project for writing assembly language cartridges |
| [AC6502-ASM](https://github.com/AC6502/AC6502-ASM) | Assembly language example programs and demos |
| [AC6502-BAS](https://github.com/AC6502/AC6502-BAS) | BASIC program listings |
| [AC6502-WOZMON](https://github.com/AC6502/AC6502-WOZMON) | Wozmon as a standalone ROM |
| [AC6502-NOP](https://github.com/AC6502/AC6502-NOP) | An all-NOP ROM, for probing a board during bring-up |
| [6502-DOCS](https://github.com/acwright/6502-DOCS) | The documentation site — the guide, the printable reference cards, branding and label artwork |
| [cffs](https://github.com/AC6502/AC6502-CFFS) | Builds CompactFlash disk images for the BIOS filesystem |
| [bastok](https://github.com/AC6502/AC6502-BASTOK) | Tokenizes BASIC listings into `.prg` images, and back |
| [bin2woz](https://github.com/acwright/bin2woz) | Converts a binary into a Wozmon serial upload |

## Hardware

This repository contains KiCad 7.0+ PCB designs for the backplanes, cards, and helpers that make up the COB system.

### Backplanes

**`Hardware/Backplane/`** — Passive backplane providing 5 card slots with full bus interconnect across all slots.

**`Hardware/Backplane Pro/`** — Enhanced backplane with integrated clock generation, reset circuitry, and power distribution plus 5 card slots. Rev 1.1 moves to entirely through-hole components and adds an onboard power switch and DC barrel jack input. Today's Rev 1.1 also removes the `RESB` pull-up, which the boards made as Rev 1.1, on sale now, still have (see the build notes in BOM.md). Use a centre-positive 5 V supply: nothing on the board protects it from a reversed one. Every revision's oscillator can is 1 MHz, and serial is tested at 1 MHz. A faster can is at the builder's risk, because the serial cards haven't been tested with one.

**`Hardware/Backplane Helper/`** — Adds additional card slots to expand the total backplane configuration up to 12 slots.

### Cards

**`Hardware/Clock Card/`** — The Backplane Pro's clock, reset and power on a card, so a COB can be built on the passive Backplane: a 1 MHz DIP-14 can oscillator to `PHI2` through a clock-enable header (so the Clock Helper's single-step and halt still work), the 555 power-on and push-button reset pulling `RESB` low through an NPN, and a 5 V barrel jack straight to `VCC`, for a centre-positive supply only (a Rev 1.0 takes a wire link in place of D2; see the build notes in BOM.md). Serial is tested at 1 MHz, so a faster oscillator can is at the builder's risk, as on the Backplane Pro.

**`Hardware/CPU Card/`** — Hosts the 65C02 CPU in a card form factor for backplane-based COB systems. Its `EXP` header, J3, can jumper `EXP0` to VPB and `EXP1` to MLB. Leave those two positions open in a build that takes cartridges, because a cartridge grounds `EXP0` and `EXP1` (see [Extra pins](#extra-pins-exp0exp3-and-hrdb)).

**`Hardware/CPU Card Pro/`** — Hosts a 65816 16-bit CPU (backward-compatible with 65C02). *(Untested)* Its title block credits bahamutkotd, who contributed. Its `EXP` header, J3, can jumper `EXP0` to VPB and `EXP1` to MLB; as on the CPU Card, leave those positions open in a build that takes cartridges. J2, `BANK ADDR`, carries the 65816's bank byte (address bits A16–A23), which U4 latches while `PHI2` is low and holds through the rest of the cycle. It is how a 65816 on this card reaches past 64 KB, for a breadboard or a card of your own. Nothing in the family uses it yet, and it is unproven until the card is built. The RAM Card Rev 1.0's J4 has the same pinout; see its build notes before joining the two.

**`Hardware/Memory Card/`** — Provides 32KB SRAM and 32KB EEPROM with address decoding logic for COB systems using the CPU Card. J2 (or the solder jumpers JP1 and JP2) joins the bus's `EXP1` and `EXP0` to the ROM's `HRDB`: fit both in a COB that takes cartridges. See [Extra pins](#extra-pins-exp0exp3-and-hrdb).

**`Hardware/RAM Card/`** — 512KB banked RAM expansion organized as two 256KB banks with 256 × 1KB windows each. Rev 1.1 has the ACE Board's circuit, with a bank latch for each window; Rev 1.0 has one latch for both. Rev 1.0's J4, `BANK ADDR`, carries the bank latch's outputs: an untested experiment that nothing in the family uses, which the build notes in [BOM.md](BOM.md#ram-card) explain.

**`Hardware/RTC Card/`** — Real-time clock via Dallas DS1511Y with battery backup and 256 bytes of battery-backed SRAM. Any revision also takes the [RTC Adapter](#adapters), a cheaper DS1501 on a plug, and Rev 1.1 takes a bare DS1501, the same chip without the module's crystal and cell, with the crystal on the card; [BOM.md's build notes](BOM.md#build-notes) say what each needs.

**`Hardware/GPIO Card/`** — General-purpose I/O via 65C22 VIA supporting keyboards, joysticks, timers, and custom devices.

**`Hardware/Serial Card/`** — RS-232 serial communication via R6551AP ACIA and MAX232 level shifter.
Female DB-9 wired as **DCE**, so a straight-through cable reaches a PC. `DCD` and `DSR` are tied to
ground; `DTR` is not connected. The `CTS EN` jumper (J4) picks whether the ACIA's `CTS` comes from
ground or from the cable — **ground is the default**, which leaves the transmitter always free to
send. Serial is tested at 1 MHz, the speed of the oscillator can on the Backplane Pro and the Clock
Card. A faster can is at the builder's risk.

**`Hardware/Serial Card Pro/`** — Enhanced serial card with full modem control signals (DTR, DCD, DSR).
Male DB-9 wired as **DTE**, like a PC, so reaching a laptop needs a **null-modem** cable — unlike the
plain Serial Card. `CTS`, `DSR` and `DTR` always reach the cable; the `DCD EN` jumper picks ground or
the cable for `DCD` — **ground is the default**. Serial is tested at 1 MHz, the speed of the
oscillator can on the Backplane Pro and the Clock Card. A faster can is at the builder's risk.

**The handshake lines are not decoration.** On a real R6551, measured on a KIM in 2026: `CTS` high
stops the transmitter dead, and `DCD` high stops the receiver and the arriving byte is lost. A card
jumpered to take either from the cable, plugged into something that does not assert them, looks like
a dead board — no banner, no echo — until the line comes back. Ground is the default for exactly
that reason.

**`Hardware/VGA Card/`** — VGA 640×480 video output via Raspberry Pi Pico running [Pico9918](https://github.com/visrealm/pico9918) with TMS9918A-compatible graphics modes.

**`Hardware/Video Card/`** — Composite video output via TMS9918A Video Display Processor with 16KB video RAM.

**`Hardware/Sound Card/`** — 3-voice SID audio output via ARMSID module with RCA line-level output.

**`Hardware/Storage Card/`** — CompactFlash storage interface supporting up to 128GB via IDE-compatible protocol.

**`Hardware/Storage Card Pro/`** — SD card storage that the stock BIOS takes for the Storage Card's CompactFlash card, with no BIOS change, and a 16 MB built-in drive that answers when no card is in. A Raspberry Pi Pico 2 module does the work, running the [SCP Controller](#scp-controller). *(Untested: Rev 1.1 is drawn and routed, not yet made.)*

**`Hardware/LCD Card/`** — 16×2 character LCD display via 65C22 VIA in 4-bit or 8-bit mode.

**`Hardware/Blinkenlights Card/`** — Visual bus monitoring with LEDs showing address bus (16), data bus (8), and control signals (8) in real time.

**`Hardware/Prototype Card/`** — Blank prototyping area with integrated breadboard and full bus access headers.

### Helpers

**`Hardware/Keyboard Encoder Helper/`** — ATmega1284-based dual keyboard encoder supporting PS/2 keyboard and 8×8 matrix keyboard simultaneously via 65C22 VIA.

**`Hardware/PS2 Helper/`** — ATmega328p-based PS/2 keyboard bridge that drives an MT8808 analog crosspoint switch to emulate a matrix keyboard. Its output is a raw 8×8 matrix and feeds the matrix inputs of a Keyboard Encoder Helper, which is what talks to the 65C22 VIA — not the VIA directly.

**`Hardware/Keyboard Helper/`** — 64-key matrix keyboard with Atari 2600-compatible joystick support.

**`Hardware/GPIO Helper/`** — A dual-purpose board. Mainly it's a joystick, on one port: with its printed D-pad and buttons, in its enclosure, the eight buttons on J1 are wired to the bits `JOY()` reads (right, left, down, up, `Y`, `X`, `B`, `A`). It's the VCS's default joystick, and the ACE's box headers take it too. Its second port, J2, and its eight LEDs are for experimenting with the 65C22; the BIOS doesn't use them.

**`Hardware/GPIO Breadboard Helper/`** — Breadboard interface adapter for the GPIO Card.

**`Hardware/Joystick Helper/`** — Atari 2600-style dual joystick connector and interface board.

**`Hardware/Clock Helper/`** — Manual clock control providing single-step, free-run, and halt modes for debugging real CPU systems.

**`Hardware/DB25 Helper/`** — GPIO to DB25 connector adapter for external device interfacing.

**`Hardware/Breadboard Helper/`** — Exposes the full AC6502 bus to a breadboard for prototyping and experimentation.

**`Hardware/Mega Helper/`** — Arduino Mega 2560 interface adapter for the AC6502 bus. Arduino pins D6 and D5 are wired to `EXP1` and `EXP0`: with a cartridge on the bus, firmware must leave them as inputs, because the cartridge grounds them (see [Extra pins](#extra-pins-exp0exp3-and-hrdb)).

**LCD Board** — moved to [AC6502-DEV](https://github.com/AC6502/AC6502-DEV) as the DEV LCD Board on 2026-11-14, and retired there on 2026-12-08. Its last files are in AC6502-DEV's history, at commit `4e9a78b`.

**`Hardware/VERA Helper/`** — VERA FPGA video module adapter for the AC6502 bus.

### Adapters

**`Hardware/RTC Adapter/`** — A DS1501 real-time clock and its 32.768 kHz crystal on a DIP-28 plug, in place of the DS1511Y. The DS1511Y is a DS1501 with its crystal and a lithium cell in one module, and the family's most expensive chip: $41.36 at Digi-Key, against $23.19 for the adapter's DS1501YZN+ (2026-11-19). The adapter plugs into the DS1511Y's socket on any RTC Card or [ACE Board](https://github.com/AC6502/AC6502-ACE#the-rtc), Rev 1.0 included, and fits inside the module's outline. The BIOS runs it as it runs the DS1511Y: the registers, the 256 bytes of NVRAM and the pinout are the same. The plug's pins 2, 3, 21 and 25 connect to nothing, so the adapter's crystal is never in parallel with a 1.1 board's own. *(Untested)*

Which RTC each board takes:

| Board | Rev | DS1511Y | RTC Adapter | DS1501 (DIP) |
|---|---|---|---|---|
| RTC Card | 1.0 | Yes, the part it was made and tested with | Yes, untested | No: it has no crystal |
| RTC Card | 1.1 | Yes | Yes, untested | Yes, untested |
| ACE Board | 1.0 | Yes, the part it was made and tested with | Yes, untested | No: it has no crystal |
| ACE Board | 1.1 | Yes | Yes, untested | Yes, untested |

With the RTC Adapter or a DS1501:
- **Keep the CR2032 fitted.** It is the DS1501's only backup, so taking it out loses the time and the NVRAM. A DS1511Y has its own cell as well.
- **Use BIOS 1.8 or 2.2.0 or later.** A new DS1501 may start with its Crystal Select bit set, and then it runs slow on the 6 pF crystal; the BIOS clears the bit at every boot from those releases on ([AC6502-BIOS #4](https://github.com/AC6502/AC6502-BIOS/issues/4)).
- **The DS1501YN+, the DIP chip, is not for new designs** (NRND). The adapter's DS1501YZN+, in SOIC, is active.

[BOM.md's build notes](BOM.md#build-notes) say how to build the adapter.

<!-- Which revision to make: generated by Tools/revision-audit/register.py from Tools/data/orders.json. Edit that file, not this section. -->
## Which revision to make

**Make the newest revision of a board, and check its label first.** The table below gives each board's newest revision. A newer revision fixes what was found on the older ones. Every revision, old and new, is in [REVISIONS.md](REVISIONS.md), with what changed in each.

Each revision carries one of three labels:

- **Tested:** This revision was built and tested.
- **Proven design:** Not built at this revision, but its circuit is proven. Either it is a tested revision's circuit, or each change copies a circuit built and tested on another board or on the bench, or is a textbook circuit that leaves everything the tested revision does as it was. Any other change is silkscreen text, part values, mounting holes, outline clean-up, parts moved a fraction of a millimetre onto their grid, capacitor pitch, socket outlines, a footprint swap with the same holes, a solder jumper's default, the solder mask or paste at a card edge, or tracks rerouted or pours refilled with DRC and the netlist check passing. A builder can treat it as tested.
- **Untested:** The circuit, the power path or the layout changed in a way that only a built board proves, or the board has never been built at all.

[BOM.md](BOM.md) has the parts for every revision, and its known issues.

| Board | Newest revision | Label | Why |
|---|---|---|---|
| Backplane | 1.1 | **Proven design** | JLCPCB's marker removed and the logo moved; silkscreen only. |
| Backplane Helper | 1.1 | **Proven design** | JLCPCB's marker removed and the logo moved; silkscreen only. |
| Backplane Pro | 1.1 | **Proven design** | The tested boards made as Rev 1.1, with R5, a second pull-up on `RESB` beside the CPU Card's, left off. Nothing else changed. |
| Blinkenlights Card | 1.1 | **Untested** | Decoupling capacitors added, the RESB, IRQB and NMIB LEDs driven through inverters, every inverter a 74HC3G04, tracks rerouted, and the bare card edge. |
| Breadboard Helper | 1.1 | **Proven design** | J1 takes the box header's footprint, with the same holes, and the outline grows to hold it. |
| CPU Card | 1.1 | **Proven design** | 10k pull-ups, some tracks rerouted, silkscreen, the bare card edge. |
| CPU Card Pro | 1.1 | **Untested** | Never made. |
| Clock Card | 1.1 | **Proven design** | The bare card edge only. |
| Clock Helper | 1.1 | **Proven design** | Mounting holes moved to the standard, silkscreen. |
| DB25 Helper | 1.1 | **Proven design** | Mounting holes moved to the standard, silkscreen. |
| GPIO Breadboard Helper | 1.1 | **Proven design** | Outline clean-up. |
| GPIO Card | 1.1 | **Proven design** | The bare card edge, and the silkscreen. |
| GPIO Helper | 1.1 | **Proven design** | Mounting holes moved to the standard, silkscreen. |
| Joystick Helper | 1.1 | **Proven design** | Mounting holes moved to the standard, silkscreen. |
| Keyboard Encoder Helper | 1.1 | **Proven design** | Mounting holes, silkscreen, and 10k pull-ups on the PS/2 lines, a textbook circuit not yet tried on these lines. |
| Keyboard Helper | 1.1 | **Proven design** | JLCPCB's marker removed and the logo moved; silkscreen only. |
| LCD Card | 1.1 | **Proven design** | The bare card edge, and the silkscreen. |
| Mega Helper | 1.1 | **Proven design** | JLCPCB's marker removed, J1's reference resized and the logo moved; silkscreen only. |
| Memory Card | 1.1 | **Proven design** | The bare card edge only. |
| PS2 Helper | 1.1 | **Proven design** | Resistors moved and tracks rerouted, mounting holes, silkscreen, and 10k pull-ups on the PS/2 lines, a textbook circuit not yet tried on these lines. |
| Prototype Card | 1.1 | **Proven design** | The bare card edge only. |
| RAM Card | 1.1 | **Proven design** | The ACE's banked-RAM circuit, tested as the ACE RAM Patch 1.1: a bank latch for each window and a diode chip select (BAT54s in the BAT85s' place). The window decode is Rev 1.0's, and the `LATCH EN` and `BANK ADDR` headers are gone. Tracks rerouted, with the decode check passing in every window. |
| RTC Adapter | 1.1 | **Untested** | A new board: a DS1501 in SOIC and its crystal on a DIP-28 plug, for the DS1511Y's socket on any RTC Card or ACE Board. Not yet made. |
| RTC Card | 1.1 | **Proven design** | The bare card edge, and JP2 and JP3 removed, wired as Rev 1.0 ships them. The DS1501 option at U1, with its crystal `Y1`, is untested. |
| Serial Card | 1.1 | **Proven design** | Silkscreen text and the bare card edge. |
| Serial Card Pro | 1.1 | **Proven design** | The DB-9 moved to KiCad's standard footprint (the same connector), tracks rerouted, silkscreen, the bare card edge. |
| Sound Card | 1.1 | **Proven design** | Silkscreen text, the bare card edge, and a second RCA jack on the same signal, as on the ACE. |
| Storage Card | 1.1 | **Proven design** | The bare card edge only. |
| Storage Card Pro | 1.1 | **Untested** | Redesigned: an SD card the stock BIOS takes for CompactFlash, with a built-in drive. Not yet made. Its circuit and firmware are the ACE SD Adapter 1.1's, Tested on an ACE (AC6502-ACE, 2026-12-09). |
| VERA Helper | 1.1 | **Proven design** | Mounting holes, capacitor pitch, JP2 ships open, JP1 and JP3 removed and wired as Rev 1.0 ships them. |
| VGA Card | 1.1 | **Proven design** | `A1` wired to the pico9918's `MODE1`, as on the tested ACE; JP1 open, so `/INT` passes only through D1, as the ACE's video card runs; `PHI2` wired to U3 as Rev 1.0 ships, with JP2 and JP3 gone. The pico9918 is turned around with its tracks rerouted, the notch and holes for its VGA adapter moved, and the card edge bare. |
| Video Card | 1.1 | **Proven design** | JP7, a solder jumper, ships bridged (fine with a real TMS9918A's open-drain `/INT`), JP1–JP6 removed and wired as Rev 1.0 ships them, sockets, silkscreen, the bare card edge. |
<!-- End of which revision to make -->

<!-- Stock BIOS: generated by Tools/bios/gen.py from Tools/data/bios.json. Edit that file, not this section. -->
## Works with the stock BIOS

Whether each board works with the stock BIOS, and what it takes if not. The stock BIOS for the COB is **BIOS 1.x**, from the `v1.x` branch of [AC6502-BIOS](https://github.com/AC6502/AC6502-BIOS). The ACE runs BIOS 2.x, for a 6502-PICOVDP. A COB can also run BIOS 2.x with a VGA Card 1.1, or a VGA Card 1.0 with the optional wire in its build note, carrying a PICO9918 PRO running 6502-PICOVDP, set up as the [ACE's video card](https://github.com/AC6502/AC6502-ACE#video-card) is. Today's COBs, built with a VGA Card 1.0 or a Video Card, stay on BIOS 1.x. The BIOS looks for each card in its own 1 KB window at boot, and uses only what it finds.

- **Compatible:** the BIOS finds the board and uses it, built from its parts list with the jumpers the [Jumpers](#jumpers) table gives. A card counts only on the window the BIOS expects; on another window it's the builder's experiment.
- **After a step:** it works once the builder does what the entry names, beyond the parts list and the jumpers.
- **Not used by the BIOS:** safe beside it, but your own software drives it.
- **Nothing to support:** the board has no registers for the BIOS to find, such as a backplane, a helper behind a card, or a cartridge's programmer.

| Board | Rev | Stock BIOS | Why | Source |
|---|---|---|---|---|
| Backplane | 1.0, 1.1 | **Nothing to support** | Passive card slots: no registers. | Schematic |
| Backplane Helper | 1.0, 1.1 | **Nothing to support** | Passive card slots: no registers. | Schematic |
| Backplane Pro | 1.0, 1.1 | **Nothing to support** | Card slots with the clock, reset and power: no registers. | Schematic |
| Blinkenlights Card | 1.0, 1.1 | **Nothing to support** | LEDs that show the bus: no registers. Rev 1.0's interrupt LEDs load `IRQB`, `NMIB` and `RESB`; see its build note. | Schematic; BOM.md build notes |
| Breadboard Helper | 1.0, 1.1 | **Nothing to support** | Brings the bus to a breadboard: no registers. | Schematic |
| CPU Card | 1.0, 1.1 | **Compatible** | The 65C02 that runs the BIOS. | [AC6502-BIOS](https://github.com/AC6502/AC6502-BIOS)'s README: a WDC 65C02S |
| CPU Card Pro | 1.1 | **Compatible** | Designed for it: the 65816 starts in its 6502 emulation mode, and BIOS 1.x uses no instruction the 65816 lacks (no `RMB`, `SMB`, `BBR` or `BBS`). Never built: its label is in [Which revision to make](#which-revision-to-make). | BIOS 1.x sources, searched 2026-11-15 |
| Clock Card | 1.0, 1.1 | **Nothing to support** | The clock, reset and power on a card: no registers. | Schematic |
| Clock Helper | 1.0, 1.1 | **Nothing to support** | Single-step and halt for the clock: no registers. | Schematic |
| DB25 Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card's ports: no registers of its own. | Schematic |
| GPIO Breadboard Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card's ports: no registers of its own. | Schematic |
| GPIO Card | 1.0, 1.1 | **Compatible** | Its 65C22 VIA answers in IO 6 (`$9400`), where the BIOS looks for the keyboard and joystick VIA. | BIOS 1.x `Kernal.asm` `ProbeGPIO` |
| GPIO Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card's ports: no registers of its own. | Schematic |
| Joystick Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card: BASIC's `JOY()` reads it through the card's VIA. | Schematic; BIOS 1.x `Kernal.asm` |
| Keyboard Encoder Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card: the BIOS reads its keys through the card's VIA. Its ATmega1284 runs the [KEH Controller](#keh-controller) firmware. | Schematic; BIOS 1.x `Kernal.asm` `InitKBImpl` |
| Keyboard Helper | 1.0, 1.1 | **Nothing to support** | A key matrix behind the Keyboard Encoder Helper: no registers. | Schematic |
| LCD Card | 1.0, 1.1 | **Not used by the BIOS** | Your own software drives the LCD: the BIOS has no LCD support. In IO 6 the BIOS finds the card's 65C22 VIA at start-up and takes it for a GPIO Card, setting both its ports to inputs for a keyboard, but it never drives the LCD. The VIA goes in IO 6 (`$9400`), the GPIO window, or in a window no other card uses in a machine with a GPIO Card. | README [Jumpers](#jumpers); BIOS 1.x and 2.x `Kernal.asm` `ProbeGPIO`, `InitKBImpl` |
| Mega Helper | 1.0, 1.1 | **Nothing to support** | An Arduino Mega on the bus, running its own sketch: no registers. | Schematic |
| Memory Card | 1.0, 1.1 | **Compatible** | The RAM, and the ROM that holds the BIOS. | Schematic |
| PS2 Helper | 1.0, 1.1 | **Nothing to support** | Feeds a PS/2 keyboard into the Keyboard Encoder Helper's matrix: no registers. | Schematic; [PS2 Keyboard Controller](#ps2-keyboard-controller) |
| Prototype Card | 1.0, 1.1 | **Nothing to support** | A blank card for a circuit of your own: no registers until you build one. | Schematic |
| RAM Card | 1.0 | **Compatible** | The BIOS finds both windows, IO 1 (`$8000`) and IO 2 (`$8400`), and BASIC's `BANK` sets the first window's bank. Rev 1.0's one latch gives both windows the same bank number, which matters only to a program that uses the second window itself; see its build note. | BIOS 1.x `Kernal.asm` `ProbeRAM` and BASIC's `BANK`; netlist, `Tests/check-schematics.mjs` |
| RAM Card | 1.1 | **Compatible** | The BIOS finds both windows, IO 1 (`$8000`) and IO 2 (`$8400`), each with its own bank latch, as on the ACE Board 1.1. Not yet built: its label is in [Which revision to make](#which-revision-to-make). | BIOS 1.x `Kernal.asm` `ProbeRAM`; netlist, `Tests/check-schematics.mjs` |
| RTC Adapter | 1.1 | **Compatible** | Its DS1501 is the chip inside the DS1511Y, so the BIOS finds the clock and its battery-backed RAM in the host board's socket, at IO 3 (`$8800`). Use BIOS 1.8 or 2.2.0 or later, which clear the DS1501's Crystal Select bit at every boot ([AC6502-BIOS #4](https://github.com/AC6502/AC6502-BIOS/issues/4)); an older BIOS leaves it as the chip powered up, and set it runs the clock slow. Not yet built: its label is in [Which revision to make](#which-revision-to-make). | DS1501/DS1511 datasheet; BIOS 1.x and 2.x `Kernal.asm` `ProbeRTC` |
| RTC Card | 1.0, 1.1 | **Compatible** | Its DS1511Y answers in IO 3 (`$8800`), where the BIOS looks for the clock and its battery-backed RAM. Any revision also takes the RTC Adapter, and Rev 1.1 a DS1501 at U1: either needs BIOS 1.8 or 2.2.0 or later, which clears the DS1501's Crystal Select bit ([AC6502-BIOS #4](https://github.com/AC6502/AC6502-BIOS/issues/4)); see the build notes in [BOM.md](BOM.md#build-notes). | BIOS 1.x `Kernal.asm` `ProbeRTC` |
| Serial Card | 1.0, 1.1 | **Compatible** | Its R6551AP answers in IO 5 (`$9000`), where the BIOS looks for the serial port. | BIOS 1.x `Kernal.asm` `ProbeSerial` |
| Serial Card Pro | 1.0, 1.1 | **Compatible** | Its R6551AP answers in IO 5 (`$9000`), where the BIOS looks for the serial port. | BIOS 1.x `Kernal.asm` `ProbeSerial` |
| Sound Card | 1.0, 1.1 | **Compatible** | Its ARMSID answers in IO 7 (`$9800`), where the BIOS looks for the SID. | BIOS 1.x `Kernal.asm` `ProbeSID` |
| Storage Card | 1.0, 1.1 | **Compatible** | Its CompactFlash card answers in IO 4 (`$8C00`), where the BIOS's storage probe looks, and `LOAD`, `SAVE` and `DIR` use it. | BIOS 1.x `Kernal.asm` `StInit` |
| Storage Card Pro | 1.1 | **Compatible** | Designed for it: the card answers in IO 4 (`$8C00`) as the Storage Card's CompactFlash card does, so the BIOS uses its SD card, or its built-in drive, with no change. Not yet built: its label is in [Which revision to make](#which-revision-to-make). The ACE SD Adapter 1.1, the same circuit and firmware on the ACE, does this with the stock BIOS 2.2.0 at 1 and 2 MHz. | Its design (owner, 2026-11-15); the ACE SD Adapter's bench, 2026-12-09 (AC6502-ACE) |
| VERA Helper | 1.0, 1.1 | **Not used by the BIOS** | Your own software drives the VERA module: the BIOS has no VERA support. In IO 8, BIOS 1.x's start-up test for a video card can pass on the VERA's registers and take it for one, but the BIOS can't drive it. The board goes in IO 8 (`$9C00`), the video window, or in a window no other card uses in a machine with a VGA Card or Video Card. | README [Jumpers](#jumpers); BIOS 1.x `Kernal.asm` `ProbeVideo` |
| VGA Card | 1.0 | **After a step** | Cut JP1, as its build note says: bridged, as made, it lets the pico9918 hold `IRQB` high, and the keyboard and serial input stop working. Then the BIOS finds the pico9918, a TMS9918A to BIOS 1.x, in IO 8 (`$9C00`). For BIOS 2.x, the build note also has an optional wire from the `A1` finger to the pico9918's `MODE1`. | BIOS 1.x `Kernal.asm` `ProbeVideo`; BOM.md build notes |
| VGA Card | 1.1 | **Compatible** | The BIOS finds the pico9918, a TMS9918A to BIOS 1.x, in IO 8 (`$9C00`). JP1 ships open. Rev 1.1 also lets a COB run BIOS 2.x: `A1` reaches the pico9918's `MODE1`, so a PICO9918 PRO running 6502-PICOVDP answers on both its port pairs, as on the ACE. Not yet built: its label is in [Which revision to make](#which-revision-to-make). | BIOS 1.x `Kernal.asm` `ProbeVideo`; BIOS 2.x `Kernal.asm` `ProbeVideo` |
| Video Card | 1.0, 1.1 | **Compatible** | Its TMS9918A answers in IO 8 (`$9C00`), where BIOS 1.x looks for video. | BIOS 1.x `Kernal.asm` `ProbeVideo` |

<!-- End of stock BIOS -->

## Firmware

This repository contains firmware for the COB system's microcontrollers: [PlatformIO](https://platformio.org/)-based for the helpers' ATmega parts, and built with the [Raspberry Pi Pico SDK](https://github.com/raspberrypi/pico-sdk) for the Storage Card Pro's Raspberry Pi Pico 2.

### KEH Controller
`Firmware/KEH Controller/`

Firmware for the ATmega1284 on the Keyboard Encoder Helper. Provides:

- Simultaneous PS/2 keyboard and 8×8 matrix keyboard scanning
- ASCII conversion with modifier key support (Shift, Ctrl)
- Buffered, debounced input handling
- Parallel I/O to the AC6502 bus via 65C22 VIA

See [Firmware/KEH Controller/README.md](./Firmware/KEH%20Controller/README.md) for setup and usage instructions.

### PS2 Keyboard Controller
`Firmware/PS2 Keyboard Controller/`

Firmware for the ATmega328p on the PS2 Helper. Provides:

- Interrupt-driven PS/2 keyboard scan code reading
- MT8808 analog crosspoint switch matrix control
- Make/break detection and extended scan code support
- Function key emulation via FN key combinations

The MT8808 closes row/column contacts in place of physical key switches, so this
card connects to the **matrix inputs of a Keyboard Encoder Helper**, not to a
65C22 VIA. The encoder does the scanning and ASCII conversion; wired straight to
a VIA the card produces nothing, as the BIOS has no matrix-scanning code.

See [Firmware/PS2 Keyboard Controller/README.md](./Firmware/PS2%20Keyboard%20Controller/README.md) for setup and usage instructions.

### SCP Controller
`Firmware/SCP Controller/`

Firmware for the Raspberry Pi Pico 2 on the Storage Card Pro 1.1, version 1.0.0. The card answers on the bus as the Storage Card's CompactFlash card does, so the stock BIOS can use an SD card, or the card's built-in flash drive when no SD card is in. `SCP Controller.uf2` in the folder is the build to flash: hold the Pico 2's BOOTSEL button, plug it into a computer, and copy the file onto the drive that appears.

**Untested on a card.** It's tested on Pico 2 test rigs, on real SD cards and flash and through its bus, but it hasn't yet answered a real 6502: no Rev 1.1 card has been made. The ACE SD Adapter 1.1 in [AC6502-ACE](https://github.com/AC6502/AC6502-ACE) has the same circuit, and its ASDA Controller is a copy of this firmware.

See [Firmware/SCP Controller/README.md](./Firmware/SCP%20Controller/README.md) for what it does, flashing it safely, its USB diagnostic port and building it.

## Photos

Photos of the COB as it was built. They're in `Images/Photos/`, a folder for each revision, and each is named for the build it shows, since some are of builds that have changed since. The picture at the top of this README is a render.

- **[COB with Backplane Pro](Images/Photos/Rev%201.0/COB%20with%20Backplane%20Pro.png)** (Rev 1.0): The COB Rev 1.0 as built: its cards on a Backplane Pro and a Backplane, and the GPIO Card on a Backplane Helper, wired to the Keyboard Encoder Helper. The recommended build now uses a Clock Card and Backplanes in place of the Backplane Pro.

## CAD
`CAD/`

3D-printable enclosure parts and laser-cut top panels for the COB system.

**Board images** are in `CAD/Images/<Board>/Rev X/`, all on white, and show a board in up to three states. `Front.png` and `Back.png` show it fully populated, with every part fitted. `Front SMD.png` and `Back SMD.png` show it as it comes from the factory, with only the surface-mount parts JLCPCB fits (the parts its `bom.csv` gives an LCSC number); a board with none has no SMD images. `Front PCB.png` and `Back PCB.png` show the bare board with no parts. All are framed the same way, so each lines up with its `Front.png` or `Back.png`. Every image is a 3D render at the same size, with the black solder mask and white silkscreen the boards are made with.

**Top panels and enclosures are versioned by board revision**, like `Hardware/`: `CAD/Tops/<Board>/Rev X/`, `CAD/Enclosures/<Board>/Rev X/`. Each revision has its own complete folder, even when two revisions share the same files. `Parts/` holds the parts for a whole computer, not for one board, each in its own folder (`Parts/COB Multi-Board Plate/`, `Parts/Corner/`, `Parts/Keyboard Jig/`), so it isn't versioned; a part kept in more than one repository, such as the Corner or the Keyboard Jig, is the same file in each. `Drawings/` holds the drawings: the plate's mounting drawing and the parts' dimensioned drawings.

Keyboard Encoder Helper Rev 1.0, the board on sale, has the old 88 × 39 mm holes, and the COB's base plate is drilled for Rev 1.1's 88 × 38 mm. To fit a Rev 1.0 board, drill plate holes 9 and 21 (x 296, at y 16 and y 104 on the plate mounting drawing) out to 5 mm. The two screws then sit 1 mm to the left of those holes' centers, and the board moves less than 1 mm into the 10 mm gap beside the Backplane Helper. Drill through all three layers of the plate, and add a washer if a screw head doesn't sit flat. The plate mounting drawing itself shows Rev 1.1.

Every helper's top panel and enclosure top is generated for each revision from its own board. The Clock and GPIO Helpers' Rev 1.0 tops haven't been cut yet. An enclosure's mock-up is `Top Mockup.png`, beside its `Top.svg`.

The base plate is the **COB Multi-Board Plate**, in [`CAD/Parts/COB Multi-Board Plate/`](CAD/Parts/COB%20Multi-Board%20Plate/). Its [mounting drawing](CAD/Drawings/COB%20Multi-Board%20Plate%20Mounting%20Drawing.png) ([SVG](CAD/Drawings/COB%20Multi-Board%20Plate%20Mounting%20Drawing.svg)) shows where the two Backplanes (each a Backplane or a Backplane Pro), the Backplane Helper and the Keyboard Encoder Helper mount on the base plate, with every hole's position and the hardware the build needs. The plate is a stack of three 3 mm acrylic layers.

Its [dimensioned drawing](CAD/Drawings/COB%20Multi-Board%20Plate%20Drawing.png) ([SVG](CAD/Drawings/COB%20Multi-Board%20Plate%20Drawing.svg)) is the plate as it is cut: its outline, every hole's position and size, and the material.

The **[keycap legends](CAD/Parts/Keycaps/COB%20Keycaps.pdf)** ([SVG](CAD/Parts/Keycaps/COB%20Keycaps.svg)) are a sheet to print at 100% for the Keyboard Helper's keyboard: stickers for blank keycaps, or inserts for clear keycaps that take one. They're laid out like the keyboard and generated from its PCB, with each key's shifted character from the keyboard firmware.

The **[Keyboard Jig](CAD/Drawings/Keyboard%20Jig%20Drawing.png)** ([STL](CAD/Parts/Keyboard%20Jig/Keyboard%20Jig.stl)) is a printed plate that holds the keyboard's switches square while you solder them: a 14.5 mm square hole on every switch, screwed to the board through its mounting holes. It fits the Keyboard Helper and the ACE's ACE Board, both revisions of each, and is generated from their PCBs.

The **Keyboard Helper's enclosure base** is generated from `CAD/Enclosures/Keyboard Helper/Base.json` and the board's measured data. One base fits both revisions, which share their outline and mounting holes: a floor, a rim the board drops into, and a boss under each mounting hole for the board to rest on. Each revision's **dimensioned drawing** ([Rev 1.1](CAD/Drawings/Keyboard%20Helper/Rev%201.1/Keyboard%20Helper%20Enclosure%20Base%20Drawing.png), [Rev 1.0](CAD/Drawings/Keyboard%20Helper/Rev%201.0/Keyboard%20Helper%20Enclosure%20Base%20Drawing.png)) is approved, and each revision's `Base.stl` is generated from it. A base's STL is made only once its drawing is approved. The base is printed whole; a builder with a smaller printer bed splits it.

The **other helpers' enclosure bases** are made the same way, each from its own `CAD/Enclosures/<Helper>/Base.json`. The mounting holes moved between Rev 1.0 and Rev 1.1, so each revision has its own `Rev X/Base.stl`: print the one for your board. The drawings: Clock Helper [1.1](CAD/Drawings/Clock%20Helper/Rev%201.1/Clock%20Helper%20Enclosure%20Base%20Drawing.png), [1.0](CAD/Drawings/Clock%20Helper/Rev%201.0/Clock%20Helper%20Enclosure%20Base%20Drawing.png); DB25 Helper [1.1](CAD/Drawings/DB25%20Helper/Rev%201.1/DB25%20Helper%20Enclosure%20Base%20Drawing.png), [1.0](CAD/Drawings/DB25%20Helper/Rev%201.0/DB25%20Helper%20Enclosure%20Base%20Drawing.png); GPIO Helper [1.1](CAD/Drawings/GPIO%20Helper/Rev%201.1/GPIO%20Helper%20Enclosure%20Base%20Drawing.png), [1.0](CAD/Drawings/GPIO%20Helper/Rev%201.0/GPIO%20Helper%20Enclosure%20Base%20Drawing.png); Joystick Helper [1.1](CAD/Drawings/Joystick%20Helper/Rev%201.1/Joystick%20Helper%20Enclosure%20Base%20Drawing.png), [1.0](CAD/Drawings/Joystick%20Helper/Rev%201.0/Joystick%20Helper%20Enclosure%20Base%20Drawing.png); Keyboard Encoder Helper [1.1](CAD/Drawings/Keyboard%20Encoder%20Helper/Rev%201.1/Keyboard%20Encoder%20Helper%20Enclosure%20Base%20Drawing.png), [1.0](CAD/Drawings/Keyboard%20Encoder%20Helper/Rev%201.0/Keyboard%20Encoder%20Helper%20Enclosure%20Base%20Drawing.png); PS2 Helper [1.1](CAD/Drawings/PS2%20Helper/Rev%201.1/PS2%20Helper%20Enclosure%20Base%20Drawing.png), [1.0](CAD/Drawings/PS2%20Helper/Rev%201.0/PS2%20Helper%20Enclosure%20Base%20Drawing.png).

The **buttons** that go under two of the enclosure tops are printed too, the same for both revisions: the Clock Helper's [button](CAD/Drawings/Clock%20Helper/Clock%20Helper%20Button%20Drawing.png) (three), and the GPIO Helper's [button](CAD/Drawings/GPIO%20Helper/GPIO%20Helper%20Button%20Drawing.png) (four) and [D-pad](CAD/Drawings/GPIO%20Helper/GPIO%20Helper%20D-Pad%20Drawing.png) (one). Each STL is in its helper's `CAD/Enclosures/<Helper>/Rev X/`, made from the data file beside the revisions' folders.

The **printed parts** of the computer: the **Corner** ([drawing](CAD/Drawings/Corner%20Drawing.png), [STL](CAD/Parts/Corner/Corner.stl)), the **Reset Button** ([drawing](CAD/Drawings/Reset%20Button%20Drawing.png), [STL](CAD/Parts/Reset%20Button/Reset%20Button.stl)), the **SMD Reset Button** ([drawing](CAD/Drawings/SMD%20Reset%20Button%20Drawing.png); its STL is made once its drawing is approved), over the Backplane Pro 1.0's low surface-mount reset button, the **Center Support** ([drawing](CAD/Drawings/Center%20Support%20Drawing.png), [STL](CAD/Parts/Center%20Support/Center%20Support.stl)) the **Center Support Retainer** ([drawing](CAD/Drawings/Center%20Support%20Retainer%20Drawing.png), [STL](CAD/Parts/Center%20Support/Center%20Support%20Retainer.stl)), the **Card VGA Adapter** ([drawing](CAD/Drawings/Card%20VGA%20Adapter%20Drawing.png), [STL](CAD/Parts/Card%20VGA%20Adapter/Card%20VGA%20Adapter.stl)), the **Card HDMI SCART Adapter** ([drawing](CAD/Drawings/Card%20HDMI%20SCART%20Adapter%20Drawing.png), [STL](CAD/Parts/Card%20HDMI%20SCART%20Adapter/Card%20HDMI%20SCART%20Adapter.stl)), the **VGA Card 1.0 VGA Adapter** ([drawing](CAD/Drawings/VGA%20Card%201.0%20VGA%20Adapter%20Drawing.png), [STL](CAD/Parts/VGA%20Card%201.0%20VGA%20Adapter/VGA%20Card%201.0%20VGA%20Adapter.stl)) and the **VGA Card 1.0 HDMI SCART Adapter** ([drawing](CAD/Drawings/VGA%20Card%201.0%20HDMI%20SCART%20Adapter%20Drawing.png), [STL](CAD/Parts/VGA%20Card%201.0%20HDMI%20SCART%20Adapter/VGA%20Card%201.0%20HDMI%20SCART%20Adapter.stl)). Each is made from the data file beside its STL, which lists its shape step by step.

**The pico9918's video adapter** on the VGA Card 1.1 is held by a printed part on the two M3 holes beside the notch in the card's edge. The **Card VGA Adapter** goes under the card and holds the VGA adapter v1.3, which has two screw holes of its own: the adapter sits on the card, and one M3 × 6 nylon pan head screw each side goes down through the adapter and the card into a nylon nut in the part. The **Card HDMI SCART Adapter** goes on top of the card and holds the HDMI adapter (Digital A/V v1.1) or the SCART adapter (v1.3), which have the same screw holes. Two M3 × 8 nylon countersunk screws and nuts hold it to the card, and two M3 × 6 nylon pan head screws and nuts hold the adapter. The VCS's Output Board has the same notch and takes the same two parts. Both have been printed and fitted, the Card HDMI SCART Adapter with the HDMI adapter. The SCART adapter hasn't been tried in it.

The **VGA Card 1.0** has no notch, and its two M3 holes are nearer its back edge, so it has two parts of its own. The **VGA Card 1.0 VGA Adapter** goes under the card. The VGA adapter v1.3's own holes are 25 mm apart, as the card's are, so the adapter bolts straight to the card with the same M3 × 6 screws and nuts, and its socket stands 7.9 mm past the card's edge, on the part. The **VGA Card 1.0 HDMI SCART Adapter** goes on top of the card, with a lip past the edge that takes the adapter's nuts, and the same screws and nuts as the Card HDMI SCART Adapter. Its adapter stands 10.1 mm past the card's edge: any nearer, and the pins of the adapter's audio header would stand on a screw head. Both are drawn from the card's PCB and approved without a test print.

**The plate's data** is a file beside its cut file, `COB Multi-Board Plate.json`: which boards go on the plate, at which revision, where each sits and which way round, and where the printed parts go. Each top's data is a file beside its cut file (`<Board> Top.json`, or an enclosure's `Top.json`): the top as it is cut, opening by opening, and when its drawing was approved. Each board's outline, holes and parts are in `CAD/Boards/`, measured once by `Tools/forge/forge measure "Board/Rev"`. `Tools/forge/forge make NAME` makes a part's cut file, STL, mock-up and drawing from that data. Edit the data, not the generated files. Beside each top is its mock-up, `<Board> Top Mockup.png`: the board rendered from above, to scale, with the top drawn over it as frosted acrylic, to see how the top lines up before cutting it. The SVGs are what a laser cutter takes. Beside each is its STL, the same part as one 3 mm layer, for a builder who prints the plate or a top instead (stretch it in the slicer for a thicker part). LightBurn and slicer files (`.lbrn2`, `.3mf`, `.bgcode`) are set up for one maker's machines and aren't kept in this repository.

## Production
`Production/`

[REVISIONS.md](REVISIONS.md) lists every board revision: whether it was made, its JLCPCB order, the commit it was made from, and what fits it.

JLCPCB-ready Gerber files and BOM/CPL for PCB fabrication and assembly.

## Schematics
`Schematics/`

PDF schematics for each board.

## Shared lines

Five lines of the 6502 bus are shared by every board on it: `RESB`, `IRQB`, `NMIB`, `RDY` and `BE`. A board may pull one of these lines low, and nothing drives one high. Each line is held high by one 10kΩ pull-up resistor to VCC, on the board with the CPU: the ACE Board, the KIM Board, the VCS Board, the VCS Main Board, the COB CPU Card or CPU Card Pro, or the DEV Board. No other board has one. Two pull-ups on the same line would sit in parallel and lower its resistance, so a card that adds its own pull-up changes the machine for every other board. The VIAs and PIAs in the BOMs, the W65C22N and W65C21N, have open-drain interrupt outputs for this reason.

**Interrupt outputs.** Whatever drives `IRQB` or `NMIB` may only pull it low. Every board is drawn for the parts in its BOM and works as shipped, with no jumper to cut or bridge:

- **A part whose interrupt output is open-drain** (the W65C22N, W65C21N, W65C21S, R6551AP, DS1511Y, DS1501 and TMS9918A) drives the line directly, or through a diode with a solder jumper across it that ships bridged. The diode is fitted either way. To use a part that drives its interrupt high as well as low instead, such as a W65C22S or a replacement of your own, cut the jumper: the diode then lets the part only pull the line low. A board with no diode in the line can't take such a part. Of the two WDC port chips, only the VIA changes with its suffix: the W65C22S drives its interrupt both ways, but the W65C21S's two interrupt outputs are open-drain, as the W65C21N's are, so a PIA needs no diode.
- **A part that drives its interrupt high as well as low** (the pico9918, the VERA module, and a microcontroller such as the ATmega1284 or a Raspberry Pi Pico) reaches the line through a diode, a BAT85 or a 1N914, with its cathode toward the part. Where a solder jumper sits across that diode, it ships open. The diode is then the only path to the line, so fit it, and never bridge the jumper, because the part would then hold the line high against every other interrupt source.
- **A microcontroller wired to the line directly,** as on the ACE Board, the Mega Helper and the Flash Helper, drives it open-drain in its firmware: it sets the pin low or leaves it as an input, and never drives it high.

The *Jumpers* section below gives each board's interrupt jumper.

The same holds where a board has its own reset circuit. A reset switch, its timer and the transistor that pulls `RESB` low can be on any board, such as the COB Backplane Pro or the Clock Card, but the `RESB` pull-up is only ever on the board with the CPU. Each of those boards draws its pull-ups together, in one group on its schematic.

The DEV Board is the exception on `RESB`. It stands in for a Main Board, so it owns reset: its Reset button goes to the Teensy, and the Teensy drives `RESB` onto the bus through U3, a level shifter that only sends signals out, as it drives `PHI2`. U3 holds `RESB` high or low, so the DEV Board has no `RESB` pull-up, and nothing else on its bus may pull `RESB` low. Connect a DEV only to a passive backplane, never to the COB Backplane Pro, whose reset circuit would pull against U3.

**Not compatible with the DEV Board** (all COB boards, every revision):

- **RTC Card:** its clock chip can pull `RESB` low against U3. The DEV's clock is the Teensy's own.
- **Clock Card:** it drives `PHI2` and pulls `RESB` low, and U3 drives both.
- **Clock Helper:** it halts and steps a real CPU through `RDY`. The DEV Board has its own Run/Stop and Step buttons.
- **Blinkenlights Card:** the DEV's CPU and memory are inside the Teensy and their traffic stays there, so the LEDs wouldn't show the program running.
- **Mega Helper:** its Arduino Mega is wired to drive the bus, and the DEV Board can't let go of it.

The DEV Board can't release the bus, so `BE` is unsupported.

`SOB` is a CPU pin that isn't on the bus. It is tied to VCC, directly or through a 10kΩ resistor.

A few chips have a pull-up of their own inside the chip, such as an ATmega's reset pin. Where such a pin is wired to `RESB`, its pull-up of 30–60kΩ sits in parallel with the 10kΩ one. That's harmless, because whatever pulls `RESB` low can sink the extra current many times over.

A revision that doesn't follow this yet says so in its known issues in [BOM.md](BOM.md), with what to fit or remove.

## Extra pins: `EXP0`–`EXP3` and `HRDB`

`EXP` stands for "extra pin". Four pins of the 6502 bus are left for a builder's own use: pin 4 is `EXP1`, pin 6 is `EXP0`, pin 19 is `EXP3` and pin 21 is `EXP2`.

Pins 4 and 6 have a second job. A cartridge ties both of them to GND. That pulls `HRDB` ("High ROM disable bar", active low) low on the board with the ROM, which takes `$C000–$FFFF` away from the ROM so that the cartridge answers there instead. So in a build that uses cartridges, pins 4 and 6 are reserved for `HRDB`, and nothing else may drive them. They are free as `EXP1` and `EXP0` only in a build that never uses cartridges. `EXP2` and `EXP3` are always free.

How the boards treat pins 4 and 6:

- **The ACE Board, the KIM Board and the VCS Board** join them to their ROM's `HRDB` input, and their silk says `HRDB`. The VCS Main Board joins them the same way from Rev 1.1.
- **The COB Memory Card** joins them to its `HRDB` only through jumpers: fit two shunts on J2, or bridge JP1 and JP2, in a COB that takes cartridges. It is the only board with these jumpers, because the COB is the experimenter's build. The VCS Main Board Rev 1.0 had them too (J5, or JP3 and JP4); fit them, because the VCS always takes cartridges.
- **A cartridge** (the ROM Cart, the Flash Cart, the KIM Keypad Card) ties them to GND.
- **A board that only carries the bus through**, such as a backplane or a helper, calls them `EXP1` and `EXP0`, as its silk does, and a note on its schematic says what they carry.

<!-- Jumpers: generated by Tools/jumpers/gen.py from Tools/data/jumpers.json. Edit that file, not this section. -->
## Jumpers

Some boards have solder jumpers, and pin headers that take a shunt. The tables below give every one: what it's for, how the board is shipped, and what to do with it. The **Needed** column marks the ones that matter:

- **To run**: the board doesn't work until this is set. Set it before the first power-up.
- **For serial**, **For interrupts**, **For cartridges**: the board runs without it, but that feature doesn't.
- Blank: leave it as shipped unless you want what it offers.

Where a header needs a shunt, the board's BOM lists it.

**Backplane Pro**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0 | JP1, J1 | Power: JP1 is across J1 (`PWR_SW`), the header for a power switch on a case. | Open. | Bridge JP1, or wire a switch to J1. Until one is done the backplane has no power. | To run |
| 1.0 | JP2, J4 | Clock: JP2 is across J4 (`CLOCK_ENBL_SW`), the header for a switch that stops the clock. | Open. | Bridge JP2, or wire a switch to J4. Until one is done there is no clock on `PHI2`. | To run |
| 1.1 | JP1, J5 | Clock: JP1 is across J5 (`CLOCK ENBL SW`), the header for a switch that stops the clock. | Open. | Bridge JP1, or wire a switch to J5. Until one is done there is no clock on `PHI2`. | To run |

**CPU Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J3 | `EXP`: shunts here join CPU signals (`VPB`, `MLB`, `SOB`, `PHI1O`, `PHI2O`) to the bus's extra pins. | No shunts. | Leave it empty unless a project needs one. Never join `EXP0` or `EXP1` in a build that uses cartridges (see *Extra pins*). |  |
| 1.0, 1.1 | JP1, J2 | Original 6502: grounds pin 1, which is `VSS` on an NMOS 6502 and `VPB` on a 65C02. | Open, no shunt. | Leave both open for a 65C02. Bridge JP1, or fit a shunt on J2, only for an original 6502. |  |

**CPU Card Pro**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.1 | J3 | `EXP`: shunts here join 65816 signals (`VPB`, `MLB`, `MX`, `E`) to the bus's extra pins. | No shunts. | Leave it empty unless a project needs one. Never join `EXP0` or `EXP1` in a build that uses cartridges (see *Extra pins*). |  |

**Clock Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | JP1, J3 | Clock: JP1 is across J3 (`CLOCK ENBL SW`), the header for a switch that stops the clock. | Open. | Bridge JP1, or wire a switch to J3. Until one is done there is no clock on `PHI2`. | To run |

**GPIO Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J2 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9400`: IO 6, where the BIOS looks for the GPIO Card. | To run |
| 1.0, 1.1 | JP1 | Across D1, the diode in the W65C22N's interrupt line. | Bridged. | Leave it. The W65C22N's interrupt output is open-drain: it only pulls the line low, so the board works as shipped and D1 isn't needed. To fit a part that drives its interrupt high as well as low, such as a W65C22S, cut JP1 so the interrupt goes through D1. |  |

**LCD Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J3 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9400`: IO 6, the GPIO window, as the card's VIA is a 65C22, the GPIO Card's chip. The BIOS has no LCD support, so your own software drives the LCD. Two boards can't share a window: in a machine with a GPIO Card, which the BIOS needs in IO 6, fit the shunt beside a window no other card uses. | To run |
| 1.0, 1.1 | JP1 | Across D1, the diode in the W65C22N's interrupt line. | Bridged. | Leave it. The W65C22N's interrupt output is open-drain: it only pulls the line low, so the board works as shipped and D1 isn't needed. To fit a part that drives its interrupt high as well as low, such as a W65C22S, cut JP1 so the interrupt goes through D1. |  |

**Memory Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J2, JP1, JP2 | `HRDB`: joins the bus's `EXP1` and `EXP0` to the ROM's High ROM disable, so a cartridge can take `$C000–$FFFF`. | Open, no shunts. | Fit two shunts on J2, or bridge JP1 and JP2, in a COB that takes cartridges. Leave them open to keep `EXP0` and `EXP1` free (see *Extra pins*). |  |
| 1.0, 1.1 | J3, JP3 | ROM write: joins the ROM's `/WE` to the bus's write strobe, so a program can write the EEPROM in circuit. | Open, no shunt. | Leave it open: R2 holds `/WE` high, and the ROM can't be overwritten by mistake. Fit a shunt on J3, or bridge JP3, only to write the ROM in circuit. |  |

**RAM Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0 | J3 | I/O windows: two shunts pick the two 1 KB windows the banks answer in. Window 1 can be at `$8000`, `$8800`, `$9000` or `$9800`, window 2 at `$8400`, `$8C00`, `$9400` or `$9C00`. | No shunts. | Fit one shunt beside `$8000` (IO 1) and one beside `$8400` (IO 2), where the BIOS looks for the RAM Card. One shunt per window, never two and never none. A window's four positions share its select, so a second shunt for the same window ties two of U7's outputs together. R1 and R2 pull the selects low, so a window left without its shunt answers at every address. | To run |
| 1.0 | JP1, J2 | `LATCH EN`: JP1 grounds the bank latch's output enable, which keeps its outputs on; J2 is a header across JP1. | JP1 bridged. | Leave it. Cutting JP1 doesn't turn the latch off: it leaves U2's `OE` floating, and J2 can only ground it. Turning the latch off needs JP1 cut and J2 pin 2 wired to VCC, and is only for the untested J4 experiment in the build notes. |  |
| 1.1 | J3 | I/O windows: two shunts pick the two 1 KB windows the banks answer in. Window 1 can be at `$8000`, `$8800`, `$9000` or `$9800`, window 2 at `$8400`, `$8C00`, `$9400` or `$9C00`. | No shunts. | Fit one shunt beside `$8000` (IO 1) and one beside `$8400` (IO 2), where the BIOS looks for the RAM Card. One shunt per window, never two and never none. A window's four positions share its select, so a second shunt for the same window ties two of U7's outputs together. The selects have no pull-ups, as on every other card, so a window without its shunt floats and can select the RAM at random. | To run |

**RTC Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J3 | Interrupt: one shunt sends the board's interrupt to `IRQB` or `NMIB`. | No shunt. | Fit the shunt on `IRQB`, which the BIOS expects. With no shunt the interrupt reaches neither. | For interrupts |
| 1.0, 1.1 | J4 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$8800`: IO 3, where the BIOS looks for the RTC Card. | To run |
| 1.0, 1.1 | JP1 | Across D1, the diode in the RTC's interrupt line. | Bridged. | Leave it. The DS1511Y's interrupt output is open-drain, as is the DS1501's: it only pulls the line low, so the board works as shipped and D1 isn't needed. To fit a part that drives its interrupt high as well as low, such as a replacement of your own, cut JP1 so the interrupt goes through D1. |  |
| 1.0 | JP3, JP2 | JP3 feeds `PHI2` to an enable of U3, a 74HC138, so the board is selected only while `PHI2` is high. JP2 would tie that enable high instead. | JP3 bridged, JP2 open. | Leave them. With `PHI2` on the decoder's enable, the card's read and write strobes last only while `PHI2` is high, when the 6502's address and data are valid, as the chips need. Tied high, the strobes would run through the whole cycle and glitch while the address settles. Rev 1.1 has no jumpers here: `PHI2` goes straight to the enable. |  |

**Serial Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J3 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9000`: IO 5, where the BIOS looks for the Serial Card. | To run |
| 1.0, 1.1 | J4 | `CTS`: where the ACIA's `CTS` comes from. | No shunt. | Fit the shunt on pins 2 and 3, ground, as the boards are built. On pins 1 and 2 it takes `CTS` from the cable, and a cable that doesn't assert it stops the transmitter. With no shunt the input floats, and serial may not work. | For serial |
| 1.0, 1.1 | JP1 | Across D1, the diode in the R6551AP's interrupt line. | Bridged. | Leave it. The R6551AP's interrupt output is open-drain: it only pulls the line low, so the board works as shipped and D1 isn't needed. To fit a part that drives its interrupt high as well as low, such as a replacement of your own, cut JP1 so the interrupt goes through D1. |  |
| 1.0, 1.1 | JP2, JP3 | Options for the ACIA's crystal: JP2 adds R1 (1M) across it, and JP3 adds C7 (22pF) to ground. | Both open. | Leave them open for the R6551AP, the part the cards are tested with. Close both for a Rockwell R65C51P1 or R65C51P2, whose oscillator won't start on the bare crystal (an R65C51P2 ran clean this way on 2026-11-11). A WDC W65C51 needs them closed too, but it's at the builder's risk: the stock BIOS doesn't work with it. |  |

**Serial Card Pro**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J3 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9000`: IO 5, where the BIOS looks for the Serial Card Pro. | To run |
| 1.0, 1.1 | J4 | `DCD`: where the ACIA's `DCD` comes from. | No shunt. | Fit the shunt on pins 1 and 2, ground, as the boards are built. On pins 2 and 3 it takes `DCD` from the cable, and a cable that doesn't assert it stops the receiver. With no shunt the input floats, and serial may not work. | For serial |
| 1.0, 1.1 | JP1 | Across D1, the diode in the R6551AP's interrupt line. | Bridged. | Leave it. The R6551AP's interrupt output is open-drain: it only pulls the line low, so the board works as shipped and D1 isn't needed. To fit a part that drives its interrupt high as well as low, such as a replacement of your own, cut JP1 so the interrupt goes through D1. |  |
| 1.0, 1.1 | JP2, JP3 | Options for the ACIA's crystal: JP2 adds R1 (1M) across it, and JP3 adds C12 (22pF) to ground. | Both open. | Leave them open for the R6551AP, the part the cards are tested with. Close both for a Rockwell R65C51P1 or R65C51P2, whose oscillator won't start on the bare crystal (an R65C51P2 ran clean this way on 2026-11-11). A WDC W65C51 needs them closed too, but it's at the builder's risk: the stock BIOS doesn't work with it. |  |

**Sound Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J5 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9800`: IO 7, where the BIOS looks for the Sound Card. | To run |

**Storage Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J2 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$8C00`: IO 4, where the BIOS looks for the Storage Card. | To run |

**Storage Card Pro**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.1 | J5 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$8C00`: IO 4, where the BIOS looks for its CompactFlash card, which this card answers as. | To run |

**VERA Helper**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J5 | Interrupt: one shunt sends the board's interrupt to `IRQB` or `NMIB`. | No shunt. | Fit the shunt on `IRQB`, pins 1 and 2. The BIOS doesn't use this interrupt, so move it to `NMIB`, pins 2 and 3, if your program needs that instead. With no shunt the interrupt reaches neither. On Rev 1.0, cut JP2 first. | For interrupts |
| 1.0, 1.1 | J6 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9C00`: IO 8, the video window. The BIOS has no VERA support, so your own software drives the VERA module. Two boards can't share a window: in a machine with a VGA Card or Video Card, which the BIOS needs in IO 8, fit the shunt beside a window no other card uses. | To run |
| 1.0 | JP2 | Across D1, the diode in the VERA module's interrupt line. | Bridged. | Cut JP2 before fitting a shunt on J5. The VERA module drives its interrupt high as well as low, and only D1 stops it holding `IRQB` high against every other interrupt source. Rev 1.1 ships it open. | For interrupts |
| 1.0 | JP3, JP1 | JP3 feeds `PHI2` to an enable of U2, a 74HC138, so the board is selected only while `PHI2` is high. JP1 would tie that enable high instead. | JP3 bridged, JP1 open. | Leave them. With `PHI2` on the decoder's enable, the card's read and write strobes last only while `PHI2` is high, when the 6502's address and data are valid, as the chips need. Tied high, the strobes would run through the whole cycle and glitch while the address settles. Rev 1.1 has no jumpers here: `PHI2` goes straight to the enable. |  |
| 1.1 | JP2 | Across D1, the diode in the VERA module's interrupt line. | Open. | Leave it open. The VERA module drives its interrupt high as well as low, and D1 lets it only pull `IRQB` low. Bridged, JP2 would let it hold the line high against every other interrupt source. Never bridge it. Fit D1, which the BOM lists: with the jumper open it is the only path to the line, so without it the board never interrupts. |  |

**VGA Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J2 | Interrupt: one shunt sends the board's interrupt to `IRQB` or `NMIB`. | No shunt. | Fit the shunt on `IRQB`, which the BIOS expects. With no shunt the interrupt reaches neither. | For interrupts |
| 1.0, 1.1 | J3 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9C00`: IO 8, where the BIOS looks for the VGA Card. | To run |
| 1.0 | JP1 | Across D1, the diode in the pico9918's interrupt line. | Bridged. | Cut JP1. The pico9918 drives its interrupt high as well as low, and only D1 stops it holding `IRQB` high against every other interrupt source. Rev 1.1 ships it open. | For interrupts |
| 1.0 | JP3, JP2 | JP3 feeds `PHI2` to an enable of U3, a 74HC138, so the board is selected only while `PHI2` is high. JP2 would tie that enable high instead. | JP3 bridged, JP2 open. | Leave them. With `PHI2` on the decoder's enable, the card's read and write strobes last only while `PHI2` is high, when the 6502's address and data are valid, as the chips need. Tied high, the strobes would run through the whole cycle and glitch while the address settles. Rev 1.1 has no jumpers here: `PHI2` goes straight to the enable. |  |
| 1.1 | JP1 | Across D1, the diode in the pico9918's interrupt line. | Open. | Leave it open. The pico9918 drives its interrupt high as well as low, and D1 lets it only pull `IRQB` low. Bridged, JP1 would let it hold the line high against every other interrupt source. Never bridge it. Fit D1, which the BOM lists: with the jumper open it is the only path to the line, so without it the board never interrupts. |  |

**Video Card**

| Rev | Jumper | What it's for | As shipped | What to do | Needed |
|---|---|---|---|---|---|
| 1.0, 1.1 | J1 | Interrupt: one shunt sends the board's interrupt to `IRQB` or `NMIB`. | No shunt. | Fit the shunt on `IRQB`, which the BIOS expects. With no shunt the interrupt reaches neither. | For interrupts |
| 1.0, 1.1 | J3 | I/O window: one shunt picks the 1 KB window the board answers in. | No shunt. | Fit the shunt beside `$9C00`: IO 8, where the BIOS looks for the Video Card. | To run |
| 1.0 | JP1, JP2 | JP1 feeds `PHI2` to an enable of U4, a 74HC138, so the board is selected only while `PHI2` is high. JP2 would tie that enable high instead. | JP1 bridged, JP2 open. | Leave them. With `PHI2` on the decoder's enable, the card's read and write strobes last only while `PHI2` is high, when the 6502's address and data are valid, as the chips need. Tied high, the strobes would run through the whole cycle and glitch while the address settles. Rev 1.1 has no jumpers here: `PHI2` goes straight to the enable. |  |
| 1.0 | JP3, JP4, JP5, JP6 | Video RAM timing: which clock the column latch (U6) takes from U8, a 74HCT04. As shipped it is `/CAS` through three inverters; cut JP4 and JP6 and bridge JP3 and JP5 for one inverter, with less delay. | JP4 and JP6 bridged, JP3 and JP5 open. | Leave them. The tested cards run as shipped. |  |
| 1.0 | JP7 | Across D1, the diode in the TMS9918A's interrupt line. | Open. | Fit D1, which the BOM lists, or bridge JP7 with solder. With JP7 open, D1 is the only path from the TMS9918A's interrupt to J1, so a card without D1 never interrupts. The TMS9918A's interrupt output is open-drain, so either way is right for it: Rev 1.1 ships JP7 bridged. Then fit J1's shunt. | For interrupts |
| 1.1 | JP7 | Across D1, the diode in the TMS9918A's interrupt line. | Bridged. | Leave it. The TMS9918A's interrupt output is open-drain: it only pulls the line low, so the board works as shipped and D1 isn't needed. To fit a part that drives its interrupt high as well as low, such as a replacement of your own, cut JP7 so the interrupt goes through D1. |  |

<!-- End of jumpers -->

<!-- Off-board headers: generated by Tools/offboard/gen.py from Tools/offboard/offboard.json, Tools/data/offboard.json and the PCB files. Edit those, not this section. -->
## Off-board headers

Some boards have small headers, such as `RESET SW`, `CLOCK ENBL SW`, `POWER LED` and `VCC`, that a standard build leaves empty. They are for a machine built into a full enclosure, which AC6502 doesn't offer today. In such a build, the parts a person handles are mounted on the case and wired to the board through these headers: the power jack, the switches, the LEDs and the keyboard. The matching parts on the board are then left off. For example, an ACE Board can sit inside a case with its power jack, power switch and key switches left off, and a Keyboard Helper as its keyboard.

To build a board for a case:

1. Fit the header, and wire the part on the case to it. The table says what goes on each pin.
2. Leave off the parts on the board that the table names. A button on the case can work beside the board's own button, but some parts, such as an LED that shares the board's resistor, can't share.
3. Set any jumper the table mentions. The [Jumpers](#jumpers) section has the rest.

The connector follows the kind of build. A single-board machine, the ACE Board, the KIM Board or the VCS Board, uses plain 2.54 mm pin headers, which are simpler and cheaper. A board in a multi-board machine, every COB board and the separate boards of the VCS, the DEV and the KIM, uses JST XH, the family's standard for these headers.

The table lists every off-board header on each board's newest revision, read from the board's PCB file.

| Board | Rev | Header | Label | Connector | What it's for | Leave off |
|---|---|---|---|---|---|---|
| Backplane Pro | 1.1 | J5 | `CLOCK ENBL SW` | JST XH, 2 pins | A switch on the case that stops the clock: closed, the oscillator drives `PHI2`; open, the clock stops. The header is wired across JP1, a solder jumper. | Nothing, but leave JP1 open, or the switch can't stop the clock (see [Jumpers](#jumpers)). |
| Backplane Pro | 1.1 | J6 | `RESET SW` | JST XH, 2 pins | A reset button on the case. The header is wired across SW2, the board's own reset button. | SW2, if the case covers it. Both buttons reset the machine if it stays. |
| Clock Card | 1.1 | J3 | `CLOCK ENBL SW` | JST XH, 2 pins | A switch on the case that stops the clock: closed, the oscillator drives `PHI2`; open, the clock stops. The header is wired across JP1, a solder jumper. | Nothing, but leave JP1 open, or the switch can't stop the clock (see [Jumpers](#jumpers)). |
| Clock Card | 1.1 | J4 | `RESET SW` | JST XH, 2 pins | A reset button on the case. The header is wired across SW1, the board's own reset button. | SW1, if the case covers it. Both buttons reset the machine if it stays. |
| Storage Card | 1.1 | J4 | `ACT LED` | JST XH, 2 pins | An activity LED on the case: anode to pin 1, cathode to pin 2, which runs through R6, the LED's own resistor. | Nothing. D1, the board's own activity LED, has its own resistor, so both light. |
| Storage Card Pro | 1.1 | J1 | `ACT LED` | JST XH, 2 pins | An activity LED on the case: anode to pin 1, cathode to pin 2, which runs through R2, the LED's own resistor. | Nothing. D1, the board's own activity LED, has its own resistor, so both light. |

<!-- End of off-board headers -->

## Docs
`Docs/`

**Build guides** (PDF, for printing), one for each revision of the COB, for the computer you are assembling:
- **[COB Rev 1.0 Build Guide](Docs/Build%20Guide/Rev%201.0/COB%20Build%20Guide.pdf)**: every COB board at Rev 1.0, by its part in the machine, with the twelve changes the Rev 1.0 boards take beyond their parts lists: the Backplane Pro's `RESB` pull-up and box header, the Breadboard Helper's box header, the Clock Card's wire link, the CPU Card's pull-ups, the RAM Card's window jumpers, the Video Card's interrupt, the VGA Card's and VERA Helper's interrupt jumpers, and the optional ones. Then the jumpers, the programmed parts and the first power-on.
- **[COB Rev 1.1 Build Guide](Docs/Build%20Guide/Rev%201.1/COB%20Build%20Guide.pdf)**: every COB board at Rev 1.1. Rev 1.1 needs no hand work, and the guide says so: it gives the parts that matter, the RTC Adapter's build, the jumpers, the programmed parts and the first power-on.

`Tools/forge/forge make guides` builds both (with `Tools/build-notes/`) from the boards' PCB files and the guides' sources in `Tools/data/build-notes/`.

## Bench

**[Bench](Bench/README.md)**: the log of every bench session on the COB, with the sessions' raw logs, and a pointer to each session on another machine that used a board from this repository.

## Checking the schematics
`Tests/check-schematics.mjs`

The RAM Card's bank latches decide which kilobyte of its 512 KB each window shows, and a latch that loads on the wrong address corrupts a bank without any sign. The ACE's equivalent latch was wrong twice while its gates looked right on paper, so this script checks the logic instead of reading it. It asks KiCad for the card's netlist, builds the glue logic from the gates it finds there, fits the card's jumpers, and drives every address, as a read and as a write, with PHI2 high and low. That is 262,144 bus states. For each one it compares the RAM's chip select, read and write strobes and A18, and each latch's enable and output enable, against the memory map, and checks that the card drives the data bus only on a read of its own window. A net that nothing drives counts as a failure, so a missing wire fails too.

It checks the RAM Card Rev 1.0 with both windows jumpered, IO 1 (`$8000`) and IO 2 (`$8400`), the setting the BIOS expects: R1 and R2 pull Rev 1.0's window selects to ground, so a window left without a jumper is selected at every address. It checks Rev 1.1 in all 16 settings of one jumper per window: window 0 at IO 1, 3, 5 or 7, and window 1 at IO 2, 4, 6 or 8. Rev 1.1's selects have no pull-ups, so a window without its jumper floats, and that setting isn't one a card runs in.

Run it after any change to a checked schematic:

```sh
node Tests/check-schematics.mjs
```

It needs Node.js and KiCad's `kicad-cli`, which it finds on the `PATH`, at the macOS default location, or through a `KICAD_CLI` environment variable. It takes a few seconds, prints `ok` or `FAIL` for each check with example bus states for any failure, and exits non-zero on a failure.

## Libraries
`Libraries/`

Shared KiCad symbol and footprint libraries used across all AC6502 hardware projects, with their 3D models in `Models/`. A part is named for what it is and its shape, such as `RJ45 Jack LED` or `CR2032 Holder`, never for a manufacturer's part number, so a replacement part with the same footprint fits without renaming anything. The part numbers to buy are in [BOM.md](BOM.md). Every AC6502 repository carries the same copy of each part. The RP2350A and polarized inductor models come from Raspberry Pi's RP2350 minimal design, under the MIT licence in `Models/Raspberry Pi MIT License.txt`. The modules that plug into a chip's socket, the pico9918, the ARMSID and the DS1511Y, have no model anywhere, so theirs are made from the data file beside each (`Models/VDP Module DIP-40.json` and the others): their measurements, and their names written in the project's font. The keycaps' models (`Models/Keycap *.stpZ`, a cap for each width and colour and a legend for each key) are made from the keycap sheets' legends, so a keycap shows what its sheet prints.

## Bill of Materials

Every part for every board, by revision, is in **[BOM.md](BOM.md)**, with supplier numbers, known issues, build notes and files to upload to Digi-Key and Mouser. What changed in each revision, and what is known about each one, is in **[REVISIONS.md](REVISIONS.md)**.

## Purchase

I have a few PCBs available on Tindie for those interested in building their own AC6502 system without ordering from a fab directly.

<a href="https://www.tindie.com/stores/acwrightdesign/?ref=offsite_badges&utm_source=sellers_acwrightdesign&utm_medium=badges&utm_campaign=badge_medium"><img src="https://static.tindie.com/badges/tindie-mediums.png" alt="I sell on Tindie" width="150" height="78"></a>

## License

Hardware designs are released under the [CERN Open Hardware Licence Version 2 – Permissive](https://ohwr.org/cern_ohl_p_v2.txt).  
Firmware is released under the MIT License — [KEH Controller](./Firmware/KEH%20Controller/LICENSE), [PS2 Keyboard Controller](./Firmware/PS2%20Keyboard%20Controller/LICENSE) and [SCP Controller](./Firmware/SCP%20Controller/LICENSE).
