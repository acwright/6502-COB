; The Flash Cart read tests, step 4d (2026-11-09): does the CPU itself put out the wrong address?
;
; Sent by the loader cart (`node run.mjs step4d --cart`), with SW69 positions 4 (CF)
; and 6 (VIA) OPEN, so that $8C00-$8FFF and $9400-$97FF are empty windows: a read
; there returns the last byte on the bus, the pointer byte. Pointers $8F and $97 have
; the same low bits as $CF and $D7, but the cart never answers them. If the CPU latches
; the pointer byte with A13 set, the read goes to $AFxx or $B7xx, the ACE's own ROM, and
; returns ROM data instead of the pointer byte. Only the CPU can make that happen.
;
;   0  pointer at $3B/$3C  value $CF  cart          reference
;   1  pointer at $3B/$3C  value $D7  cart          reference
;   2  pointer at $3B/$3C  value $8F  empty CF window
;   3  pointer at $3B/$3C  value $97  empty VIA window
;   4  pointer at $9B/$9C  value $CF  cart          (a strong address in step 4c)
;   5  pointer at $9B/$9C  value $8F  empty CF window
;   6  pointer at $9B/$9C  value $97  empty VIA window
;   7  pointer at $C3/$C4  value $8F  empty CF window (a clean address in step 4c)
;
; Output as step 4: P pp n0 ... n7, C cc nnnn, R cc bb pp yy ff tt, T eeee, !

.setcpu "65C02"
.include "machine.inc"

BANK        = $E000
RECPTR      = $E0               ; clear of every pointer and code copy below
NEXTPTR     = $E2
TPTR        = $E4               ; the target page, for the third read
DSTPTR      = $E6

NCOND       = 8
.ifndef PASSES
PASSES      = 16
.endif
.ifndef BANKEND
BANKEND     = $80               ; one past the last bank value; $3F for a 512 KB cart
.endif
.ifndef SCANS
SCANS       = 128
.endif
PERCOND     = 100
RECSIZE     = 6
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
  stz Pass
NewPass:
  stz Cond
NewCond:
  jsr Prepare                   ; put this condition's loop or pointer in place
  lda #SCANS
  sta Scan
NextScan:
  lda CurBank                   ; the next window bank, skipping $3F
  inc a
  cmp #$3F
  bne @NotFixed
  inc a
@NotFixed:
  cmp #BANKEND
  bcc @Bank
  lda #0
@Bank:
  sta CurBank
  sta BANK
  ldx Cond
  lda CondPage,x
  sta CurPage
  stz TPTR
  sta TPTR+1
  lda CondKind,x
  bne @Abs
  ldy CondZp,x                  ; (zp),y: set the pointer where this condition keeps it
  lda #0
  sta $0000,y
  lda CurPage
  sta $0001,y
  jsr ZpLoop
  bra @Done
@Abs:
  jsr CallAbs
@Done:
  dec Scan
  bne NextScan
  inc Cond
  lda Cond
  cmp #NCOND
  bne NewCond

  stz BANK
  lda #'P'
  jsr SerialChrout
  jsr Space
  lda Pass
  jsr PrintHex
  ldx #0
@Prog:
  jsr Space
  lda Counts+1,x
  jsr PrintHex
  lda Counts,x
  jsr PrintHex
  inx
  inx
  cpx #NCOND * 2
  bne @Prog
  jsr NewLine
  inc Pass
  lda Pass
  cmp #PASSES
  beq Report
  jmp NewPass

CallAbs:
  jmp (AbsEntry)                ; the copy Prepare put in place

Report:
  ldx #0
@Cond:
  lda #'C'
  jsr SerialChrout
  jsr Space
  txa
  lsr
  jsr PrintHex
  jsr Space
  lda Counts+1,x
  jsr PrintHex
  lda Counts,x
  jsr PrintHex
  jsr NewLine
  inx
  inx
  cpx #NCOND * 2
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
  lda Total+1
  jsr PrintHex
  lda Total
  jsr PrintHex
  jsr NewLine
  lda #DONE_MARK
  jsr SerialChrout
  jsr NewLine
  rts

; Prepare the current condition: for (zp),y, patch ZpLoop's two operands with its
; pointer address; for abs,y, copy the template to its address and set NEXTPTR.
Prepare:
  ldx Cond
  lda CondKind,x
  bne @Abs
  lda CondZp,x
  sta ZpOp1
  sta ZpOp2
  rts
@Abs:
  txa
  asl
  tax
  lda CondCode,x
  sta DSTPTR
  sta AbsEntry
  clc
  adc #10
  sta NEXTPTR
  lda CondCode+1,x
  sta DSTPTR+1
  sta AbsEntry+1
  adc #0
  sta NEXTPTR+1
  ldy #0
@Byte:
  lda AbsTemplate,y
  sta (DSTPTR),y
  iny
  cpy #ABSLEN
  bne @Byte
  ldx Cond
  lda CondPage,x
  ldy #4
  sta (DSTPTR),y
  ldy #7
  sta (DSTPTR),y
  rts

; --- (zp),y, run in place; ZpOp1 and ZpOp2 are patched with the pointer address. ---

ZpLoop:
  ldy #0
ZpL:
  .byte $B1                     ; lda (zp),y
ZpOp1:
  .byte $3B
  .byte $D1                     ; cmp (zp),y
ZpOp2:
  .byte $3B
  bne ZpBad
ZpNext:
  iny
  bne ZpL
  rts
ZpBad:
  jsr Record
  bra ZpNext

; --- abs,y template: re-entry (iny) at +10, operand high bytes at +4 and +7. ---

AbsTemplate:
  ldy #0
  lda $CF00,y
  cmp $CF00,y
  bne @Bad
  iny
  bne AbsTemplate + 2
  rts
@Bad:
  jmp AbsMismatch
ABSLEN = * - AbsTemplate

AbsMismatch:
  jsr Record
  jmp (NEXTPTR)

Record:
  sta First
  lda (TPTR),y
  sta Third
  lda Cond
  asl
  tax
  inc Counts,x
  bne @NoHi
  inc Counts+1,x
@NoHi:
  inc Total
  bne @NoTotalHi
  inc Total+1
@NoTotalHi:
  ldx Cond
  lda CondRec,x
  cmp #PERCOND
  bcs @Done
  inc CondRec,x
  phy
  tya
  ldy #3
  sta (RECPTR),y
  ldy #0
  lda Cond
  sta (RECPTR),y
  iny
  lda CurBank
  sta (RECPTR),y
  iny
  lda CurPage
  sta (RECPTR),y
  ldy #4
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

Setup:
  ldx #NCOND * 2 - 1
@Clear:
  stz Counts,x
  stz CondRec,x
  dex
  bpl @Clear
  stz Total
  stz Total+1
  stz RecN
  stz RecN+1
  stz CurBank
  lda #<RECBUF
  sta RECPTR
  lda #>RECBUF
  sta RECPTR+1
  rts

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

CondPage:
.ifdef VIAON
  ; SW69-6 closed (the VIA on): $97xx would read the VIA's timers, which change between
  ; the two reads, and on 2026-11-09 reading them coincided with a hang. Read the cart's $D7 there
  ; instead (the soak of 2026-11-22). The default build is unchanged.
  .byte $CF, $D7, $8F, $D7, $CF, $8F, $D7, $8F
.else
  .byte $CF, $D7, $8F, $97, $CF, $8F, $97, $8F
.endif
CondKind:                       ; all (zp),y here
  .byte 0,   0,   0,   0,   0,   0,   0,   0
CondZp:                         ; the pointer's address
  .byte $3B, $3B, $3B, $3B, $9B, $9B, $9B, $C3
CondCode:                       ; unused
  .word 0, 0, 0, 0, 0, 0, 0, 0

Banner:
  .byte $0D, $0A, "CART-READS STEP 4D: EMPTY WINDOWS, SW69 4 AND 6 OPEN", $0D, $0A, $00

AbsEntry:   .res 2
Pass:       .res 1
Cond:       .res 1
Scan:       .res 1
CurBank:    .res 1
CurPage:    .res 1
First:      .res 1
Third:      .res 1
Total:      .res 2
RecN:       .res 2
Counts:     .res NCOND * 2
CondRec:    .res NCOND

.assert * < $2000, error, "the program must end below RECBUF"
