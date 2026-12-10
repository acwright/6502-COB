# The COB's firmware

This repository contains firmware for the COB system's microcontrollers: [PlatformIO](https://platformio.org/)-based for the helpers' ATmega parts, and built with the [Raspberry Pi Pico SDK](https://github.com/raspberrypi/pico-sdk) for the Storage Card Pro's Raspberry Pi Pico 2. The VGA Card's pico9918 runs its own firmware, [Pico9918](https://github.com/visrealm/pico9918), and the ROM is [AC6502-BIOS](https://github.com/AC6502/AC6502-BIOS).

## KEH Controller
[`KEH Controller/`](KEH%20Controller/)

Firmware for the ATmega1284 on the Keyboard Encoder Helper. Provides:

- Simultaneous PS/2 keyboard and 8×8 matrix keyboard scanning
- ASCII conversion with modifier key support (Shift, Ctrl)
- Buffered, debounced input handling
- Parallel I/O to the AC6502 bus via 65C22 VIA

See [Firmware/KEH Controller/README.md](KEH%20Controller/README.md) for setup and usage instructions.

## PS2 Keyboard Controller
[`PS2 Keyboard Controller/`](PS2%20Keyboard%20Controller/)

Firmware for the ATmega328p on the PS2 Helper. Provides:

- Interrupt-driven PS/2 keyboard scan code reading
- MT8808 analog crosspoint switch matrix control
- Make/break detection and extended scan code support
- Function key emulation via FN key combinations

The MT8808 closes row/column contacts in place of physical key switches, so this
card connects to the **matrix inputs of a Keyboard Encoder Helper**, not to a
65C22 VIA. The encoder does the scanning and ASCII conversion; wired straight to
a VIA the card produces nothing, as the BIOS has no matrix-scanning code.

See [Firmware/PS2 Keyboard Controller/README.md](PS2%20Keyboard%20Controller/README.md) for setup and usage instructions.

## SCP Controller
[`SCP Controller/`](SCP%20Controller/)

Firmware for the Raspberry Pi Pico 2 on the Storage Card Pro 1.1, version 1.0.0. The card answers on the bus as the Storage Card's CompactFlash card does, so the stock BIOS can use an SD card, or the card's built-in flash drive when no SD card is in. `SCP Controller.uf2` in the folder is the build to flash: hold the Pico 2's BOOTSEL button, plug it into a computer, and copy the file onto the drive that appears.

**Untested on a card.** It's tested on Pico 2 test rigs, on real SD cards and flash and through its bus, but it hasn't yet answered a real 6502: no Rev 1.1 card has been made. The ACE SD Adapter 1.1 in [AC6502-ACE](https://github.com/AC6502/AC6502-ACE) has the same circuit, and its ASDA Controller is a copy of this firmware.

See [Firmware/SCP Controller/README.md](SCP%20Controller/README.md) for what it does, flashing it safely, its USB diagnostic port and building it.
