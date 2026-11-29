; The bisection (2026-11-10): can the CPU read the R6551 reliably on this bus?
;
; The first suspect at 2 MHz is the ACIA's read access: on paper, its data lines
; leave about 90 ns to rise from 2.0 V to the 3.5 V the W65C02S needs, and every
; other part on the ACE's data bus adds load. This reads the ACIA's two read/write
; registers, whose values are known, about a million times each, and counts every
; read that comes back different. Run at 1 MHz and 2 MHz in each bisection state.
;
; In `lda abs` the byte on the bus in the cycle before the read is the operand's high
; byte, $90 (%10010000), so bits 0-3, 5 and 6 of a pattern must rise and bit 7 or 4
; may have to fall. A slow rise shows as a 1 read as 0.
;
;   0  SC_CTRL ($9003) as the BIOS set it
;   1  SC_CMD  ($9002) as the BIOS left it
;   2  SC_CTRL = $FF
;   3  SC_CTRL = $6F   (bits 7 and 4 fall from $90)
;   4  SC_CMD  = $E3   (parity bits set; TIC kept, so the transmitter stays off)
;   5  RAM holding $FF (reference: a strong driver, expected never to fail)
;
; Interrupts are off during each condition, and the BIOS's register values are put
; back before anything is printed. Nothing must be sent to the ACE while it runs.
;
; Output: P pp c0 .. c5 (running 24-bit counts), R cc ee vv tt (condition, expected,
; read, a read straight after), C cc nnnnnn, T nnnnnn, !
;
; Build with --asm-define FAKE=1 for the emulator check: every condition then expects
; the wrong byte, so every read fails and the records show what each one really read.

.setcpu "65C02"
.include "machine.inc"

SC_CMD      := $9002
SC_CTRL     := $9003

RECPTR      = $E0

NCOND       = 6
.ifndef PASSES
PASSES      = 64
.endif
.ifndef SCANS
SCANS       = 64                ; 64 x 256 reads per condition per pass
.endif
PERCOND     = 100
RECSIZE     = 4
RECBUF      = $2000

.segment "CODE"
  BasicStub

Start:
  jsr Setup
  ldx #0
@Banner:
  lda Banner,x
  beq @Go
  jsr SerialChrout
  inx
  bra @Banner
@Go:
  jsr Settle                    ; let the banner's last byte leave the shift register
  stz Pass
NewPass:
  stz Cond
NewCond:
  php
  sei
  lda SC_CTRL                   ; the BIOS's values, put back after every condition
  sta SavedCtrl
  lda SC_CMD
  sta SavedCmd
  jsr Prepare                   ; write the pattern and patch the loop
  lda #SCANS
  sta Scan
@Scan:
  jsr ReadLoop
  dec Scan
  bne @Scan
  lda SavedCtrl
  sta SC_CTRL
  lda SavedCmd
  sta SC_CMD
  plp
  inc Cond
  lda Cond
  cmp #NCOND
  bne NewCond

  lda #'P'
  jsr SerialChrout
  jsr Space
  lda Pass
  jsr PrintHex
  ldx #0
@Prog:
  jsr Space
  jsr PrintCount
  inx
  inx
  inx
  cpx #NCOND * 3
  bne @Prog
  jsr NewLine
  jsr Settle
  inc Pass
  lda Pass
  cmp #PASSES
  beq Report
  jmp NewPass

Report:
  ldx #0
  ldy #0
@Cond:
  lda #'C'
  jsr SerialChrout
  jsr Space
  tya
  jsr PrintHex
  jsr Space
  jsr PrintCount
  jsr NewLine
  iny
  inx
  inx
  inx
  cpx #NCOND * 3
  bne @Cond
  lda #<RECBUF
  sta RECPTR
  lda #>RECBUF
  sta RECPTR+1
@Rec:
  lda RecN
  ora RecN+1
  beq @RecDone
  lda #'R'
  jsr SerialChrout
  ldy #0
@Field:
  jsr Space
  lda (RECPTR),y
  jsr PrintHex
  iny
  cpy #RECSIZE
  bne @Field
  jsr NewLine
  clc
  lda RECPTR
  adc #RECSIZE
  sta RECPTR
  bcc @NoHi
  inc RECPTR+1
@NoHi:
  lda RecN
  bne @NoBorrow
  dec RecN+1
@NoBorrow:
  dec RecN
  bra @Rec
@RecDone:
  lda #'T'
  jsr SerialChrout
  jsr Space
  ldx #NCOND * 3                ; Total sits straight after Counts
  jsr PrintCount
  jsr NewLine
  lda #DONE_MARK
  jsr SerialChrout
  jsr NewLine
  rts

; Prepare the current condition: patch the loop's address and expected value, and
; write the test pattern where the condition has one.
Prepare:
  lda Cond
  asl
  tax
  lda CondAddr,x
  sta ReadOp
  sta AgainOp
  sta WriteOp
  lda CondAddr+1,x
  sta ReadOp+1
  sta AgainOp+1
  sta WriteOp+1
  ldx Cond
  lda CondKind,x
  beq @AsSet
  cmp #2
  beq @Cmd
  lda CondValue,x               ; kind 1: write the pattern as it stands
  bra @Expect
@Cmd:
  lda SavedCmd                  ; kind 2: the pattern, with the BIOS's TIC bits
  and #$0C
  ora CondValue,x
@Expect:
  jsr WriteTarget
@AsSet:
  jsr ReadAgain                 ; expected = what the register holds now
.ifdef FAKE
  eor #$01                      ; the emulator check: every condition expects the wrong byte
.endif
  sta Expected
  sta ExpectOp
  rts

WriteTarget:
  .byte $8D                     ; sta abs, patched to the condition's address
WriteOp:
  .word $0000
  rts

; The read loop: 256 reads of one address, each compared with the expected value.
ReadLoop:
  ldy #0
RLoop:
  .byte $AD                     ; lda abs
ReadOp:
  .word $0000
  .byte $C9                     ; cmp #imm
ExpectOp:
  .byte $00
  bne RBad
RNext:
  dey
  bne RLoop
  rts
RBad:
  jsr Record
  bra RNext

ReadAgain:
  .byte $AD                     ; lda abs, the same address
AgainOp:
  .word $0000
  rts

Record:
  sta First
  jsr ReadAgain
  sta Third
  lda Cond                      ; Counts[Cond] += 1, Total += 1 (24-bit)
  sta Tmp
  asl
  adc Tmp
  tax
  jsr Inc24
  ldx #NCOND * 3
  jsr Inc24
  ldx Cond
  lda CondRec,x
  cmp #PERCOND
  bcs @Done
  inc CondRec,x
  phy
  ldy #0
  lda Cond
  sta (RECPTR),y
  iny
  lda Expected
  sta (RECPTR),y
  iny
  lda First
  sta (RECPTR),y
  iny
  lda Third
  sta (RECPTR),y
  ply
  clc
  lda RECPTR
  adc #RECSIZE
  sta RECPTR
  bcc @NoPtrHi
  inc RECPTR+1
@NoPtrHi:
  inc RecN
  bne @Done
  inc RecN+1
@Done:
  rts

Inc24:
  inc Counts,x
  bne @Done
  inc Counts+1,x
  bne @Done
  inc Counts+2,x
@Done:
  rts

; About 6 ms at 1 MHz (3 at 2 MHz): long enough for a byte at 19,200 baud to leave.
Settle:
  phx
  phy
  ldx #6
@Outer:
  ldy #0
@Inner:
  dey
  bne @Inner
  dex
  bne @Outer
  ply
  plx
  rts

Setup:
  ldx #(NCOND + 1) * 3 - 1
@Clear:
  stz Counts,x
  dex
  bpl @Clear
  ldx #NCOND - 1
@ClearRec:
  stz CondRec,x
  dex
  bpl @ClearRec
  stz RecN
  stz RecN+1
  lda #<RECBUF
  sta RECPTR
  lda #>RECBUF
  sta RECPTR+1
  lda #$FF
  sta RefByte
  rts

; Print the 24-bit count at Counts+X as six hex digits; keeps X and Y.
PrintCount:
  lda Counts+2,x
  jsr PrintHex
  lda Counts+1,x
  jsr PrintHex
  lda Counts,x
  jmp PrintHex

Space:
  lda #' '
  jmp SerialChrout

NewLine:
  lda #$0D
  jsr SerialChrout
  lda #$0A
  jmp SerialChrout

PrintHex:
  pha
  lsr
  lsr
  lsr
  lsr
  jsr PrintNibble
  pla
  and #$0F
PrintNibble:
  cmp #10
  bcc @Digit
  adc #6
@Digit:
  adc #'0'
  jmp SerialChrout

CondAddr:
  .word SC_CTRL, SC_CMD, SC_CTRL, SC_CTRL, SC_CMD, RefByte
CondKind:                       ; 0 read as set, 1 write the value, 2 the value with the BIOS's TIC bits
  .byte 0, 0, 1, 1, 2, 0
CondValue:
  .byte 0, 0, $FF, $6F, $E3, 0

Banner:
  .byte $0D, $0A, "CART-READS ACIAREADS: R6551 CONTROL AND COMMAND READ-BACK", $0D, $0A, $00

Pass:       .res 1
Cond:       .res 1
Scan:       .res 1
First:      .res 1
Third:      .res 1
Tmp:        .res 1
Expected:   .res 1
SavedCtrl:  .res 1
SavedCmd:   .res 1
RefByte:    .res 1
RecN:       .res 2
Counts:     .res NCOND * 3
Total:      .res 3
CondRec:    .res NCOND

.assert Total = Counts + NCOND * 3, error, "PrintCount reaches Total through Counts"
.assert * < $2000, error, "the program must end below RECBUF"
