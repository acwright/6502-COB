; Does the banked RAM misread the way the main RAM does? (2026-11-23)
;
; The read fault: the CPU sometimes latches D5 (now and then D4) of a byte read from the
; Alliance RAM as 1, when the RAM's /OE is RB. step4d provokes it on the main RAM: a loop
; of lda (zp),y / cmp (zp),y, whose pointer bytes come from zero page and whose data comes
; from the cart. On 2026-11-23 `check-ram` read the banked RAM clean while step4d failed
; the main RAM as built, so check-ram can't show it, and this check is needed instead.
;
; The banked RAM (an Alliance AS6C4008 on the ACE and the COB RAM Card) keeps its /OE on
; RB with the one-wire fix fitted, so this runs step4d's own loop from the banked RAM. Its
; abs,y form, lda $pp00,y / cmp $pp00,y, is copied to the address under test and run there:
; every opcode and operand byte is then fetched from that memory, each operand's high byte
; straight after the byte before it, and a misread operand sends that read to another page,
; so the two reads differ and the loop records it. The same copy runs from main RAM too, to
; show whether this form provokes the fault at all, and two of step4d's (zp),y conditions
; ride along as the positive control:
;
;   0  (zp),y  pointer at $3B/$3C   page $D7  main RAM  control (step4d's condition 1)
;   1  (zp),y  pointer at $9B/$9C   page $D7  main RAM  control (step4d's strongest)
;   2  abs,y   code at $3800        page $CF  main RAM  this form, reference
;   3  abs,y   code at $3800        page $D7  main RAM  this form, reference
;   4  abs,y   code at $8100        page $CF  banked RAM, window 0 (IO 1)
;   5  abs,y   code at $8100        page $D7  banked RAM, window 0
;   6  abs,y   code at $8500        page $CF  banked RAM, window 1 (IO 2)
;   7  abs,y   code at $8500        page $D7  banked RAM, window 1
;
; Reading it: as built (U7's /OE on RB), 0 and 1 should fail, as in step4d. If 2 and 3
; fail too, this form provokes the fault, and 4-7 say whether the banked RAM has it. If 2
; and 3 read 0 as well, the form doesn't provoke it and 4-7 say nothing.
;
; Both windows' latches are set to bank $01 for the run and cleared at the end. Each copy is
; read back after it is written; a copy that doesn't read back prints `V cc` and that
; condition is skipped. The INJECT build (with PASSES=1 SCANS=4) is the self-test: conditions
; 3, 5 and 7 compare against the wrong page and must count about 1,000 each. Without both banked-RAM windows (HW_PRESENT bits 0 and 1) it prints
; `N` and stops. Output otherwise as step4d: P pp n0 ... n7, C cc nnnn,
; R cc bb pp yy ff tt, T eeee, !

.setcpu "65C02"
.include "machine.inc"

BANK        = $E000
HW_PRESENT  = $030D
LATCH0      = $83FF             ; window 0's bank latch (IO 1, $8000-$83FE)
LATCH1      = $87FF             ; window 1's bank latch (IO 2, $8400-$87FE)
TESTBANK    = $01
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
RECBUF      = $2000             ; up to NCOND * PERCOND * RECSIZE = 4,800 bytes: below $3800

.segment "CODE"
  BasicStub

Start:
  ldx #0
@Banner:
  lda Banner,x
  beq @Hw
  jsr SerialChrout
  inx
  bra @Banner
@Hw:
  lda HW_PRESENT
  and #$03
  cmp #$03
  beq @Go
  lda #'N'                      ; no banked RAM: nothing to test
  jsr SerialChrout
  jsr NewLine
  lda #DONE_MARK
  jsr SerialChrout
  jmp NewLine
@Go:
  jsr Setup
  stz Pass
NewPass:
  stz Cond
NewCond:
  jsr Prepare                   ; put this condition's loop or pointer in place
  ldx Cond
  lda Skip,x
  bne CondDone
  lda #SCANS
  sta Scan
NextScan:
  lda CurBank                   ; the next cart bank, skipping $3F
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
CondDone:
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
  stz LATCH0                    ; leave both windows on bank 0, as the BIOS expects
  stz LATCH1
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
; pointer address; for abs,y, copy the template to its address, check the copy reads
; back, and set NEXTPTR. A copy that doesn't read back marks the condition skipped.
Prepare:
  ldx Cond
  stz Skip,x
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
  lda CmpPage,x
  ldy #7
  sta (DSTPTR),y
  ldy #0                        ; read the copy back
@Check:
  lda AbsTemplate,y
  cpy #4
  bne @Not4
  lda CondPage,x
@Not4:
  cpy #7
  bne @Cmp
  lda CmpPage,x
@Cmp:
  cmp (DSTPTR),y
  bne @Bad
  iny
  cpy #ABSLEN
  bne @Check
  rts
@Bad:
  inc Skip,x
  lda #'V'
  jsr SerialChrout
  jsr Space
  lda Cond
  jsr PrintHex
  jmp NewLine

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
  dex
  bpl @Clear
  ldx #NCOND - 1
@ClearCond:
  stz CondRec,x
  stz Skip,x
  dex
  bpl @ClearCond
  stz Total
  stz Total+1
  stz RecN
  stz RecN+1
  stz CurBank
  lda #TESTBANK                 ; both windows on the test bank for the whole run
  sta LATCH0
  sta LATCH1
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
  .byte $D7, $D7, $CF, $D7, $CF, $D7, $CF, $D7
CmpPage:                        ; the cmp's page: CondPage, except in the self-test
.ifdef INJECT
  ; The self-test: conditions 3, 5 and 7 compare against $F7, the page a D5 misread of $D7
  ; gives, so they fail on (almost) every byte, as a misread on every read would.
  .byte $D7, $D7, $CF, $F7, $CF, $F7, $CF, $F7
.else
  .byte $D7, $D7, $CF, $D7, $CF, $D7, $CF, $D7
.endif
CondKind:                       ; 0 = (zp),y, 1 = abs,y from a copy
  .byte 0,   0,   1,   1,   1,   1,   1,   1
CondZp:                         ; (zp),y: the pointer's address
  .byte $3B, $9B, 0,   0,   0,   0,   0,   0
CondCode:                       ; abs,y: where the copy runs
  .word 0, 0, $3800, $3800, $8100, $8100, $8500, $8500

Banner:
  .byte $0D, $0A, "BANKREADS: STEP4D'S LOOP FROM MAIN AND BANKED RAM", $0D, $0A, $00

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
Skip:       .res NCOND

.assert * < $2000, error, "the program must end below RECBUF"
