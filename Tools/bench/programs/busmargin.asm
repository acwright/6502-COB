; The margin map (2026-11-10). Which data line gives way after which byte on the bus?
;
; At 2 MHz the ACE and the KIM misread the pointer's high byte in `lda (zp),y`: one
; line that should stay low while others rise from the byte before is latched high.
; `romreads` only ever had $00 before it. This sweeps both bytes of the pointer:
;
;   low byte P   $00-$FF        (the byte on the bus just before the high byte)
;   high byte H  $40-$7F (RAM)  each filled with its own page number, so a misread H
;                               returns the page it really read: the bad byte itself
;                $C0-$FF (ROM)  as romreads, decoded on the Mac from the BIOS image
;
; For each (P, H) it does REPS read pairs, `lda (PTR),y` then `cmp (PTR),y`, with Y = 0
; (no page crossing, which on the 65C02 would add a cycle). The pointer is at $3B/$3C,
; as ReadTwice and romreads had it. Run from BASIC: `node run.mjs busmargin --label ...`.
;
;   P pppp eeee         every 16 passes: passes done, mismatches so far
;   H hh nnnn           at the end, for each H with mismatches
;   L pp nnnn           at the end, for each P with mismatches
;   R pp hh ff tt       at the end: P, H, first read, a third read (at most 600 kept)
;   T eeee              total mismatches
;   !                   done; back to BASIC
;
; RAM $4000-$7FFF is overwritten (BASIC's free memory; RUN clears it anyway).
; --asm-define FAKE=1 for the emulator check: the first read at P = $00, H = $5F has
; D5 set, as the ACE's fault would, so every pass records one mismatch reading $7F.

.setcpu "65C02"
.include "machine.inc"

.ifdef CONSOLE                  ; --asm-define CONSOLE=1: print through Chrout, to the screen
Out         := $A000
.else
Out         := SerialChrout
.endif

PTR         = $3B               ; the pointer: low byte $3B, high byte $3C
RECPTR      = $3D               ; next free record
FILLPTR     = $3F
ZP_FIRST    = $3B               ; zero page saved and restored: $3B-$40
ZP_COUNT    = 6

.ifndef PASSES
PASSES      = $0100             ; 256 passes: about 67 million reads
.endif
.ifndef REPS
REPS        = 4                 ; read pairs per (P, H)
.endif
RAM_FIRST   = $40
RAM_LAST    = $7F
ROM_FIRST   = $C0
NPAGES      = (RAM_LAST - RAM_FIRST + 1) + (256 - ROM_FIRST)
MAXREC      = 600
RECSIZE     = 4
RECBUF      = $2000

.segment "CODE"
  BasicStub

Start:
  ldx #ZP_COUNT - 1
@Save:
  lda ZP_FIRST,x
  sta SavedZp,x
  dex
  bpl @Save

  jsr FillRam
  jsr Clear

  ldx #0
@Banner:
  lda Banner,x
  beq NewPass
  jsr Out
  inx
  bra @Banner

NewPass:
  stz PageIdx
NewPage:
  ldx PageIdx
  lda Pages,x
  sta PTR+1
  stz PTR                       ; P runs $00-$FF
NewLow:
  lda #REPS
  sta Rep
  ldy #0
Pair:
  lda (PTR),y
.ifdef FAKE
  jsr Fake
.endif
  cmp (PTR),y
  bne Mismatch
NextPair:
  dec Rep
  bne Pair
  inc PTR
  bne NewLow
  inc PageIdx
  lda PageIdx
  cmp #NPAGES
  bne NewPage

  inc Pass
  bne @NoHi
  inc Pass+1
@NoHi:
  lda Pass
  and #$0F
  bne @NoReport
  jsr Progress
@NoReport:
  lda Pass
  cmp #<PASSES
  bne NewPass
  lda Pass+1
  cmp #>PASSES
  bne NewPass
  jmp Report

Mismatch:
  sta First
  lda (PTR),y
  sta Third
  lda PageIdx                   ; PageCounts[PageIdx] += 1
  asl
  tax
  inc PageCounts,x
  bne @PageDone
  inc PageCounts+1,x
@PageDone:
  lda PTR                       ; LowCounts[P] += 1 (two tables: low and high bytes)
  tax
  inc LowCountsL,x
  bne @LowDone
  inc LowCountsH,x
@LowDone:
  inc Total
  bne @TotalDone
  inc Total+1
@TotalDone:
  lda RecN+1                    ; room for another record?
  cmp #>MAXREC
  bcc @Keep
  bne @Done
  lda RecN
  cmp #<MAXREC
  bcs @Done
@Keep:
  lda PTR
  sta (RECPTR)
  ldy #1
  lda PTR+1
  sta (RECPTR),y
  iny
  lda First
  sta (RECPTR),y
  iny
  lda Third
  sta (RECPTR),y
  ldy #0
  clc
  lda RECPTR
  adc #RECSIZE
  sta RECPTR
  bcc @NoRecHi
  inc RECPTR+1
@NoRecHi:
  inc RecN
  bne @Done
  inc RecN+1
@Done:
  ldy #0
  jmp NextPair

.ifdef FAKE
; The emulator check: at P = $00, H = $5F, set D5 in the first read of each (P, H).
Fake:
  pha
  lda PTR
  bne @Real
  lda PTR+1
  cmp #$5F
  bne @Real
  lda Rep
  cmp #REPS
  bne @Real
  pla
  ora #$20
  rts
@Real:
  pla
  rts
.endif

; Every byte of pages $40-$7F holds its own page number.
FillRam:
  stz FILLPTR
  lda #RAM_FIRST
  sta FILLPTR+1
@Page:
  lda FILLPTR+1
  ldy #0
@Byte:
  sta (FILLPTR),y
  iny
  bne @Byte
  inc FILLPTR+1
  lda FILLPTR+1
  cmp #RAM_LAST + 1
  bne @Page
  rts

Clear:
  ldx #0
@Low:
  stz LowCountsL,x
  stz LowCountsH,x
  inx
  bne @Low
  ldx #NPAGES * 2 - 1
@Pages:
  stz PageCounts,x
  dex
  bpl @Pages
  stz Pass
  stz Pass+1
  stz Total
  stz Total+1
  stz RecN
  stz RecN+1
  lda #<RECBUF
  sta RECPTR
  lda #>RECBUF
  sta RECPTR+1
  rts

Progress:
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
  jmp NewLine

Report:
.ifdef CFSAVE
  jsr SaveDump
.endif
  ldx #0                        ; H lines: pages with mismatches
@Page:
  txa
  asl
  tay
  lda PageCounts,y
  ora PageCounts+1,y
  beq @NextPage
  lda #'H'
  jsr Out
  jsr Space
  lda Pages,x
  jsr PrintHex
  jsr Space
  lda PageCounts+1,y
  jsr PrintHex
  lda PageCounts,y
  jsr PrintHex
  jsr NewLine
@NextPage:
  inx
  cpx #NPAGES
  bne @Page

  ldx #0                        ; L lines: low bytes with mismatches
@Low:
  lda LowCountsL,x
  ora LowCountsH,x
  beq @NextLow
  lda #'L'
  jsr Out
  jsr Space
  txa
  jsr PrintHex
  jsr Space
  lda LowCountsH,x
  jsr PrintHex
  lda LowCountsL,x
  jsr PrintHex
  jsr NewLine
@NextLow:
  inx
  bne @Low

  lda #<RECBUF                  ; R lines
  sta RECPTR
  lda #>RECBUF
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

Banner:
  .byte $0D, $0A, "STABILITY BUSMARGIN: (ZP),Y POINTER SWEEP, P $00-$FF, H $40-$7F $C0-$FF", $0D, $0A, $00

Pages:
  .repeat RAM_LAST - RAM_FIRST + 1, I
  .byte RAM_FIRST + I
  .endrepeat
  .repeat 256 - ROM_FIRST, I
  .byte ROM_FIRST + I
  .endrepeat


.ifdef CFSAVE
; --asm-define CFSAVE=1: before the report, save this program's memory from $0801 to
; DumpEnd (counters, tables and records) to the current CF disk as BMDUMP.BIN, through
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
DumpName:   .byte "BMDUMP.BIN", 0
DumpEnd     = RECBUF + MAXREC * RECSIZE
.endif

SavedZp:    .res ZP_COUNT
Pass:       .res 2
Total:      .res 2
RecN:       .res 2
PageIdx:    .res 1
Rep:        .res 1
First:      .res 1
Third:      .res 1
PageCounts: .res NPAGES * 2
LowCountsL: .res 256
LowCountsH: .res 256

.assert * < RECBUF, error, "the program must end below RECBUF"
