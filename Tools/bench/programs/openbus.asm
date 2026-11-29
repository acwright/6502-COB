; The Flash Cart read tests, step 2 (2026-11-09): what the ACE's data bus reads when nothing drives it.
;
; Run from BASIC on BIOS 2.x (`node run.mjs openbus`), with the CF window empty:
; the CF card out, or SW69 position 4 open. Reads every byte of pages $8C-$8F,
; 16 times over, in two modes:
;
;   mode 0   lda $8C00,y   (self-modified operand; the cycle before is the
;                           operand's high byte, the page)
;   mode 1   lda (PTR),y   (the cycle before is the pointer's high byte, the page)
;
; Each read is sorted: equal to the page number (the last byte on the bus), $FF,
; or anything else. The first 32 "anything else" reads are kept.
;
;   M m pp eeee ffff oooo  mode, page, reads equal to the page, $FF, other
;   O m pp yy vv           an "other" read: mode, page, Y, value
;   !                      done; back to BASIC

.setcpu "65C02"
.include "machine.inc"

PTR         = $3B
ZP_FIRST    = $3B
ZP_COUNT    = 2
REPS        = 16
MAXOTHER    = 32

.segment "CODE"
  BasicStub

Start:
  lda PTR
  sta SavedZp
  lda PTR+1
  sta SavedZp+1
  ldx #0
@Clear:
  stz Tally,x
  inx
  cpx #48
  bne @Clear
  stz OtherN

  ldx #0
@Banner:
  lda Banner,x
  beq @BannerDone
  jsr SerialChrout
  inx
  bra @Banner
@BannerDone:

  stz Mode
ModeLoop:
  lda #$8C
  sta CurPage
PageLoop:
  lda #REPS
  sta Rep
RepLoop:
  ldy #0
  lda Mode
  bne Indirect
  lda CurPage
  sta AbsOp+2
AbsLoop:
AbsOp:
  lda $8C00,y
  jsr Classify
  iny
  bne AbsLoop
  bra RepDone
Indirect:
  stz PTR
  lda CurPage
  sta PTR+1
IndLoop:
  lda (PTR),y
  jsr Classify
  iny
  bne IndLoop
RepDone:
  dec Rep
  bne RepLoop
  inc CurPage
  lda CurPage
  cmp #$90
  bne PageLoop
  inc Mode
  lda Mode
  cmp #2
  bne ModeLoop

; Report: one M line per mode and page, then the O lines.
  stz Mode
@RMode:
  lda #$8C
  sta CurPage
@RPage:
  jsr TallyIndex
  lda #'M'
  jsr SerialChrout
  jsr Space
  lda Mode
  jsr PrintHex
  jsr Space
  lda CurPage
  jsr PrintHex
  ldy #3
@Three:
  jsr Space
  lda Tally+1,x
  jsr PrintHex
  lda Tally,x
  jsr PrintHex
  inx
  inx
  dey
  bne @Three
  jsr NewLine
  inc CurPage
  lda CurPage
  cmp #$90
  bne @RPage
  inc Mode
  lda Mode
  cmp #2
  bne @RMode

  ldx #0
@Other:
  cpx OtherN
  beq @OtherDone
  lda #'O'
  jsr SerialChrout
  ldy #4
@Field:
  jsr Space
  lda Others,x
  jsr PrintHex
  inx
  dey
  bne @Field
  jsr NewLine
  bra @Other
@OtherDone:
  lda #DONE_MARK
  jsr SerialChrout
  jsr NewLine
  lda SavedZp
  sta PTR
  lda SavedZp+1
  sta PTR+1
  rts

; A = the value read, Y = the byte's offset in the page. Keeps Y.
Classify:
  sta Value
  jsr TallyIndex                ; X -> this mode and page's three counters
  lda Value
  cmp CurPage
  beq @Bump
  inx
  inx
  cmp #$FF
  beq @Bump
  inx
  inx
  lda OtherN                    ; keep the first MAXOTHER of these
  cmp #MAXOTHER * 4
  bcs @Bump
  phx
  tax
  lda Mode
  sta Others,x
  lda CurPage
  sta Others+1,x
  tya
  sta Others+2,x
  lda Value
  sta Others+3,x
  txa
  clc
  adc #4
  sta OtherN
  plx
@Bump:
  inc Tally,x
  bne @Done
  inc Tally+1,x
@Done:
  rts

; X = (Mode * 4 + page - $8C) * 6: three 2-byte counters per mode and page.
TallyIndex:
  lda Mode
  asl
  asl
  clc
  adc CurPage
  sec
  sbc #$8C
  sta Value2
  asl
  adc Value2                    ; * 3
  asl                           ; * 6
  tax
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
  .byte $0D, $0A, "CART-READS STEP 2: OPEN BUS, PAGES 8C-8F", $0D, $0A, $00

SavedZp:    .res ZP_COUNT
Mode:       .res 1
CurPage:    .res 1
Rep:        .res 1
Value:      .res 1
Value2:     .res 1
OtherN:     .res 1
Tally:      .res 48
Others:     .res MAXOTHER * 4
