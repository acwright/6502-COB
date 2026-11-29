; The Flash Cart read tests, step 3 (2026-11-09): the reference read, on the fingerprinted 1 MB loader cart.
;
; Sent by the loader cart (cartloader.asm) over XMODEM and called at $080C
; (`node run.mjs cartreads --cart`). Each pass selects every bank value $00-$7F
; except $3F (the fixed bank) and reads pages $CE, $CF, $D6 and $D7 with exactly
; ReadTwice's loop: lda (PTR),y, then cmp (PTR),y, the pointer at $3B/$3C with its
; low byte $00. $CF and $D7 failed before; $CE and $D6 never did.
;
; For each mismatch it keeps bank, page, Y, the lda's value, a third read, and the
; byte at the same address with A13 flipped (the fixed bank's fingerprint, the page
; number $EE, $EF, $F6 or $F7).
;
;   P nnnn eeee            every 8 passes: passes done, mismatches so far
;   C pp nnnn              at the end: mismatches on page pp
;   R bb pp yy ff tt xx    at the end: bank, page, Y, first read, third read, A13-flipped byte
;   T eeee                 total mismatches (at most 400 records are kept)
;   !                      done; back to the loader

.setcpu "65C02"
.include "machine.inc"

BANK        = $E000
PTR         = $3B
PTR2        = $3D
RECPTR      = $3F

.ifndef PASSES
PASSES      = 64                ; about 2.5 minutes
.endif
MAXREC      = 400
RECSIZE     = 6
NPAGES      = 4

.segment "CODE"
  BasicStub

Start:
  ldx #NPAGES * 2 - 1
@Clear:
  stz Counts,x
  dex
  bpl @Clear
  stz Pass
  stz Pass+1
  stz Total
  stz Total+1
  stz RecN
  stz RecN+1
  lda #<RecBuf
  sta RECPTR
  lda #>RecBuf
  sta RECPTR+1

  ldx #0
@Banner:
  lda Banner,x
  beq NewPass
  jsr SerialChrout
  inx
  bra @Banner

NewPass:
  stz CurBank
NewBank:
  lda CurBank
  sta BANK
  stz PageIx
NewPage:
  ldx PageIx
  lda Pages,x
  sta CurPage
  stz PTR
  sta PTR+1
  ldy #0
Scan:
  lda (PTR),y
  cmp (PTR),y
  bne Mismatch
Next:
  iny
  bne Scan
  inc PageIx
  lda PageIx
  cmp #NPAGES
  bne NewPage
  inc CurBank
  lda CurBank
  cmp #$3F
  bne @NotFixed
  inc CurBank
@NotFixed:
  cmp #$80
  bne NewBank
  jmp EndPass

Mismatch:
  sta First
  lda (PTR),y
  sta Third
  stz PTR2
  lda PTR+1
  eor #$20
  sta PTR2+1
  lda (PTR2),y
  sta Flip
  lda PageIx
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
  lda RecN+1
  cmp #>MAXREC
  bcc @Keep
  bne Next
  lda RecN
  cmp #<MAXREC
  bcs Next
@Keep:
  phy
  tya
  ldy #2
  sta (RECPTR),y
  ldy #0
  lda CurBank
  sta (RECPTR),y
  iny
  lda CurPage
  sta (RECPTR),y
  ldy #3
  lda First
  sta (RECPTR),y
  iny
  lda Third
  sta (RECPTR),y
  iny
  lda Flip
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
  bne @Back
  inc RecN+1
@Back:
  jmp Next

EndPass:
  inc Pass
  bne @NoPassHi
  inc Pass+1
@NoPassHi:
  lda Pass
  and #$07
  bne @NoProgress
  lda #'P'
  jsr SerialChrout
  jsr Space
  lda Pass+1
  jsr PrintHex
  lda Pass
  jsr PrintHex
  jsr Space
  lda Total+1
  jsr PrintHex
  lda Total
  jsr PrintHex
  jsr NewLine
@NoProgress:
  lda Pass+1
  cmp #>PASSES
  bne @More
  lda Pass
  cmp #<PASSES
  beq Report
@More:
  jmp NewPass

Report:
  stz BANK
  ldx #0
@Page:
  lda #'C'
  jsr SerialChrout
  jsr Space
  phx
  txa
  lsr
  tax
  lda Pages,x
  plx
  jsr PrintHex
  jsr Space
  lda Counts+1,x
  jsr PrintHex
  lda Counts,x
  jsr PrintHex
  jsr NewLine
  inx
  inx
  cpx #NPAGES * 2
  bne @Page

  lda #<RecBuf
  sta RECPTR
  lda #>RecBuf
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

Pages:
  .byte $CE, $CF, $D6, $D7
Banner:
  .byte $0D, $0A, "CART-READS STEP 3: CART (ZP),Y READ-TWICE, PAGES CE CF D6 D7", $0D, $0A, $00

CurBank:    .res 1
CurPage:    .res 1
PageIx:     .res 1
First:      .res 1
Third:      .res 1
Flip:       .res 1
Pass:       .res 2
Total:      .res 2
RecN:       .res 2
Counts:     .res NPAGES * 2
RecBuf:     .res MAXREC * RECSIZE
