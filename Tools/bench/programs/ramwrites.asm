; RAM write-and-verify (2026-11-10), for the U14 change (a 74HCT00 lets `WB` end later
; after PHI2 falls, so a write could end after the CPU has moved on).
;
; Run from BASIC on BIOS 2.x (`node run.mjs ramwrites`). Each pass writes six patterns
; over RAM $1000-$7FFF in turn, each over the whole region and then read back:
;   0 $00   1 $FF   2 $55   3 $AA   4 page EOR offset   5 (page EOR offset) EOR $FF
; Every write is `sta (PTR),y`, and every read-back is `lda (PTR),y`, then a second read
; when the first is wrong: if the second read is right, the byte was stored correctly and
; the read was at fault; if it is wrong too, the byte was stored wrong.
;
; After every pattern it also sums its own code: every write is followed by an opcode
; fetch from this program, in RAM, so a write enable that ends late would corrupt the
; code here, not the region.
;
;   P nnnn eeee kkkk       every 8 passes: passes done, mismatches so far, code-sum failures
;   C pp nnnn              at the end: mismatches with pattern pp (00-05)
;   R hh ll pp ee ff ss    at the end: address, pattern, expected, first read, second read
;   K kkkk                 code-sum failures
;   T eeee                 total mismatches (at most 100 records are kept)
;   !                      done; back to BASIC
;
; Build with --asm-define FAKE=1 for the emulator check: pattern 2's first read at $5A5A
; has D5 set (a read fault), and pattern 3 stores $AA EOR $04 at $3333 (a stored fault).

.setcpu "65C02"
.include "machine.inc"

Out         := SerialChrout

PTR         = $3B               ; pointer into the region
YM          = $3D               ; the pattern: offset mask ...
PK          = $3E               ; ... and (page AND page mask) EOR constant, for this page
EXP         = $3F               ; the expected byte
RECPTR      = $40               ; next free record
ZP_FIRST    = $3A               ; zero page saved and restored: $3A-$41
ZP_COUNT    = 8

.ifndef PASSES
PASSES      = $0040             ; 64 passes, about 4 minutes at 2 MHz
.endif
FIRST_PAGE  = $10
LAST_PAGE   = $7F
NPAT        = 6
MAXREC      = 100
RECSIZE     = 6

.segment "CODE"
  BasicStub

CodeStart:
Start:
  ldx #ZP_COUNT - 1
@Save:
  lda ZP_FIRST,x
  sta SavedZp,x
  dex
  bpl @Save

  ldx #NPAT * 2 - 1
@Clear:
  stz Counts,x
  dex
  bpl @Clear
  stz Pass
  stz Pass+1
  stz Total
  stz Total+1
  stz Kfail
  stz Kfail+1
  stz RecN
  lda #<RecBuf
  sta RECPTR
  lda #>RecBuf
  sta RECPTR+1

  jsr CodeSum
  sta Sum0
  stx Sum0+1

  ldx #<(Banner - Strings)
  jsr PrintStr

NewPass:
  stz Pat
NewPattern:
  ldx Pat
  lda PatYm,x
  sta YM

  ; Write the region.
  lda #FIRST_PAGE
  sta CurPage
  stz PTR
@WPage:
  lda CurPage
  sta PTR+1
  ldx Pat
  and PatPm,x
  eor PatK,x
  sta PK
  ldy #0
@WByte:
  tya
  and YM
  eor PK
.ifdef FAKE
  jsr FakeStore
.endif
  sta (PTR),y
  iny
  bne @WByte
  inc CurPage
  lda CurPage
  cmp #LAST_PAGE + 1
  bne @WPage

  ; Read it back.
  lda #FIRST_PAGE
  sta CurPage
RPage:
  lda CurPage
  sta PTR+1
  ldx Pat
  and PatPm,x
  eor PatK,x
  sta PK
  ldy #0
RByte:
  tya
  and YM
  eor PK
  sta EXP
  lda (PTR),y
.ifdef FAKE
  jsr FakeRead
.endif
  cmp EXP
  bne Mismatch
NextByte:
  iny
  bne RByte
  inc CurPage
  lda CurPage
  cmp #LAST_PAGE + 1
  bne RPage

  ; The code sum.
  jsr CodeSum
  cmp Sum0
  bne @Kbad
  cpx Sum0+1
  beq @Kok
@Kbad:
  inc Kfail
  bne @Kok
  inc Kfail+1
@Kok:
  inc Pat
  lda Pat
  cmp #NPAT
  beq EndPass
  jmp NewPattern

Mismatch:
  sta First
  lda (PTR),y
  sta Second
  lda Pat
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
  lda RecN
  cmp #MAXREC
  bcs NextByte
  phy
  tya
  ldy #1
  sta (RECPTR),y
  dey
  lda CurPage
  sta (RECPTR),y
  ldy #2
  lda Pat
  sta (RECPTR),y
  iny
  lda EXP
  sta (RECPTR),y
  iny
  lda First
  sta (RECPTR),y
  iny
  lda Second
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
  jmp NextByte

EndPass:
  inc Pass
  bne @NoPassHi
  inc Pass+1
@NoPassHi:
  lda Pass
  and #$07
  bne @NoProgress
  lda #'P'
  jsr Out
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
  jsr Space
  lda Kfail+1
  jsr PrintHex
  lda Kfail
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
  ldx #0                        ; per-pattern counts, the non-zero ones
@Pat:
  lda Counts,x
  ora Counts+1,x
  beq @Skip
  lda #'C'
  jsr Out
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
@Skip:
  inx
  inx
  cpx #NPAT * 2
  bne @Pat

  lda #<RecBuf                  ; the records
  sta RECPTR
  lda #>RecBuf
  sta RECPTR+1
@Rec:
  lda RecN
  beq @RecDone
  lda #'R'
  jsr Out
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
  dec RecN
  bra @Rec
@RecDone:

  lda #'K'
  jsr Out
  jsr Space
  lda Kfail+1
  jsr PrintHex
  lda Kfail
  jsr PrintHex
  jsr NewLine
  lda #'T'
  jsr Out
  jsr Space
  lda Total+1
  jsr PrintHex
  lda Total
  jsr PrintHex
  jsr NewLine
  lda #DONE_MARK
  jsr Out
  jsr NewLine

  ldx #ZP_COUNT - 1
@Restore:
  lda SavedZp,x
  sta ZP_FIRST,x
  dex
  bpl @Restore
  rts

; The 16-bit sum of the bytes CodeStart to CodeEnd - 1: low byte in A, high in X.
; Uses PTR; keeps nothing else.
CodeSum:
  lda #<CodeStart
  sta PTR
  lda #>CodeStart
  sta PTR+1
  stz SumLo
  stz SumHi
  ldy #0
@Byte:
  lda (PTR),y
  clc
  adc SumLo
  sta SumLo
  bcc @NoCarry
  inc SumHi
@NoCarry:
  inc PTR
  bne @NoPtrHi
  inc PTR+1
@NoPtrHi:
  lda PTR
  cmp #<CodeEnd
  bne @Byte
  lda PTR+1
  cmp #>CodeEnd
  bne @Byte
  stz PTR                       ; the region loops expect PTR's low byte to be $00
  lda SumLo
  ldx SumHi
  rts

.ifdef FAKE
; Pattern 3 stores the wrong byte at $3333.
FakeStore:
  pha
  lda Pat
  cmp #3
  bne @Real
  lda CurPage
  cmp #$33
  bne @Real
  cpy #$33
  bne @Real
  pla
  eor #$04
  rts
@Real:
  pla
  rts

; Pattern 2's first read at $5A5A has D5 set; the second read is right.
FakeRead:
  php
  pha
  lda Pat
  cmp #2
  bne @Real
  lda CurPage
  cmp #$5A
  bne @Real
  cpy #$5A
  bne @Real
  pla
  eor #$20
  plp
  rts
@Real:
  pla
  plp
  rts
.endif

; --- Output, all through SerialChrout (keeps A, X and Y) ---

Space:
  lda #' '
  jmp Out

NewLine:
  lda #$0D
  jsr Out
  lda #$0A
  jmp Out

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
  jmp Out

; X = offset of a NUL-terminated string in Strings.
PrintStr:
  lda Strings,x
  beq @Done
  jsr Out
  inx
  bra PrintStr
@Done:
  rts

;                0    1    2    3    4    5
PatYm:  .byte  $00, $00, $00, $00, $FF, $FF
PatPm:  .byte  $00, $00, $00, $00, $FF, $FF
PatK:   .byte  $00, $FF, $55, $AA, $00, $FF

Strings:
Banner:
  .byte $0D, $0A, "STABILITY RAMWRITES: 6 PATTERNS, $1000-$7FFF", $0D, $0A, $00
CodeEnd:

SavedZp:    .res ZP_COUNT
CurPage:    .res 1
Pat:        .res 1
First:      .res 1
Second:     .res 1
SumLo:      .res 1
SumHi:      .res 1
Sum0:       .res 2
Pass:       .res 2
Total:      .res 2
Kfail:      .res 2
RecN:       .res 1
Counts:     .res NPAT * 2
RecBuf:     .res MAXREC * RECSIZE
VarsEnd:
.assert VarsEnd <= $1000, error, "ramwrites must end below the region it tests ($1000)"
