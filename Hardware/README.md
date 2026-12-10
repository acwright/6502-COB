# The COB's boards

The KiCad designs for the backplanes, cards, helpers and adapters that make up the COB, one folder for each board,
with a folder for each revision inside it. This page has each board in detail, and what applies to them all. Which
revision to make is in the [front README](../README.md#which-revision-to-make), and every revision's history is in
[REVISIONS.md](../REVISIONS.md). The designs open in KiCad 7.0 or later.

## Backplanes

**`Hardware/Backplane/`** — Passive backplane providing 5 card slots with full bus interconnect across all slots.

**`Hardware/Backplane Pro/`** — Enhanced backplane with integrated clock generation, reset circuitry, and power distribution plus 5 card slots. Rev 1.1 moves to entirely through-hole components and adds an onboard power switch and DC barrel jack input. Today's Rev 1.1 also removes the `RESB` pull-up, which the boards made as Rev 1.1, on sale now, still have (see the build notes in BOM.md). Use a center-positive 5 V supply: nothing on the board protects it from a reversed one. Every revision's oscillator can is 1 MHz, and serial is tested at 1 MHz. A faster can is at the builder's risk, because the serial cards haven't been tested with one.

**`Hardware/Backplane Helper/`** — Adds additional card slots to expand the total backplane configuration up to 12 slots.

## Cards

**`Hardware/Clock Card/`** — The Backplane Pro's clock, reset and power on a card, so a COB can be built on the passive Backplane: a 1 MHz DIP-14 can oscillator to `PHI2` through a clock-enable header (so the Clock Helper's single-step and halt still work), the 555 power-on and push-button reset pulling `RESB` low through an NPN, and a 5 V barrel jack straight to `VCC`, for a center-positive supply only (a Rev 1.0 takes a wire link in place of D2; see the build notes in BOM.md). Serial is tested at 1 MHz, so a faster oscillator can is at the builder's risk, as on the Backplane Pro.

**`Hardware/CPU Card/`** — Hosts the 65C02 CPU in a card form factor for backplane-based COB systems. Its `EXP` header, J3, can jumper `EXP0` to VPB and `EXP1` to MLB. Leave those two positions open in a build that takes cartridges, because a cartridge grounds `EXP0` and `EXP1` (see [Extra pins](#extra-pins-exp0exp3-and-hrdb)).

**`Hardware/CPU Card Pro/`** — Hosts a 65816 16-bit CPU (backward-compatible with 65C02). *(Untested)* Its title block credits bahamutkotd, who contributed. Its `EXP` header, J3, can jumper `EXP0` to VPB and `EXP1` to MLB; as on the CPU Card, leave those positions open in a build that takes cartridges. J2, `BANK ADDR`, carries the 65816's bank byte (address bits A16–A23), which U4 latches while `PHI2` is low and holds through the rest of the cycle. It is how a 65816 on this card reaches past 64 KB, for a breadboard or a card of your own. Nothing in the family uses it yet, and it is unproven until the card is built. The RAM Card Rev 1.0's J4 has the same pinout; see its build notes before joining the two.

**`Hardware/Memory Card/`** — Provides 32KB SRAM and 32KB EEPROM with address decoding logic for COB systems using the CPU Card. J2 (or the solder jumpers JP1 and JP2) joins the bus's `EXP1` and `EXP0` to the ROM's `HRDB`: fit both in a COB that takes cartridges. See [Extra pins](#extra-pins-exp0exp3-and-hrdb).

**`Hardware/RAM Card/`** — 512KB banked RAM expansion organized as two 256KB banks with 256 × 1KB windows each. Rev 1.1 has the ACE Board's circuit, with a bank latch for each window; Rev 1.0 has one latch for both. Rev 1.0's J4, `BANK ADDR`, carries the bank latch's outputs: an untested experiment that nothing in the family uses, which the build notes in [BOM.md](../BOM.md#ram-card) explain.

**`Hardware/RTC Card/`** — Real-time clock via Dallas DS1511Y with battery backup and 256 bytes of battery-backed SRAM. Any revision also takes the [RTC Adapter](#adapters), a cheaper DS1501 on a plug, and Rev 1.1 takes a bare DS1501, the same chip without the module's crystal and cell, with the crystal on the card; [BOM.md's build notes](../BOM.md#build-notes) say what each needs.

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

**`Hardware/Storage Card Pro/`** — SD card storage that the stock BIOS takes for the Storage Card's CompactFlash card, with no BIOS change, and a 16 MB built-in drive that answers when no card is in. A Raspberry Pi Pico 2 module does the work, running the [SCP Controller](../Firmware/README.md#scp-controller). *(Untested: Rev 1.1 is drawn and routed, not yet made.)*

**`Hardware/LCD Card/`** — 16×2 character LCD display via 65C22 VIA in 4-bit or 8-bit mode.

**`Hardware/Blinkenlights Card/`** — Visual bus monitoring with LEDs showing address bus (16), data bus (8), and control signals (8) in real time.

**`Hardware/Prototype Card/`** — Blank prototyping area with integrated breadboard and full bus access headers.

## Helpers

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

## Adapters

**`Hardware/RTC Adapter/`** — A DS1501 real-time clock and its 32.768 kHz crystal on a DIP-28 plug, in place of the DS1511Y. The DS1511Y is a DS1501 with its crystal and a lithium cell in one module, and the family's most expensive chip: $41.36 at Digi-Key, against $23.19 for the adapter's DS1501YZN+ (2026-11-19). The adapter plugs into the DS1511Y's socket on any RTC Card or [ACE Board](https://github.com/AC6502/AC6502-ACE/blob/main/Hardware/README.md#the-rtc), Rev 1.0 included, and fits inside the module's outline. The BIOS runs it as it runs the DS1511Y: the registers, the 256 bytes of NVRAM and the pinout are the same. The plug's pins 2, 3, 21 and 25 connect to nothing, so the adapter's crystal is never in parallel with a 1.1 board's own. *(Untested)*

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

[BOM.md's build notes](../BOM.md#build-notes) say how to build the adapter.

<!-- Stock BIOS: generated by Tools/bios/gen.py from Tools/data/bios.json. Edit that file, not this section. -->
## Works with the stock BIOS

Whether each board works with the stock BIOS, and what it takes if not. The stock BIOS for the COB is **BIOS 1.x**, from the `v1.x` branch of [AC6502-BIOS](https://github.com/AC6502/AC6502-BIOS). The ACE runs BIOS 2.x, for an AC6502-PICOVDP. A COB can also run BIOS 2.x with a VGA Card 1.1, or a VGA Card 1.0 with the optional wire in its build note, carrying a PICO9918 PRO running AC6502-PICOVDP, set up as the [ACE's video card](https://github.com/AC6502/AC6502-ACE/blob/main/Firmware/README.md#video-card) is. Today's COBs, built with a VGA Card 1.0 or a Video Card, stay on BIOS 1.x. The BIOS looks for each card in its own 1 KB window at boot, and uses only what it finds.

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
| CPU Card Pro | 1.1 | **Compatible** | Designed for it: the 65816 starts in its 6502 emulation mode, and BIOS 1.x uses no instruction the 65816 lacks (no `RMB`, `SMB`, `BBR` or `BBS`). Never built: its label is in [Which revision to make](../README.md#which-revision-to-make). | BIOS 1.x sources, searched 2026-11-15 |
| Clock Card | 1.0, 1.1 | **Nothing to support** | The clock, reset and power on a card: no registers. | Schematic |
| Clock Helper | 1.0, 1.1 | **Nothing to support** | Single-step and halt for the clock: no registers. | Schematic |
| DB25 Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card's ports: no registers of its own. | Schematic |
| GPIO Breadboard Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card's ports: no registers of its own. | Schematic |
| GPIO Card | 1.0, 1.1 | **Compatible** | Its 65C22 VIA answers in IO 6 (`$9400`), where the BIOS looks for the keyboard and joystick VIA. | BIOS 1.x `Kernal.asm` `ProbeGPIO` |
| GPIO Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card's ports: no registers of its own. | Schematic |
| Joystick Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card: BASIC's `JOY()` reads it through the card's VIA. | Schematic; BIOS 1.x `Kernal.asm` |
| Keyboard Encoder Helper | 1.0, 1.1 | **Nothing to support** | A helper behind the GPIO Card: the BIOS reads its keys through the card's VIA. Its ATmega1284 runs the [KEH Controller](../Firmware/README.md#keh-controller) firmware. | Schematic; BIOS 1.x `Kernal.asm` `InitKBImpl` |
| Keyboard Helper | 1.0, 1.1 | **Nothing to support** | A key matrix behind the Keyboard Encoder Helper: no registers. | Schematic |
| LCD Card | 1.0, 1.1 | **Not used by the BIOS** | Your own software drives the LCD: the BIOS has no LCD support. In IO 6 the BIOS finds the card's 65C22 VIA at start-up and takes it for a GPIO Card, setting both its ports to inputs for a keyboard, but it never drives the LCD. The VIA goes in IO 6 (`$9400`), the GPIO window, or in a window no other card uses in a machine with a GPIO Card. | README [Jumpers](#jumpers); BIOS 1.x and 2.x `Kernal.asm` `ProbeGPIO`, `InitKBImpl` |
| Mega Helper | 1.0, 1.1 | **Nothing to support** | An Arduino Mega on the bus, running its own sketch: no registers. | Schematic |
| Memory Card | 1.0, 1.1 | **Compatible** | The RAM, and the ROM that holds the BIOS. | Schematic |
| PS2 Helper | 1.0, 1.1 | **Nothing to support** | Feeds a PS/2 keyboard into the Keyboard Encoder Helper's matrix: no registers. | Schematic; [PS2 Keyboard Controller](../Firmware/README.md#ps2-keyboard-controller) |
| Prototype Card | 1.0, 1.1 | **Nothing to support** | A blank card for a circuit of your own: no registers until you build one. | Schematic |
| RAM Card | 1.0 | **Compatible** | The BIOS finds both windows, IO 1 (`$8000`) and IO 2 (`$8400`), and BASIC's `BANK` sets the first window's bank. Rev 1.0's one latch gives both windows the same bank number, which matters only to a program that uses the second window itself; see its build note. | BIOS 1.x `Kernal.asm` `ProbeRAM` and BASIC's `BANK`; netlist, `Tests/check-schematics.mjs` |
| RAM Card | 1.1 | **Compatible** | The BIOS finds both windows, IO 1 (`$8000`) and IO 2 (`$8400`), each with its own bank latch, as on the ACE Board 1.1. Not yet built: its label is in [Which revision to make](../README.md#which-revision-to-make). | BIOS 1.x `Kernal.asm` `ProbeRAM`; netlist, `Tests/check-schematics.mjs` |
| RTC Adapter | 1.1 | **Compatible** | Its DS1501 is the chip inside the DS1511Y, so the BIOS finds the clock and its battery-backed RAM in the host board's socket, at IO 3 (`$8800`). Use BIOS 1.8 or 2.2.0 or later, which clear the DS1501's Crystal Select bit at every boot ([AC6502-BIOS #4](https://github.com/AC6502/AC6502-BIOS/issues/4)); an older BIOS leaves it as the chip powered up, and set it runs the clock slow. Not yet built: its label is in [Which revision to make](../README.md#which-revision-to-make). | DS1501/DS1511 datasheet; BIOS 1.x and 2.x `Kernal.asm` `ProbeRTC` |
| RTC Card | 1.0, 1.1 | **Compatible** | Its DS1511Y answers in IO 3 (`$8800`), where the BIOS looks for the clock and its battery-backed RAM. Any revision also takes the RTC Adapter, and Rev 1.1 a DS1501 at U1: either needs BIOS 1.8 or 2.2.0 or later, which clears the DS1501's Crystal Select bit ([AC6502-BIOS #4](https://github.com/AC6502/AC6502-BIOS/issues/4)); see the build notes in [BOM.md](../BOM.md#build-notes). | BIOS 1.x `Kernal.asm` `ProbeRTC` |
| Serial Card | 1.0, 1.1 | **Compatible** | Its R6551AP answers in IO 5 (`$9000`), where the BIOS looks for the serial port. | BIOS 1.x `Kernal.asm` `ProbeSerial` |
| Serial Card Pro | 1.0, 1.1 | **Compatible** | Its R6551AP answers in IO 5 (`$9000`), where the BIOS looks for the serial port. | BIOS 1.x `Kernal.asm` `ProbeSerial` |
| Sound Card | 1.0, 1.1 | **Compatible** | Its ARMSID answers in IO 7 (`$9800`), where the BIOS looks for the SID. | BIOS 1.x `Kernal.asm` `ProbeSID` |
| Storage Card | 1.0, 1.1 | **Compatible** | Its CompactFlash card answers in IO 4 (`$8C00`), where the BIOS's storage probe looks, and `LOAD`, `SAVE` and `DIR` use it. | BIOS 1.x `Kernal.asm` `StInit` |
| Storage Card Pro | 1.1 | **Compatible** | Designed for it: the card answers in IO 4 (`$8C00`) as the Storage Card's CompactFlash card does, so the BIOS uses its SD card, or its built-in drive, with no change. Not yet built: its label is in [Which revision to make](../README.md#which-revision-to-make). The ACE SD Adapter 1.1, the same circuit and firmware on the ACE, does this with the stock BIOS 2.2.0 at 1 and 2 MHz. | Its design (owner, 2026-11-15); the ACE SD Adapter's bench, 2026-12-09 (AC6502-ACE) |
| VERA Helper | 1.0, 1.1 | **Not used by the BIOS** | Your own software drives the VERA module: the BIOS has no VERA support. In IO 8, BIOS 1.x's start-up test for a video card can pass on the VERA's registers and take it for one, but the BIOS can't drive it. The board goes in IO 8 (`$9C00`), the video window, or in a window no other card uses in a machine with a VGA Card or Video Card. | README [Jumpers](#jumpers); BIOS 1.x `Kernal.asm` `ProbeVideo` |
| VGA Card | 1.0 | **After a step** | Cut JP1, as its build note says: bridged, as made, it lets the pico9918 hold `IRQB` high, and the keyboard and serial input stop working. Then the BIOS finds the pico9918, a TMS9918A to BIOS 1.x, in IO 8 (`$9C00`). For BIOS 2.x, the build note also has an optional wire from the `A1` finger to the pico9918's `MODE1`. | BIOS 1.x `Kernal.asm` `ProbeVideo`; BOM.md build notes |
| VGA Card | 1.1 | **Compatible** | The BIOS finds the pico9918, a TMS9918A to BIOS 1.x, in IO 8 (`$9C00`). JP1 ships open. Rev 1.1 also lets a COB run BIOS 2.x: `A1` reaches the pico9918's `MODE1`, so a PICO9918 PRO running AC6502-PICOVDP answers on both its port pairs, as on the ACE. Not yet built: its label is in [Which revision to make](../README.md#which-revision-to-make). | BIOS 1.x `Kernal.asm` `ProbeVideo`; BIOS 2.x `Kernal.asm` `ProbeVideo` |
| Video Card | 1.0, 1.1 | **Compatible** | Its TMS9918A answers in IO 8 (`$9C00`), where BIOS 1.x looks for video. | BIOS 1.x `Kernal.asm` `ProbeVideo` |

<!-- End of stock BIOS -->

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

A revision that doesn't follow this yet says so in its known issues in [BOM.md](../BOM.md), with what to fit or remove.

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
