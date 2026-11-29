; The Flash Cart read tests, step 4c (2026-11-09): which zero-page addresses make `(zp),y` reads of the cart fail?
;
; Sent by the loader cart (`node run.mjs sweep --cart`). For every pointer address P
; in $04-$22 and $3A-$DE (the zero page the Kernal leaves free while a cart runs),
; the pointer is written at P/P+1 and cart page $CF is read twice per byte with
; lda (P),y / cmp (P),y, stepping through the window banks. Per pass, each P gets
; SCANS page scans.
;
; For each P it counts mismatches, and of those, the ones whose first read was $EF
; (from $EFxx: A13 set) and $FE (from $FExx/$FFxx: A13 and A12 set).
;
;   P pp tttt               after each pass: total mismatches so far
;   L aa tttt eeee ffff     at the end, each P with any: address, total, $EF, $FE
;   T tttt                  total
;   !                       done; back to the loader

.setcpu "65C02"
.include "machine.inc"

BANK        = $E000
.ifndef PASSES
PASSES      = 4
.endif
.ifndef SCANS
SCANS       = 32
.endif
TARGET      = $CF
COUNTS      = $2000             ; 3 x 256 words: total, $EF, $FE, indexed by P

.segment "CODE"
  BasicStub

Start:
  ldx #0                        ; clear the counters ($2000-$25FF)
@Clear:
  stz COUNTS,x
  stz COUNTS+$100,x
  stz COUNTS+$200,x
  stz COUNTS+$300,x
  stz COUNTS+$400,x
  stz COUNTS+$500,x
  inx
  bne @Clear
  stz Total
  stz Total+1
  stz CurBank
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
  lda #$04
  sta Ptr
NewPtr:
  lda Ptr                       ; patch both operands with P
  sta ZpOp1
  sta ZpOp2
  lda #SCANS
  sta Scan
NextScan:
  lda CurBank                   ; the next window bank, skipping $3F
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
  ldx Ptr                       ; the pointer itself, at P and P+1
  stz $00,x
  lda #TARGET
  sta $01,x
  ldy #0
ZpL:
  .byte $B1                     ; lda (P),y
ZpOp1:
  .byte $00
  .byte $D1                     ; cmp (P),y
ZpOp2:
  .byte $00
  bne Bad
ZpNext:
  iny
  bne ZpL
  dec Scan
  bne NextScan

  lda Ptr                       ; the next P: $04-$22, then $3A-$DE
  inc a
  cmp #$23
  bne @NotGap
  lda #$3A
@NotGap:
  sta Ptr
  cmp #$DF
  bne NewPtr

  stz BANK
  lda #'P'
  jsr SerialChrout
  jsr Space
  lda Pass
  jsr PrintHex
  jsr Space
  lda Total+1
  jsr PrintHex
  lda Total
  jsr PrintHex
  jsr NewLine
  inc Pass
  lda Pass
  cmp #PASSES
  beq Report
  jmp NewPass

; A mismatch: count it under P, and by what the first read was.
Bad:
  sta First
  sty Yreg
  lda Ptr
  asl
  tax                           ; X = (P * 2) & $FF; the carry says which half
  lda #0
  rol
  sta Half                      ; 0 for P < $80, 1 for P >= $80
  ldy #0                        ; counter set 0: every mismatch
  jsr Bump
  lda First
  cmp #$EF
  bne @NotEF
  ldy #2
  jsr Bump
@NotEF:
  lda First
  cmp #$FE
  bne @NotFE
  ldy #4
  jsr Bump
@NotFE:
  inc Total
  bne @Back
  inc Total+1
@Back:
  ldy Yreg
  jmp ZpNext

; Increment the word for P in counter set Y/2: COUNTS + set * $200 + Half * $100 + X.
Bump:
  phx
  tya
  clc
  adc Half
  clc
  adc #>COUNTS
  sta BumpLo+2
  sta BumpHi+2
BumpLo:
  inc COUNTS,x                  ; low byte (page patched above)
  bne BumpDone
  inx                           ; X is even, so X + 1 stays in the page
BumpHi:
  inc COUNTS,x                  ; high byte
BumpDone:
  plx
  rts

Report:
  stz Ptr
@Loop:
  lda Ptr
  asl
  tax
  lda #0
  rol
  sta Half
  jsr Fetch                     ; Word0 = total for P
  lda Word+1
  ora Word
  beq @Skip
  lda #'L'
  jsr SerialChrout
  jsr Space
  lda Ptr
  jsr PrintHex
  ldy #0
@Sets:
  jsr Space
  phy
  jsr FetchSet
  lda Word+1
  jsr PrintHex
  lda Word
  jsr PrintHex
  ply
  iny
  iny
  cpy #6
  bne @Sets
  jsr NewLine
@Skip:
  inc Ptr
  bne @Loop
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

Fetch:
  ldy #0
FetchSet:                       ; Y = set * 2; X and Half from Ptr; result in Word
  tya
  clc
  adc Half
  clc
  adc #>COUNTS
  sta @Lo+2
  sta @Hi+2
@Lo:
  lda COUNTS,x
  sta Word
@Hi:
  lda COUNTS+1,x
  sta Word+1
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

Banner:
  .byte $0D, $0A, "CART-READS STEP 4C: POINTER ADDRESS SWEEP, CART CF", $0D, $0A, $00

Pass:       .res 1
Ptr:        .res 1
Scan:       .res 1
CurBank:    .res 1
First:      .res 1
Half:       .res 1
Yreg:       .res 1
Total:      .res 2
Word:       .res 2
