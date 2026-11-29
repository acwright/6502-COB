; The Flash Cart read tests, step 1 (2026-11-09): `(zp),y` reads of the ACE's own ROM, with no cart fitted.
;
; Run from BASIC on BIOS 2.x (`node run.mjs romreads`). Each pass reads every byte of
; pages $C0-$FF twice in a row with exactly ReadTwice's loop (lda (PTR),y then
; cmp (PTR),y, the pointer at $3B/$3C with its low byte $00), so the cycle before
; each data read is the pointer's high byte, read from zero page.
;
; For each mismatch it keeps a record: page, Y, the lda's value, a third read,
; and the byte at the same address with A13 flipped (what H1 predicts the bad
; read returns). Everything goes out through SerialChrout:
;
;   P nnnn eeee            every 128 passes: passes done, mismatches so far
;   C pp nnnn              at the end: mismatches on page pp
;   R pp yy ff tt xx       at the end: page, Y, first read, third read, A13-flipped byte
;   T eeee                 total mismatches (at most 400 records are kept)
;   !                      done; back to BASIC

.setcpu "65C02"
.include "machine.inc"

.ifdef CONSOLE                  ; --asm-define CONSOLE=1: print through Chrout, to the screen
Out         := $A000
.else
Out         := SerialChrout
.endif

PTR         = $3B               ; pointer, as ReadTwice: low byte $3B, high byte $3C
PTR2        = $3D               ; the same address with A13 flipped
RECPTR      = $3F               ; next free record
ZP_FIRST    = $3A               ; zero page saved and restored: $3A-$40
ZP_COUNT    = 7

.ifndef PASSES
PASSES      = $0800             ; 2048 passes, about 10 minutes
.endif
.ifndef FIRST_PAGE
FIRST_PAGE  = $C0               ; a test build may start lower, e.g. $94 (the VIA's timers)
.endif
NCOUNT      = (256 - FIRST_PAGE) * 2
MAXREC      = 400
RECSIZE     = 5

.segment "CODE"
  BasicStub

Start:
  ldx #ZP_COUNT - 1
@Save:
  lda ZP_FIRST,x
  sta SavedZp,x
  dex
  bpl @Save

  ldx #0
@Clear:
  stz Counts,x
  inx
  cpx #NCOUNT
  bne @Clear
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

  ldx #<(Banner - Strings)
  jsr PrintStr

NewPass:
  lda #FIRST_PAGE
  sta CurPage
NewPage:
  stz PTR
  lda CurPage
  sta PTR+1
  ldy #0
Scan:
  lda (PTR),y
.ifdef FAKE                     ; test builds only: corrupt the first read at Y = FAKE
  cpy #FAKE
  bne @Real
  eor #$01
@Real:
.endif
  cmp (PTR),y
  bne Mismatch
Next:
  iny
  bne Scan
  inc CurPage
  bne NewPage                   ; $FF wraps to $00: the pass is done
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
  lda CurPage                   ; Counts + (page - $C0) * 2
  sec
  sbc #FIRST_PAGE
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
  lda RecN+1                    ; room for another record?
  cmp #>MAXREC
  bcc @Keep
  bne Next
  lda RecN
  cmp #<MAXREC
  bcs Next
@Keep:
  phy
  tya
  ldy #1
  sta (RECPTR),y
  dey
  lda CurPage
  sta (RECPTR),y
  ldy #2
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
  bne Next
  inc RecN+1
  bra Next

EndPass:
  inc Pass
  bne @NoPassHi
  inc Pass+1
@NoPassHi:
  lda Pass
  and #$7F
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
.ifdef CFSAVE
  jsr SaveDump
.endif
  ldx #0                        ; per-page counts, the non-zero ones
@Page:
  lda Counts,x
  ora Counts+1,x
  beq @Skip
  lda #'C'
  jsr Out
  jsr Space
  txa
  lsr
  clc
  adc #FIRST_PAGE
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
  cpx #NCOUNT
  bne @Page

  lda #<RecBuf                  ; the records
  sta RECPTR
  lda #>RecBuf
  sta RECPTR+1
@Rec:
  lda RecN
  ora RecN+1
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
  lda RecN
  bne @NoBorrow
  dec RecN+1
@NoBorrow:
  dec RecN
  bra @Rec
@RecDone:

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

Strings:
Banner:
  .byte $0D, $0A, "CART-READS STEP 1: ROM (ZP),Y READ-TWICE, PAGES C0-FF", $0D, $0A, $00


.ifdef CFSAVE
; --asm-define CFSAVE=1: before the report, save this program's memory from $0801 to
; DumpEnd (counters, tables and records) to the current CF disk as RRDUMP.BIN, through
; BIOS 2.x's FsSaveFileAddr ($A081). The Mac decodes it by symbol (dumpdecode.mjs).
; Prints SAVED or SAVE FAILED.
STR_PTR_ZP   = $02
FS_IO_ADDR_V = $037F
FS_SIZE_V    = $034A
SaveDump:
  lda STR_PTR_ZP
  pha
  lda STR_PTR_ZP+1
  pha
  lda #<DumpName
  sta STR_PTR_ZP
  lda #>DumpName
  sta STR_PTR_ZP+1
  lda #<$0801
  sta FS_IO_ADDR_V
  lda #>$0801
  sta FS_IO_ADDR_V+1
  lda #<(DumpEnd - $0801)
  sta FS_SIZE_V
  lda #>(DumpEnd - $0801)
  sta FS_SIZE_V+1
  jsr $A081
  pla
  sta STR_PTR_ZP+1
  pla
  sta STR_PTR_ZP
  ldx #0
  bcc @Ok
@Fail:
  lda SaveFailMsg,x
  beq @Done
  jsr Out
  inx
  bra @Fail
@Ok:
  lda SavedMsg,x
  beq @Done
  jsr Out
  inx
  bra @Ok
@Done:
  rts
SavedMsg:    .byte "SAVED", $0D, $0A, $00
SaveFailMsg: .byte "SAVE FAILED", $0D, $0A, $00
.endif

.ifdef CFSAVE
DumpName:   .byte "RRDUMP.BIN", 0
.endif

SavedZp:    .res ZP_COUNT
CurPage:    .res 1
First:      .res 1
Third:      .res 1
Flip:       .res 1
Pass:       .res 2
Total:      .res 2
RecN:       .res 2
Counts:     .res NCOUNT
RecBuf:     .res MAXREC * RECSIZE
DumpEnd:
