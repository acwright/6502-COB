; The loader cart, for the 1 MB Flash Cart on the ACE (BIOS 2.x).
;
; At reset it brings the machine up with KernalInit, sends the console to serial,
; and then loops: take a program over XMODEM into $0800 (XModemLoad, which sends
; NAK until the host starts), call it at $080C (the byte after the .prg's BASIC
; stub, so the same .prg also runs from BASIC), and wait for the next one.
;
; Only the fixed bank holds code. make-image.py fills everything else with the
; fingerprint (build.mjs).
;
; Build with -D NOXMODEM for an emulator check: it calls $080C straight away, for a
; program placed there with `6502 run --bin 0x0800=...`.

.setcpu "65C02"
.include "6502-VDP.inc"

BANK      = $E000

.segment "FIXED"

CartReset:
  ldx #$FF
  txs
  stz BANK                      ; RESB clears the register too; say so anyway
  jsr KernalInit
  cli
  lda #$01
  jsr SetIOMode
  ldx #0
@Banner:
  lda Banner,x
  beq Loop
  jsr SerialChrout
  inx
  bra @Banner

Loop:
.ifndef NOXMODEM
  lda #<$0800
  sta XFER_PTR
  lda #>$0800
  sta XFER_PTR+1
  jsr XModemLoad
  bcs Loop                      ; timed out or cancelled: wait again
.endif
  stz BANK
  jsr $080C
  stz BANK
.ifdef NOXMODEM
@Stop:
  bra @Stop
.else
  bra Loop
.endif

IrqTrampoline:
  jmp (IRQ_PTR)

NmiTrampoline:
  jmp (NMI_PTR)

Banner:
  .byte CHAR_CR, CHAR_LF, "CART-READS LOADER", CHAR_CR, CHAR_LF, $00

.segment "VECTORS"
.word NmiTrampoline
.word CartReset
.word IrqTrampoline
