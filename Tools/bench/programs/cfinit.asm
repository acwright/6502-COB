; Brings up the CompactFlash card after a 2 MHz boot.
;
; BIOS 2.x's StInit counts its ready timeout in CPU cycles, so at 2 MHz it can give up
; before the card answers (fixed in BIOS 2.2.0 and 1.8, which wait a fixed time): the boot banner then has no CF, and DIR
; says ?NO DEVICE ERROR. This does what StInit does, with a timeout about 30 times
; longer: wait for BSY clear and RDY set, set HW_CF in HW_PRESENT, then send Set
; Features $01 (8-bit transfers) and wait again. Addresses are the same in BIOS 2.0,
; 2.0.1 and 2.0.2. Load it over serial (`node run.mjs cfinit`); afterwards DIR and LOAD
; work from the card as usual. Prints the result to serial and to the screen.

.setcpu "65C02"
.include "machine.inc"

Chrout      := $A000
HW_PRESENT  := $030D
HW_CF       = %00001000
ST_FEATURE  := $8C01
ST_STATUS   := $8C07
ST_CMD      := $8C07
ST_BSY      = %10000000
ST_RDY      = %01000000
ST_ERR      = %00000001

.segment "CODE"
  BasicStub

Start:
  jsr WaitReady
  bcs Fail
  lda HW_PRESENT
  ora #HW_CF
  sta HW_PRESENT
  lda #$01                      ; 8-bit data I/O
  sta ST_FEATURE
  lda #$EF                      ; Set Features
  sta ST_CMD
  jsr WaitReady
  bcs Fail
  lda ST_STATUS
  and #ST_ERR
  bne Fail
  ldx #<(OkMsg - Msgs)
  bra Print
Fail:
  ldx #<(FailMsg - Msgs)
Print:
  lda Msgs,x
  beq Done
  jsr SerialChrout
  jsr Chrout
  inx
  bra Print
Done:
  lda #DONE_MARK
  jsr SerialChrout
  rts

; Carry clear when BSY is clear and RDY set; carry set after 32 x 65,536 tries.
WaitReady:
  lda #32
  sta Outer
  ldx #0
  ldy #0
@Poll:
  lda ST_STATUS
  bmi @Busy                     ; BSY is bit 7
  and #ST_RDY
  bne @Ready
@Busy:
  dey
  bne @Poll
  dex
  bne @Poll
  dec Outer
  bne @Poll
  sec
  rts
@Ready:
  clc
  rts

Msgs:
OkMsg:   .byte "CF READY: HW_CF SET, 8-BIT MODE ON", $0D, $0A, $00
FailMsg: .byte "CF DID NOT ANSWER", $0D, $0A, $00
Outer:   .res 1
