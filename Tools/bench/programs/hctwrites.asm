; The 2 MHz work's last check (2026-11-11): do the parts that U14's WB strobes, other than the main
; RAM, still take writes with a 74HCT00 in U14? Its WB ends a few ns later after PHI2
; falls, which leaves a part less data hold after its write ends. The hour's soak
; (ramwrites) covered the main RAM only. This covers the other two that store data:
;
;   RTC  the DS1511Y's 256 bytes of NVRAM, through RTC_RAM_ADDR/RTC_RAM_DATA, with burst
;        mode off. Saved first and put back after: the BIOS keeps its settings there.
;        Six patterns ($00, $FF, $55, $AA, the address, its complement), all 256 bytes
;        written and only then read back, RREPS times. Interrupts off throughout.
;   CF   64 sectors from LBA $2000 (disk bank 4), written through the BIOS's
;        StWriteSector and only then read back with StReadSector, with four patterns
;        (byte = ((offset EOR K) + sector) EOR $80 on the second page, K = $00, $FF, $55,
;        $AA), CREPS times. Not saved or restored: the owner said the card's contents
;        don't matter (2026-11-11).
;
; The banked RAM is covered by AC6502-ACE Tests/check-ram.mjs, run separately.
;
; Output: HW hh; RTC lines; R kk aa ee gg records (kind, address, expected, read);
; K kk rr eeee cc per CF round (kind, rep, running mismatches, command errors);
; S ss p yy ee gg records (sector, page, offset, expected, read); T rrrr cccc mm; !

.setcpu "65C02"
.include "machine.inc"

HW_PRESENT      := $030D
HW_RTC          = %00000100
HW_CF           = %00001000
RTC_CTRL_B      := $880F
RTC_BME         = %00100000
RTC_RAM_ADDR    := $8810
RTC_RAM_DATA    := $8813
CF_BUF_PTR      := $24
CF_LBA          := $26
CF_DISK         := $030F
StReadSector    := $A06C
StWriteSector   := $A06F

StrPtr          = $E0
WBUF            = $3000
RBUF            = $3200
SAVE            = $3400
MAXREC          = 16

.ifndef RREPS
RREPS           = 32
.endif
.ifndef CREPS
CREPS           = 4
.endif
NSEC            = 64
LBA1            = $20           ; LBA $2000 + sector

.segment "CODE"
  BasicStub

Start:
  ldx #0
@Banner:
  lda Banner,x
  beq @Go
  jsr SerialChrout
  inx
  bra @Banner
@Go:
  stz RtcErr
  stz RtcErr+1
  stz CfErr
  stz CfErr+1
  stz CmdErr
  stz RecN
  stz RestoreErr
  lda #'H'
  jsr SerialChrout
  lda #'W'
  jsr SerialChrout
  jsr Space
  lda HW_PRESENT
  jsr PrintHex
  jsr NewLine

; ---- RTC NVRAM ----------------------------------------------------------------
  lda HW_PRESENT
  and #HW_RTC
  bne RtcTest
  ldx #<NoRtc
  ldy #>NoRtc
  jsr PrintStr
  jmp CfStart

RtcTest:
  sei
  lda RTC_CTRL_B
  sta SavedB
  and #<~RTC_BME
  sta RTC_CTRL_B
  ldx #0
@Save:
  stx RTC_RAM_ADDR
  lda RTC_RAM_DATA
  sta SAVE,x
  inx
  bne @Save
  stz Rep
@Rep:
  stz Kind
@Kind:
  ldx #0
@Write:
  jsr RtcPat
  stx RTC_RAM_ADDR
  sta RTC_RAM_DATA
  inx
  bne @Write
  ldx #0
@Read:
  stx RTC_RAM_ADDR
  lda RTC_RAM_DATA
  sta Got
  jsr RtcPat
  cmp Got
  beq @Ok
  jsr RtcBad
@Ok:
  inx
  bne @Read
  inc Kind
  lda Kind
  cmp #6
  bne @Kind
  inc Rep
  lda Rep
  cmp #RREPS
  bne @Rep
  ldx #0
@Restore:
  lda SAVE,x
  stx RTC_RAM_ADDR
  sta RTC_RAM_DATA
  inx
  bne @Restore
  ldx #0                        ; check the restore too
@Check:
  stx RTC_RAM_ADDR
  lda RTC_RAM_DATA
  cmp SAVE,x
  beq @Same
  inc RestoreErr
@Same:
  inx
  bne @Check
  lda SavedB
  sta RTC_CTRL_B
  cli
  ; report
  ldx #<RtcMsg
  ldy #>RtcMsg
  jsr PrintStr
  lda RtcErr+1
  jsr PrintHex
  lda RtcErr
  jsr PrintHex
  jsr Space
  lda RestoreErr
  jsr PrintHex
  jsr NewLine
  ldx #0
@Recs:
  cpx RecN
  beq CfStart
  lda #'R'
  jsr SerialChrout
  ldy #4
@Field:
  jsr Space
  lda RtcRec,x
  jsr PrintHex
  inx
  dey
  bne @Field
  jsr NewLine
  bra @Recs

; A = the pattern for address X and kind Kind; keeps X.
RtcPat:
  ldy Kind
  cpy #4
  bcs @Addr
  lda KTab,y
  rts
@Addr:
  txa
  cpy #5
  bne @Done
  eor #$FF
@Done:
  rts

; A = expected, Got = read, X = address. Keeps X. RecN counts bytes, 4 per record.
RtcBad:
  inc RtcErr
  bne @Rec
  inc RtcErr+1
@Rec:
  ldy RecN
  cpy #MAXREC * 4
  bcs @Out
  pha
  lda Kind
  sta RtcRec,y
  txa
  sta RtcRec+1,y
  pla
  sta RtcRec+2,y
  lda Got
  sta RtcRec+3,y
  tya
  clc
  adc #4
  sta RecN
@Out:
  rts

; ---- CompactFlash ---------------------------------------------------------------
CfStart:
  lda HW_PRESENT
  and #HW_CF
  bne CfTest
  ldx #<NoCf
  ldy #>NoCf
  jsr PrintStr
  jmp Finish

CfTest:
  stz CfRecN
  lda CF_DISK
  sta SavedDisk
  stz CF_DISK
  stz Rep
@Rep:
  stz Kind
@Kind:
  ldy Kind
  lda KTab,y
  sta Kval
  stz SecNo
@Write:
  jsr FillBuf
  jsr SetLba
  lda #<WBUF
  sta CF_BUF_PTR
  lda #>WBUF
  sta CF_BUF_PTR+1
  jsr StWriteSector
  bcc @Wok
  inc CmdErr
@Wok:
  inc SecNo
  lda SecNo
  cmp #NSEC
  bne @Write
  stz SecNo
@Read:
  jsr SetLba
  lda #<RBUF
  sta CF_BUF_PTR
  lda #>RBUF
  sta CF_BUF_PTR+1
  jsr StReadSector
  bcc @Rok
  inc CmdErr
  bra @Next
@Rok:
  jsr Compare
@Next:
  inc SecNo
  lda SecNo
  cmp #NSEC
  bne @Read
  ; progress: K kk rr eeee cc
  lda #'K'
  jsr SerialChrout
  jsr Space
  lda Kind
  jsr PrintHex
  jsr Space
  lda Rep
  jsr PrintHex
  jsr Space
  lda CfErr+1
  jsr PrintHex
  lda CfErr
  jsr PrintHex
  jsr Space
  lda CmdErr
  jsr PrintHex
  jsr NewLine
  inc Kind
  lda Kind
  cmp #4
  beq @NextRep
  jmp @Kind
@NextRep:
  inc Rep
  lda Rep
  cmp #CREPS
  beq @Done
  jmp @Rep
@Done:
  lda SavedDisk
  sta CF_DISK

Finish:
  lda #'T'
  jsr SerialChrout
  jsr Space
  lda RtcErr+1
  jsr PrintHex
  lda RtcErr
  jsr PrintHex
  jsr Space
  lda CfErr+1
  jsr PrintHex
  lda CfErr
  jsr PrintHex
  jsr Space
  lda CmdErr
  jsr PrintHex
  jsr NewLine
  lda #DONE_MARK
  jsr SerialChrout
  jsr NewLine
  rts

SetLba:
  lda SecNo
  sta CF_LBA
  lda #LBA1
  sta CF_LBA+1
  stz CF_LBA+2
  stz CF_LBA+3
  rts

; WBUF = the pattern for SecNo and Kval.
FillBuf:
  ldy #0
@Fill:
  tya
  eor Kval
  clc
  adc SecNo
  sta WBUF,y
  eor #$80
  sta WBUF+256,y
  iny
  bne @Fill
  rts

; Compare RBUF with the pattern for SecNo and Kval.
Compare:
  ldy #0
@Cmp:
  tya
  eor Kval
  clc
  adc SecNo
  sta Exp
  cmp RBUF,y
  beq @Ok0
  lda RBUF,y
  ldx #0
  jsr CfBad
@Ok0:
  lda Exp
  eor #$80
  sta Exp
  cmp RBUF+256,y
  beq @Ok1
  lda RBUF+256,y
  ldx #1
  jsr CfBad
@Ok1:
  iny
  bne @Cmp
  rts

; A = read, Exp = expected, X = page, Y = offset. Keeps Y. Prints up to MAXREC records.
CfBad:
  sta Got
  inc CfErr
  bne @Rec
  inc CfErr+1
@Rec:
  lda CfRecN
  cmp #MAXREC
  bcs @Out
  inc CfRecN
  phy
  phx
  lda #'S'
  jsr SerialChrout
  jsr Space
  lda SecNo
  jsr PrintHex
  jsr Space
  pla
  jsr PrintHex
  jsr Space
  ply
  phy
  tya
  jsr PrintHex
  jsr Space
  lda Exp
  jsr PrintHex
  jsr Space
  lda Got
  jsr PrintHex
  jsr NewLine
  ply
@Out:
  rts

; ---- printing -------------------------------------------------------------------
PrintStr:                       ; X/Y = the string's address
  stx StrPtr
  sty StrPtr+1
  ldy #0
@Next:
  lda (StrPtr),y
  beq @Done
  jsr SerialChrout
  iny
  bra @Next
@Done:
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

KTab:       .byte $00, $FF, $55, $AA

Banner:     .byte $0D, $0A, "HCTWRITES: RTC NVRAM AND CF WRITES, U14 = 74HCT00", $0D, $0A, $00
RtcMsg:     .byte "RTC ERRORS, RESTORE ERRORS: ", $00
NoRtc:      .byte "RTC ABSENT", $0D, $0A, $00
NoCf:       .byte "CF ABSENT", $0D, $0A, $00

Rep:        .res 1
Kind:       .res 1
Kval:       .res 1
SecNo:        .res 1
Exp:        .res 1
Got:        .res 1
SavedB:     .res 1
SavedDisk:  .res 1
RestoreErr: .res 1
RecN:       .res 1
CfRecN:     .res 1
CmdErr:     .res 1
RtcErr:     .res 2
CfErr:      .res 2
RtcRec:     .res MAXREC * 4

.assert * < WBUF, error, "the program must end below WBUF"
