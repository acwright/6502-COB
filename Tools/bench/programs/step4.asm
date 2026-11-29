; The Flash Cart read tests, step 4, widened (2026-11-09): where does the bad address bit come from?
;
; Sent by the loader cart over XMODEM (`node run.mjs step4 --cart`), with the
; fingerprinted 1 MB loader cart fitted. Step 3 showed that a bad read of $CFxx comes
; from $EFxx or $FFxx and one of $D7xx from $F7xx: A13, and sometimes A12, read as 1.
; Either the CPU latched the pointer byte wrong (H1) or the cart decoded those lines
; high (H2). Thirteen conditions, interleaved, each a page read twice per byte:
;
;   0  (zp),y        cart $CF   the reference
;   1  (zp),y        cart $D7   the reference
;   2  abs,y @ $00C0 cart $CF   operand from zero page: $00 -> $CF, as (zp),y
;   3  abs,y @ $0F00 cart $CF   $0F -> $CF: only A14 and A15 rise
;   4  abs,y @ $4000 cart $CF   $40 -> $CF: A15 and A8-A11 rise, A14 stays high
;   5  abs,y @ $6000 cart $CF   $60 -> $CF: as the cart's own $E0 -> $CF, but from RAM
;   6  abs,y @ $1700 cart $D7   $17 -> $D7: only A14 and A15 rise
;   7  abs,y @ $4100 cart $D7   $41 -> $D7: A15, A12, A10, A9 rise, A14 stays high
;   8  (zp),y        RAM  $4F   the cart can't answer: a bad read is the CPU's
;   9  (zp),y        RAM  $57
;  10  (zp),y        ROM  $AF   the ACE's ROM, still mapped at $A000-$BFFF with a cart
;  11  (zp),y        ROM  $B7
;  12  (zp),y        cart $CE   control: never failed
;
; RAM pages $4F and $57 hold (Y * 7 + $11) AND $3F; $5F, $6F, $77 and $7F, where a
; pointer byte with D3, D4 or D5 wrongly set would land, hold their own page number.
;
;   P pp n0 n1 ... n12     after each pass: mismatches so far, per condition
;   C cc nnnn              at the end, per condition
;   R cc bb pp yy ff tt    condition, bank, page, Y, first read, third read
;   T eeee                 total (at most 100 records are kept per condition)
;   !                      done; back to the loader

.setcpu "65C02"
.include "machine.inc"

BANK        = $E000
PTR         = $3B               ; target page pointer, $3B/$3C, as ReadTwice
RECPTR      = $3D
NEXTPTR     = $3F               ; where an abs loop's mismatch handler returns to

NCOND       = 13
.ifndef PASSES
PASSES      = 16                ; about 2.5 minutes
.endif
.ifndef SCANS
SCANS       = 128               ; page scans per condition per pass (128 x 512 reads)
.endif
MAXREC      = 1300
PERCOND     = 100               ; records kept per condition
RECSIZE     = 6
RECBUF      = $2000             ; outside the file, below every page the test uses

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
  lda #SCANS
  sta Scan
NextScan:
  ldx Cond
  lda CondPage,x
  sta CurPage
  stz PTR
  sta PTR+1
  cmp #$C0                      ; a cart page: step to the next window bank
  bcc @NoBank
  lda CurBank
  inc a
  cmp #$3F
  bne @NotFixed
  inc a
@NotFixed:
  cmp #$80
  bcc @Bank
  lda #0
@Bank:
  sta CurBank
  sta BANK
@NoBank:
  lda Cond
  asl
  tax
  lda CondLoop,x                ; the loop's address, and its re-entry point (+10)
  sta Call+1
  clc
  adc #10
  sta NEXTPTR
  lda CondLoop+1,x
  sta Call+2
  adc #0
  sta NEXTPTR+1
Call:
  jsr $FFFF                     ; patched: the condition's loop
  dec Scan
  bne NextScan
  inc Cond
  lda Cond
  cmp #NCOND
  bne NewCond

  stz BANK                      ; progress: P pp then every condition's count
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

; --- The (zp),y loop: run in place; the cycle before each data read is $003C. ---

ZpLoop:
  ldy #0
ZpL:
  lda (PTR),y
  cmp (PTR),y
  bne ZpBad
ZpNext:
  iny
  bne ZpL
  rts
ZpBad:
  jsr Record
  bra ZpNext

; --- The abs,y loop: copied to each address in CondLoop, its operands patched. ---
; Laid out so that the re-entry point (iny) is at +10, whatever the copy's address.

AbsTemplate:
  ldy #0                        ; +0
  lda $CF00,y                   ; +2  operand high byte at +4
  cmp $CF00,y                   ; +5  operand high byte at +7
  bne @Bad                      ; +8
  iny                           ; +10
  bne AbsTemplate + 2           ; +11 (relative, so it survives the copy)
  rts                           ; +13
@Bad:
  jmp AbsMismatch               ; +14 (absolute: back into this program)
ABSLEN = * - AbsTemplate

AbsMismatch:
  jsr Record
  jmp (NEXTPTR)

; A = the first read, Y = the offset. Counts it, keeps a record, keeps Y.
Record:
  sta First
  lda (PTR),y                   ; the third read, by (zp),y as in ReadTwice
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
@Keep:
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

; --- Setup: counters, the RAM pages, the abs loop copies. ---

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

  ldy #0                        ; $4F and $57: (Y * 7 + $11) AND $3F
  lda #$11
@Data:
  pha
  and #$3F
  sta $4F00,y
  sta $5700,y
  pla
  clc
  adc #7
  iny
  bne @Data
@Marks:                         ; the landing pages: their own page number
  lda #$5F
  sta $5F00,y
  lda #$6F
  sta $6F00,y
  lda #$77
  sta $7700,y
  lda #$7F
  sta $7F00,y
  iny
  bne @Marks

  ldx #0                        ; copy the abs loop for each abs condition
@Copy:
  lda CondKind,x
  beq @Skip
  phx
  txa
  asl
  tax
  lda CondLoop,x
  sta NEXTPTR                   ; NEXTPTR doubles as the copy's destination here
  lda CondLoop+1,x
  sta NEXTPTR+1
  plx
  phx
  lda CondPage,x
  pha
  ldy #0
@Byte:
  lda AbsTemplate,y
  sta (NEXTPTR),y
  iny
  cpy #ABSLEN
  bne @Byte
  pla                           ; patch both operands' high bytes (+4, +7)
  ldy #4
  sta (NEXTPTR),y
  ldy #7
.ifdef FAKE                     ; test builds only: compare with the next page, so most bytes mismatch
  inc a
.endif
  sta (NEXTPTR),y
  plx
@Skip:
  inx
  cpx #NCOND
  bne @Copy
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

; --- The conditions ---

CondPage:
  .byte $CF, $D7, $CF, $CF, $CF, $CF, $D7, $D7, $4F, $57, $AF, $B7, $CE
CondKind:                       ; 0 = the (zp),y loop, 1 = an abs,y copy
  .byte 0,   0,   1,   1,   1,   1,   1,   1,   0,   0,   0,   0,   0
CondLoop:
  .word ZpLoop, ZpLoop, $00C0, $0F00, $4000, $6000, $1700, $4100
  .word ZpLoop, ZpLoop, ZpLoop, ZpLoop, ZpLoop

Banner:
  .byte $0D, $0A, "CART-READS STEP 4: 13 CONDITIONS", $0D, $0A, $00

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
CondRec:    .res NCOND * 2      ; only the first NCOND are used

.assert * < $0F00, error, "the program must end below the $0F00 loop copy"
