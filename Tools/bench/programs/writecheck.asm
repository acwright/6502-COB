; The write check (2026-11-22): does the one-wire fix (the RAM's /OE from inverted RWB, U14
; pin 6) corrupt a write to a part that takes its byte late? Sent by the loader cart; runs
; from RAM with interrupts off.
;
; The risk, from the paper analysis: with /OE no longer gated by PHI2, the RAM starts
; driving the bus 25-45 ns after PHI2 falls whenever the cycle after a write is a fetch
; from RAM, while the cart's bank register and flash /WE, the CF card, the PICOVDP and the
; bank latches may still be taking the written byte. What the RAM drives is the opcode at
; PC. So every write here goes through WF, which stores the byte and then executes, as the
; very next fetch, one of 252 opcodes (writecheck-tables.inc): the RAM drives every value
; the CPU can safely execute, against the byte being taken. The byte written is chosen by
; the pass's mode against that opcode:
;   mode 0  the opcode's complement: all eight bits fight
;   mode 1  the opcode with D4 and D5 flipped: the bits the read fault caught
;   mode 2  pseudo-random
; Commands that could erase flash (the erase sequences, the restore) and the CF commands are
; written with a "matched" follow: the next opcode is the byte itself, so nothing fights.
;
; Sections (each skipped if the BIOS didn't find the part, HW_PRESENT):
;   0 RAM      main RAM, $3F00-$3FFF, each byte read straight back
;   1 RAMBULK  main RAM, $6000-$7FFF, filled with sta (zp),y and then read back
;   2 VDP      the PICOVDP's VRAM at $2000-$2FFF through port B (the Kernal's console is on
;              port A, $0000-$0FFF), address commands included, then read back
;   3 CFREG    the CF card's sector count and LBA 0-2 registers, each read straight back
;   4 CFBUF    the CF card's sector buffer: WRITE BUFFER ($E8) 512 bytes, READ BUFFER ($E4)
;              back. Nothing reaches the card's flash
;   5 CFREAD   READ SECTOR of LBA 0-7, twice, compared (and summed for the host to compare
;              across runs). Read only
;   6 BANKREG  the cart's bank register, each write checked by four marker bytes of the bank
;   7 FLASHID  software ID entry and exit on U1 (commands matched) and U2 (all varied)
;   8 FLASHPGM pass 0 only: a scratch sector of U2 (bank $7E, $D000-$DFFF) saved, erased,
;              programmed with varied writes, verified, erased and restored with matched
;              writes, verified. Two erases a run
;   9 LATCH    the banked RAM's latches, each write checked by the bank's marker bytes
;  10 BANKED   the banked RAM's data, written and then read back
;  11 RTC      the DS1511Y's NVRAM: address and data writes; saved first and restored after
;  12 VIA      the 65C22's T1 latches, each read straight back; saved and restored
;  13 ACIA     three lines of text sent by direct writes to the R6551's data register; the
;              host checks them (X lines)
;  14 ROM      $A000-$BFFF summed each pass (R lines); the host checks it against the BIOS
;              image soak.mjs is given (default 2.2.0)
;
; Output: H hh (HW_PRESENT); per pass P pp tttttt (running total); E ss aaaa ee gg oo per
; mismatch (section, address, expected, read, the opcode that followed the write), at most
; MAXREC per section; N ss xx (a part refused a command: skipped); R ssss xx (ROM sum, xor); Q ssss (CF sectors' sum); X line;
; at the end S ss wwwwww eeee per section, K ss for a skipped one, F rrrr (flash restore
; errors), T tttttt, and the done mark.

.setcpu "65C02"
.include "machine.inc"

HW_PRESENT      := $030D
HW_RAM_L        = %00000001
HW_RAM_H        = %00000010
HW_RTC          = %00000100
HW_CF           = %00001000
HW_VIA          = %00100000
HW_VID          = %10000000

BANK            := $E000
ST_DATA         := $8C00
ST_SECT_CNT     := $8C02
ST_LBA_0        := $8C03
ST_LBA_3        := $8C06
ST_STATUS       := $8C07
ST_CMD          := $8C07
ST_BSY          = %10000000
ST_DRQ          = %00001000
ST_ERR          = %00000001
RAM_BANK_L      := $83FF
RAM_BANK_H      := $87FF
RTC_CTRL_B      := $880F
RTC_BME         = %00100000
RTC_RAM_ADDR    := $8810
RTC_RAM_DATA    := $8813
VIA_T1LL        := $9406
VIA_T1LH        := $9407
SC_DATA         := $9000
SC_TDRE         = %00010000

PTR             = $E0           ; general pointer
CNT             = $E2           ; 16-bit loop counter
I               = $E4
J               = $E5
PTR2            = $E6           ; a second pointer
FPTR            = $F0           ; the follow table's indirect pointer: $3E00
FZS             = $F2           ; the follow table's zero-page scratch byte
SCRATCH         = $3E00         ; what follow instructions read and write
RAMT            = $3F00         ; section 0's bytes
EXPBUF          = $3000         ; expected bytes, up to 1 KB
RTCSAVE         = $3400
SECSAVE         = $4000         ; the flash sector's original bytes; CFREAD's sectors
PGMBUF          = $5000         ; the bytes programmed into it
BULK            = $6000

SCR_BANK        = $7E           ; U2's bank $3E
SCR_ADDR        = $D000         ; its second 4 KB sector

NSEC            = 15
MAXREC          = 8
.ifndef PASSES
PASSES          = 6
.endif

.macro SetTgt addr
  lda #<(addr)
  sta StoreOp+1
  lda #>(addr)
  sta StoreOp+2
.endmacro

.macro Section n
  lda #n
  sta CurSec
.endmacro

.segment "CODE"
  BasicStub

Start:
  sei
  cld
  ldx #NSEC * 2 - 1
@Clr:
  stz Er,x
  dex
  bpl @Clr
  ldx #NSEC - 1
@Clr2:
  stz Wr0,x
  stz Wr1,x
  stz Wr2,x
  stz Recs,x
  stz Skip,x
  dex
  bpl @Clr2
  stz Total
  stz Total+1
  stz Total+2
  stz RestErr
  stz RestErr+1
  stz FIdx
  stz Matched
  lda #$A7
  sta Seed
  lda #$5C
  sta Seed+1
  lda #<SCRATCH
  sta FPTR
  lda #>SCRATCH
  sta FPTR+1
  ldx #<Banner
  ldy #>Banner
  jsr PrintStr
  lda #'H'
  jsr Out
  jsr Space
  lda HW_PRESENT
  jsr PrintHex
  jsr NewLine

  stz Pass
PassLoop:
  lda Pass
@Mod:
  cmp #3
  bcc @Got
  sbc #3
  bra @Mod
@Got:
  sta Mode
  jsr TestRom
  jsr TestRam
  jsr TestBulk
  jsr TestVdp
  jsr TestCfReg
  jsr TestCfBuf
  jsr TestCfRead
  jsr TestBankReg
  jsr TestFlashId
  lda Pass
  bne @NoPgm
  jsr TestFlashPgm
@NoPgm:
  jsr TestLatch
  jsr TestBanked
  jsr TestRtc
  jsr TestVia
  jsr TestAcia
  stz BANK
  lda #'P'
  jsr Out
  jsr Space
  lda Pass
  jsr PrintHex
  jsr Space
  jsr PrintTotal
  jsr NewLine
  inc Pass
  lda Pass
  cmp #PASSES
  beq Report
  jmp PassLoop

Report:
  stz CurSec
@CurSec:
  ldx CurSec
  lda Skip,x
  beq @Ran
  lda #'K'
  jsr Out
  jsr Space
  lda CurSec
  jsr PrintHex
  jsr NewLine
  bra @Next
@Ran:
  lda #'S'
  jsr Out
  jsr Space
  lda CurSec
  jsr PrintHex
  jsr Space
  ldx CurSec
  lda Wr2,x
  jsr PrintHex
  ldx CurSec
  lda Wr1,x
  jsr PrintHex
  ldx CurSec
  lda Wr0,x
  jsr PrintHex
  jsr Space
  lda CurSec
  asl
  tax
  lda Er+1,x
  jsr PrintHex
  lda CurSec
  asl
  tax
  lda Er,x
  jsr PrintHex
  jsr NewLine
@Next:
  inc CurSec
  lda CurSec
  cmp #NSEC
  bne @CurSec
  lda #'F'
  jsr Out
  jsr Space
  lda RestErr+1
  jsr PrintHex
  lda RestErr
  jsr PrintHex
  jsr NewLine
  lda #'T'
  jsr Out
  jsr Space
  jsr PrintTotal
  jsr NewLine
  stz BANK
  stz RAM_BANK_L
  stz RAM_BANK_H
  cli
  lda #DONE_MARK
  jsr Out
  jmp NewLine

; ---- The write ---------------------------------------------------------------------

; WF: store Val at the target in StoreOp, and fetch the follow table's entry FIdx as the
; very next instruction. Advances FIdx and counts the write for section CurSec. FOp is the
; opcode that followed. Uses A, X, Y.
WF:
  ldx CurSec
  inc Wr0,x
  bne @Counted
  inc Wr1,x
  bne @Counted
  inc Wr2,x
@Counted:
  ldx FIdx
  lda FTab0,x
  sta Follow
  sta FOp
  lda FTab1,x
  sta Follow+1
  lda FTab2,x
  sta Follow+2
  lda FPreT,x
  sta FPre
  inx
  cpx #NF
  bcc @Idx
  ldx #0
@Idx:
  stx FIdx
  tsx
  stx SavedS
  lda FPre
  beq @Go
  cmp #1
  bne @NotPlp
  php                           ; PLP pops this: I stays set
  bra @Go
@NotPlp:
  cmp #2
  bne @Rti
  lda #>(Next - 1)              ; RTS returns to Next
  pha
  lda #<(Next - 1)
  pha
  bra @Go
@Rti:
  lda #>Next                    ; RTI returns to Next with this P
  pha
  lda #<Next
  pha
  php
@Go:
  ldx #0
  ldy #0
  lda Val
.ifdef INJECT
  jsr Inject                    ; the self-test build: every 64th write goes out with D5 flipped
.endif
StoreOp:
  sta $FFFF
Follow:
  .byte $EA, $EA, $EA
Next:
  ldx SavedS
  txs
  cld
  rts

PtrNext:
  .word Next

.ifdef INJECT
; -D INJECT: a self-test that every section notices a corrupted write. Keeps X and Y.
Inject:
  sta InjTmp
  inc InjCnt
  lda InjCnt
  and #$3F
  bne @Keep
  lda InjTmp
  eor #$20
  rts
@Keep:
  lda InjTmp
  rts
InjTmp:     .res 1
InjCnt:     .res 1
.endif

; WFM: WF with the follow whose opcode is Val itself, so the RAM drives what the CPU drives.
; Falls back to the rotation for the four opcodes the table leaves out.
WFM:
  ldx Val
  lda FIdxOf,x
  cmp #$FF
  bne @Have
  jmp WF
@Have:
  ldx FIdx
  stx FSave
  sta FIdx
  jsr WF
  lda FSave
  sta FIdx
  rts

; WFS: WFM when Matched is set, else WF.
WFS:
  lda Matched
  bne WFM
  jmp WF

; A = the value for the next WF, by Mode, against the opcode that will follow it.
PickVal:
  ldx FIdx
  lda Mode
  beq @Comp
  cmp #1
  beq @D45
  jmp Rand
@Comp:
  lda FTab0,x
  eor #$FF
  rts
@D45:
  lda FTab0,x
  eor #$30
  rts

Rand:
  asl Seed
  rol Seed+1
  bcc @NoFb
  lda Seed
  eor #$39
  sta Seed
@NoFb:
  lda Seed
  eor Seed+1
  rts

; A = the byte read; Exp, Adr and FOp say the rest. Counts it, prints the first MAXREC.
Bad:
  sta Got
  lda CurSec
  asl
  tax
  inc Er,x
  bne @E
  inc Er+1,x
@E:
  inc Total
  bne @T
  inc Total+1
  bne @T
  inc Total+2
@T:
  ldx CurSec
  lda Recs,x
  cmp #MAXREC
  bcs @Out
  inc Recs,x
  lda #'E'
  jsr Out
  jsr Space
  lda CurSec
  jsr PrintHex
  jsr Space
  lda Adr+1
  jsr PrintHex
  lda Adr
  jsr PrintHex
  jsr Space
  lda Exp
  jsr PrintHex
  jsr Space
  lda Got
  jsr PrintHex
  jsr Space
  lda FOp
  jsr PrintHex
  jsr NewLine
@Out:
  rts

; Compare A with Exp; Bad if they differ. Keeps nothing.
Check:
  cmp Exp
  beq @Ok
  jmp Bad
@Ok:
  rts

SkipSec:
  ldx CurSec
  lda #1
  sta Skip,x
  rts

; ---- 14 ROM ------------------------------------------------------------------------

TestRom:
  Section 14
  stz Sum
  stz Sum+1
  stz Xor
  stz PTR
  lda #$A0
  sta PTR+1
  ldy #0
@Byte:
  lda (PTR),y
  tax
  eor Xor
  sta Xor
  txa
  clc
  adc Sum
  sta Sum
  bcc @NoC
  inc Sum+1
@NoC:
  iny
  bne @Byte
  inc PTR+1
  lda PTR+1
  cmp #$C0
  bne @Byte
  lda #'R'
  jsr Out
  jsr Space
  lda Sum+1
  jsr PrintHex
  lda Sum
  jsr PrintHex
  jsr Space
  lda Xor
  jsr PrintHex
  jmp NewLine

; ---- 0 RAM -------------------------------------------------------------------------

TestRam:
  Section 0
  lda #4
  sta J
@Round:
  stz I
@Byte:
  lda I
  sta StoreOp+1
  sta Adr
  lda #>RAMT
  sta StoreOp+2
  sta Adr+1
  jsr PickVal
  sta Val
  sta Exp
  jsr WF
  ldx I
  lda RAMT,x
  jsr Check
  inc I
  bne @Byte
  dec J
  bne @Round
  rts

; ---- 1 RAMBULK ---------------------------------------------------------------------

TestBulk:
  Section 1
  jsr Rand
  sta Key
  stz PTR
  lda #>BULK
  sta PTR+1
@WPage:
  ldy #0
@W:
  tya
  eor PTR+1
  eor Key
  sta (PTR),y
  iny
  bne @W
  ldx #1                        ; 256 writes
  jsr AddWrites
  inc PTR+1
  bpl @WPage                    ; to $7FFF
  lda #>BULK
  sta PTR+1
@RPage:
  ldy #0
@R:
  tya
  eor PTR+1
  eor Key
  cmp (PTR),y
  beq @Ok
  sta Exp
  sty Adr
  lda PTR+1
  sta Adr+1
  stz FOp
  lda (PTR),y
  phy
  jsr Bad
  ply
@Ok:
  iny
  bne @R
  inc PTR+1
  bpl @RPage
  rts

; Add X * 256 writes to section CurSec's count.
AddWrites:
  txa
  ldx CurSec
  clc
  adc Wr1,x
  sta Wr1,x
  bcc @Done
  inc Wr2,x
@Done:
  rts

; ---- 2 VDP -------------------------------------------------------------------------

TestVdp:
  Section 2
  lda HW_PRESENT
  and #HW_VID
  bne @Go
  jmp SkipSec
@Go:
  lda VC_DATA2                  ; any data access resets port B's command flip-flop
  stz J                         ; block 0-3: VRAM $2000, $2400, $2800, $2C00
@Block:
  SetTgt VC_REG2
  stz Val
  jsr WF                        ; address low byte
  lda J
  asl
  asl
  ora #$60                      ; %01aaaaaa, a = $20 + 4 * block: set for write
  sta Val
  jsr WF
  SetTgt VC_DATA2
  lda #<EXPBUF
  sta PTR
  lda #>EXPBUF
  sta PTR+1
  stz CNT
  lda #4
  sta CNT+1
@Write:
  jsr PickVal
  sta Val
  sta (PTR)
  jsr WF
  jsr IncPtr
  jsr DecCnt
  bne @Write
  SetTgt VC_REG2
  stz Val
  jsr WF
  lda J
  asl
  asl
  ora #$20                      ; %00aaaaaa: set for read
  sta Val
  jsr WF
  lda #<EXPBUF
  sta PTR
  lda #>EXPBUF
  sta PTR+1
  stz CNT
  lda #4
  sta CNT+1
@Read:
  lda (PTR)
  sta Exp
  jsr PtrToAdr
  lda VC_DATA2
  jsr Check
  jsr IncPtr
  jsr DecCnt
  bne @Read
  inc J
  lda J
  cmp #4
  beq @Done
  jmp @Block
@Done:
  rts

IncPtr:
  inc PTR
  bne @Done
  inc PTR+1
@Done:
  rts

; CNT -= 1; Z set at zero.
DecCnt:
  lda CNT
  bne @Lo
  dec CNT+1
@Lo:
  dec CNT
  lda CNT
  ora CNT+1
  rts

PtrToAdr:
  lda PTR
  sta Adr
  lda PTR+1
  sta Adr+1
  rts

; ---- 3 CFREG -----------------------------------------------------------------------

; Wait for the card to be not busy; carry set on a timeout (about 2.6 s at 1 MHz).
CfReady:
  stz CNT
  stz CNT+1
  lda #4
  sta Tmo
@Poll:
  lda ST_STATUS
  bpl @Ok
  dec CNT
  bne @Poll
  dec CNT+1
  bne @Poll
  dec Tmo
  bne @Poll
  sec
  rts
@Ok:
  clc
  rts

; Wait for DRQ after not busy; carry set on a timeout or an error, A = the status.
CfDrq:
  jsr CfReady
  bcs @Fail
  lda ST_STATUS
  and #ST_ERR
  bne @Err
  lda ST_STATUS
  and #ST_DRQ
  beq @Err
  clc
  rts
@Err:
  lda ST_STATUS
@Fail:
  sec
  rts

; A CF failure that isn't a data mismatch: E ss 8C07 00 <status> 00.
CfFail:
  pha
  lda #<ST_STATUS
  sta Adr
  lda #>ST_STATUS
  sta Adr+1
  stz Exp
  stz FOp
  pla
  jmp Bad

TestCfReg:
  Section 3
  lda HW_PRESENT
  and #HW_CF
  bne @Go
  jmp SkipSec
@Go:
  jsr CfReady
  bcc @Ready
  lda ST_STATUS
  jmp CfFail
@Ready:
  stz CNT
  lda #4
  sta CNT+1
@Byte:
  lda CNT
  and #3
  clc
  adc #<ST_SECT_CNT             ; $8C02-$8C05
  sta StoreOp+1
  sta Adr
  lda #>ST_SECT_CNT
  sta StoreOp+2
  sta Adr+1
  jsr PickVal
  sta Val
  sta Exp
  jsr WF
  lda Adr
  sta PTR
  lda Adr+1
  sta PTR+1
  lda (PTR)
  jsr Check
  jsr DecCnt
  bne @Byte
  rts

; ---- 4 CFBUF -----------------------------------------------------------------------

TestCfBuf:
  Section 4
  lda HW_PRESENT
  and #HW_CF
  bne @Go
  jmp SkipSec
@Go:
  jsr CfReady
  bcc @Ready
  lda ST_STATUS
  jmp CfFail
@Ready:
  lda #$E0
  sta ST_LBA_3
  lda #$E8                      ; WRITE BUFFER
  sta ST_CMD
  inx                           ; $E8: the RAM drives the command byte itself
  jsr CfDrq
  bcc @Drq
  pha                           ; refused: N 04 ss, and the section is skipped
  lda #'N'
  jsr Out
  jsr Space
  lda CurSec
  jsr PrintHex
  jsr Space
  pla
  jsr PrintHex
  jsr NewLine
  jsr CfReady
  jmp SkipSec
@Drq:
  SetTgt ST_DATA
  lda #<EXPBUF
  sta PTR
  lda #>EXPBUF
  sta PTR+1
  stz CNT
  lda #2
  sta CNT+1
@Write:
  jsr PickVal
  sta Val
  sta (PTR)
  jsr WF
  jsr IncPtr
  jsr DecCnt
  bne @Write
  jsr CfReady
  bcc @Written
  lda ST_STATUS
  jmp CfFail
@Written:
  lda ST_STATUS
  and #ST_ERR
  beq @NoErr
  lda ST_STATUS
  jmp CfFail
@NoErr:
  lda #$E4                      ; READ BUFFER
  sta ST_CMD
  cpx FZS                       ; $E4 $F2: matched again
  jsr CfDrq
  bcc @RDrq
  jmp CfFail
@RDrq:
  lda #<EXPBUF
  sta PTR
  lda #>EXPBUF
  sta PTR+1
  stz CNT
  lda #2
  sta CNT+1
@Read:
  lda (PTR)
  sta Exp
  jsr PtrToAdr
  lda ST_DATA
  jsr Check
  jsr IncPtr
  jsr DecCnt
  bne @Read
  jsr CfReady
  rts

; ---- 5 CFREAD ----------------------------------------------------------------------

TestCfRead:
  Section 5
  lda HW_PRESENT
  and #HW_CF
  bne @Go
  jmp SkipSec
@Go:
  stz J                         ; 0: read into SECSAVE; 1: compare with it
@Round:
  stz I                         ; LBA 0-7
@Sector:
  jsr CfReady
  bcc @Ready
  lda ST_STATUS
  jmp CfFail
@Ready:
  lda #1
  sta ST_SECT_CNT
  lda I
  sta ST_LBA_0
  stz ST_LBA_0 + 1
  stz ST_LBA_0 + 2
  lda #$E0
  sta ST_LBA_3
  lda #$20                      ; READ SECTOR
  sta ST_CMD
  jsr @Matched                  ; $20: matched
@Matched:
  pla
  pla
  jsr CfDrq
  bcc @Drq
  jmp CfFail
@Drq:
  lda I
  asl
  clc
  adc #>SECSAVE
  sta PTR+1
  stz PTR
  stz CNT
  lda #2
  sta CNT+1
@Byte:
  lda ST_DATA
  ldx J
  bne @Cmp
  sta (PTR)
  bra @Next
@Cmp:
  tax
  lda (PTR)
  sta Exp
  jsr PtrToAdr
  stz FOp
  txa
  jsr Check
@Next:
  jsr IncPtr
  jsr DecCnt
  bne @Byte
  inc I
  lda I
  cmp #8
  bne @Sector
  inc J
  lda J
  cmp #2
  bne @Round
  jsr CfReady
  stz Sum                       ; sum the 4 KB for the host
  stz Sum+1
  stz PTR
  lda #>SECSAVE
  sta PTR+1
  ldy #0
@Sum:
  lda (PTR),y
  clc
  adc Sum
  sta Sum
  bcc @NoC
  inc Sum+1
@NoC:
  iny
  bne @Sum
  inc PTR+1
  lda PTR+1
  cmp #>SECSAVE + $10
  bne @Sum
  lda #'Q'
  jsr Out
  jsr Space
  lda Sum+1
  jsr PrintHex
  lda Sum
  jsr PrintHex
  jmp NewLine

; ---- 6 BANKREG ---------------------------------------------------------------------

TestBankReg:
  Section 6
  SetTgt BANK
  lda #<BANK
  sta Adr
  lda #>BANK
  sta Adr+1
  stz CNT
  lda #8
  sta CNT+1
@Write:
  jsr PickVal
  sta Val
  jsr WF
  lda Val
  and #$7F
  tax
  stx I
  lda BankMark0,x
  sta Exp
  lda BANKMARK0_OFF
  jsr Check
  ldx I
  lda BankMark1,x
  sta Exp
  lda BANKMARK1_OFF
  jsr Check
  ldx I
  lda BankMark2,x
  sta Exp
  lda BANKMARK2_OFF
  jsr Check
  ldx I
  lda BankMark3,x
  sta Exp
  lda BANKMARK3_OFF
  jsr Check
  jsr DecCnt
  bne @Write
  stz BANK
  rts

; ---- The flash command sequences (the Flash Cart's specification in AC6502-VCS, §3) -----------------------------

; Write A to the bank register.
WrBank:
  sta Val
  SetTgt BANK
  jmp WFS

; Write A to the window address in Adr.
WrData:
  sta Val
  lda Adr
  sta StoreOp+1
  lda Adr+1
  sta StoreOp+2
  jmp WFS

; AA to $5555, 55 to $2AAA, A to $5555, on chip ChipB ($00 or $40). Leaves Adr alone.
Unlock3:
  sta FCmd
  lda Adr
  sta AdrSave
  lda Adr+1
  sta AdrSave+1
  lda ChipB
  ora #2
  jsr WrBank
  lda #<$D555
  sta Adr
  lda #>$D555
  sta Adr+1
  lda #$AA
  jsr WrData
  lda ChipB
  ora #1
  jsr WrBank
  lda #<$CAAA
  sta Adr
  lda #>$CAAA
  sta Adr+1
  lda #$55
  jsr WrData
  lda ChipB
  ora #2
  jsr WrBank
  lda #<$D555
  sta Adr
  lda #>$D555
  sta Adr+1
  lda FCmd
  jsr WrData
  lda AdrSave
  sta Adr
  lda AdrSave+1
  sta Adr+1
  rts

; ---- 7 FLASHID ---------------------------------------------------------------------

TestFlashId:
  Section 7
  stz ChipB
  lda #1
  sta Matched                   ; U1: commands matched, bank writes too
  jsr IdRounds
  lda #$40
  sta ChipB
  stz Matched                   ; U2: everything varied
  jsr IdRounds
  stz Matched
  stz BANK
  rts

IdRounds:
  lda #64
  sta J
@Round:
  lda #$90
  jsr Unlock3
  lda ChipB                     ; bank 0 of the chip: flash $0000 at $C000
  jsr WrBank
  lda #<$C000
  sta Adr
  lda #>$C000
  sta Adr+1
  lda #$BF
  sta Exp
  lda $C000
  jsr Check
  lda #<$C001
  sta Adr
  lda #$B7
  sta Exp
  lda $C001
  jsr Check
  lda #<$C000
  sta Adr
  lda #$F0                      ; exit
  jsr WrData
  ldx ChipB
  lda BankMark0,x               ; read mode again: the image's byte
  sta Exp
  lda $C000
  jsr Check
  dec J
  bne @Round
  rts

; ---- 8 FLASHPGM --------------------------------------------------------------------

TestFlashPgm:
  Section 8
  lda #$40
  sta ChipB
  lda #SCR_BANK
  sta BANK
  ldx #0                        ; save the sector
@Save:
  lda SCR_ADDR,x
  sta SECSAVE,x
  lda SCR_ADDR + $100,x
  sta SECSAVE + $100,x
  lda SCR_ADDR + $200,x
  sta SECSAVE + $200,x
  lda SCR_ADDR + $300,x
  sta SECSAVE + $300,x
  lda SCR_ADDR + $400,x
  sta SECSAVE + $400,x
  lda SCR_ADDR + $500,x
  sta SECSAVE + $500,x
  lda SCR_ADDR + $600,x
  sta SECSAVE + $600,x
  lda SCR_ADDR + $700,x
  sta SECSAVE + $700,x
  lda SCR_ADDR + $800,x
  sta SECSAVE + $800,x
  lda SCR_ADDR + $900,x
  sta SECSAVE + $900,x
  lda SCR_ADDR + $A00,x
  sta SECSAVE + $A00,x
  lda SCR_ADDR + $B00,x
  sta SECSAVE + $B00,x
  lda SCR_ADDR + $C00,x
  sta SECSAVE + $C00,x
  lda SCR_ADDR + $D00,x
  sta SECSAVE + $D00,x
  lda SCR_ADDR + $E00,x
  sta SECSAVE + $E00,x
  lda SCR_ADDR + $F00,x
  sta SECSAVE + $F00,x
  inx
  bne @Save

  jsr Erase                     ; matched
  jsr CheckBlank

  stz Matched                   ; program with varied writes
  stz PTR
  lda #>PGMBUF
  sta PTR+1
  stz CNT
  lda #$10
  sta CNT+1
  lda #<SCR_ADDR
  sta Adr
  lda #>SCR_ADDR
  sta Adr+1
@Pgm:
  jsr PickVal
  sta PData
  sta (PTR)
  jsr ProgByte
  jsr IncPtr
  inc Adr
  bne @PNoHi
  inc Adr+1
@PNoHi:
  jsr DecCnt
  bne @Pgm

  lda #>PGMBUF                  ; verify
  sta PTR+1
  stz PTR
  jsr VerifyPtr

  jsr Erase                     ; and put the sector back, matched
  jsr CheckBlank
  lda #1
  sta Matched
  stz PTR
  lda #>SECSAVE
  sta PTR+1
  stz CNT
  lda #$10
  sta CNT+1
  lda #<SCR_ADDR
  sta Adr
  lda #>SCR_ADDR
  sta Adr+1
@Rest:
  lda (PTR)
  sta PData
  cmp #$FF
  beq @Erased                   ; already $FF after the erase
  jsr ProgByte
@Erased:
  jsr IncPtr
  inc Adr
  bne @RNoHi
  inc Adr+1
@RNoHi:
  jsr DecCnt
  bne @Rest
  stz Matched
  lda #1                        ; restore mismatches count separately too
  sta Restoring
  stz PTR
  lda #>SECSAVE
  sta PTR+1
  jsr VerifyPtr
  stz Restoring
  stz BANK
  rts

; Program PData at Adr in bank SCR_BANK of U2, then wait until it reads back.
ProgByte:
  lda #$A0
  jsr Unlock3
  lda #SCR_BANK
  jsr WrBank
  lda PData
  jsr WrData
  lda Adr
  sta PTR2
  lda Adr+1
  sta PTR2+1
  ldx #0
@Poll:
  lda (PTR2)
  cmp PData
  beq @Done
  dex
  bne @Poll
  lda PData                     ; never came back: count it, and reset the chip
  sta Exp
  stz FOp
  lda (PTR2)
  jsr Bad
  lda #1
  sta Matched
  lda #$F0
  jsr WrData
  stz Matched
@Done:
  rts

; Sector erase of SCR_ADDR in bank SCR_BANK of U2, every write matched; wait for $FF.
Erase:
  lda #1
  sta Matched
  lda #<SCR_ADDR
  sta Adr
  lda #>SCR_ADDR
  sta Adr+1
  lda #$80
  jsr Unlock3
  lda ChipB
  ora #2
  jsr WrBank
  lda #<$D555
  sta Adr
  lda #>$D555
  sta Adr+1
  lda #$AA
  jsr WrData
  lda ChipB
  ora #1
  jsr WrBank
  lda #<$CAAA
  sta Adr
  lda #>$CAAA
  sta Adr+1
  lda #$55
  jsr WrData
  lda #SCR_BANK
  jsr WrBank
  lda #<SCR_ADDR
  sta Adr
  lda #>SCR_ADDR
  sta Adr+1
  lda #$30
  jsr WrData
  stz Matched
  stz CNT                       ; up to about 3 s (25 ms is the datasheet's maximum)
  stz CNT+1
  lda #4
  sta Tmo
@Poll:
  lda SCR_ADDR
  cmp #$FF
  beq @Done
  dec CNT
  bne @Poll
  dec CNT+1
  bne @Poll
  dec Tmo
  bne @Poll
  sta Got
  lda #$FF
  sta Exp
  stz FOp
  lda Got
  jsr Bad
  lda #1
  sta Matched
  lda #$F0
  jsr WrData
  stz Matched
@Done:
  rts

; Every byte of the sector $FF?
CheckBlank:
  lda #SCR_BANK
  sta BANK
  lda #$FF
  sta Exp
  stz FOp
  stz PTR2
  lda #>SCR_ADDR
  sta PTR2+1
  ldy #0
@B:
  lda (PTR2),y
  cmp #$FF
  beq @Ok
  sty Adr
  ldx PTR2+1
  stx Adr+1
  phy
  jsr Bad
  ply
@Ok:
  iny
  bne @B
  inc PTR2+1
  lda PTR2+1
  cmp #>SCR_ADDR + $10
  bne @B
  rts

; Compare the sector with the 4 KB at PTR. With Restoring set, a mismatch counts as a
; restore error as well.
VerifyPtr:
  lda #SCR_BANK
  sta BANK
  stz FOp
  stz PTR2
  lda #>SCR_ADDR
  sta PTR2+1
  ldy #0
@V:
  lda (PTR),y
  cmp (PTR2),y
  beq @Ok
  sta Exp
  sty Adr
  lda PTR2+1
  sta Adr+1
  lda Restoring
  beq @NotRest
  inc RestErr
  bne @NotRest
  inc RestErr+1
@NotRest:
  lda (PTR2),y
  phy
  jsr Bad
  ply
@Ok:
  iny
  bne @V
  inc PTR+1
  inc PTR2+1
  lda PTR2+1
  cmp #>SCR_ADDR + $10
  bne @V
  rts

; ---- 9 LATCH and 10 BANKED ---------------------------------------------------------

; The windows the BIOS found: Win = 0 for $8000, 1 for $8400. Carry set if absent.
WinBase:
  lda Win
  bne @H
  lda HW_PRESENT
  and #HW_RAM_L
  beq @No
  lda #$80
  sta WinHi
  clc
  rts
@H:
  lda HW_PRESENT
  and #HW_RAM_H
  beq @No
  lda #$84
  sta WinHi
  clc
  rts
@No:
  sec
  rts

TestLatch:
  Section 9
  lda HW_PRESENT
  and #HW_RAM_L | HW_RAM_H
  bne @Go
  jmp SkipSec
@Go:
  stz Win
@Win:
  jsr WinBase
  bcs @NextWin
  stz PTR                       ; seed: bank b holds b, ~b at offsets 0 and 1
  lda WinHi
  sta PTR+1
  ora #$03
  sta LatchHi
  ldx #0
@Seed:
  ldy #$FF                      ; the latch is the window's last byte
  lda LatchHi
  sta PTR2+1
  sty PTR2
  txa
  sta (PTR2)
  ldy #0
  sta (PTR),y
  eor #$FF
  iny
  sta (PTR),y
  inx
  bne @Seed
  lda #$FF
  sta StoreOp+1
  sta Adr
  lda LatchHi
  sta StoreOp+2
  sta Adr+1
  stz CNT
  lda #2
  sta CNT+1
@Write:
  jsr PickVal
  sta Val
  jsr WF
  lda Val
  sta Exp
  lda (PTR)
  jsr Check
  lda Val
  eor #$FF
  sta Exp
  ldy #1
  lda (PTR),y
  jsr Check
  jsr DecCnt
  bne @Write
@NextWin:
  inc Win
  lda Win
  cmp #2
  bne @Win
  rts

TestBanked:
  Section 10
  lda HW_PRESENT
  and #HW_RAM_L | HW_RAM_H
  bne @Go
  jmp SkipSec
@Go:
  stz Win
@Win:
  jsr WinBase
  bcc @Have
  jmp @NextWin
@Have:
  jsr Rand                      ; a bank for this pass
  sta Val
  lda WinHi
  ora #$03
  sta PTR2+1
  lda #$FF
  sta PTR2
  lda Val
  sta (PTR2)
  ; write offsets 2-$3FE through WF, keep them in EXPBUF
  lda #2
  sta Adr
  lda WinHi
  sta Adr+1
  lda #<(EXPBUF + 2)
  sta PTR
  lda #>EXPBUF
  sta PTR+1
  lda #<($3FD)
  sta CNT
  lda #>($3FD)
  sta CNT+1
@Write:
  lda Adr
  sta StoreOp+1
  lda Adr+1
  sta StoreOp+2
  jsr PickVal
  sta Val
  sta (PTR)
  jsr WF
  jsr IncPtr
  inc Adr
  bne @WNoHi
  inc Adr+1
@WNoHi:
  jsr DecCnt
  bne @Write
  lda #2
  sta Adr
  lda WinHi
  sta Adr+1
  sta PTR2+1
  lda #<(EXPBUF + 2)
  sta PTR
  lda #>EXPBUF
  sta PTR+1
  lda #<($3FD)
  sta CNT
  lda #>($3FD)
  sta CNT+1
  stz FOp
@Read:
  lda Adr
  sta PTR2
  lda Adr+1
  sta PTR2+1
  lda (PTR)
  sta Exp
  lda (PTR2)
  jsr Check
  jsr IncPtr
  inc Adr
  bne @RNoHi
  inc Adr+1
@RNoHi:
  jsr DecCnt
  bne @Read
@NextWin:
  inc Win
  lda Win
  cmp #2
  beq @Done
  jmp @Win
@Done:
  rts

; ---- 11 RTC ------------------------------------------------------------------------

TestRtc:
  Section 11
  lda HW_PRESENT
  and #HW_RTC
  bne @Go
  jmp SkipSec
@Go:
  lda RTC_CTRL_B
  sta SavedB
  and #<~RTC_BME
  sta RTC_CTRL_B
  ldx #0
@Save:
  stx RTC_RAM_ADDR
  lda RTC_RAM_DATA
  sta RTCSAVE,x
  inx
  bne @Save
  stz I
@Write:
  SetTgt RTC_RAM_ADDR
  lda I
  sta Val
  jsr WF
  SetTgt RTC_RAM_DATA
  jsr PickVal
  sta Val
  ldx I
  sta EXPBUF,x
  jsr WF
  inc I
  bne @Write
  stz FOp
  lda #<RTC_RAM_DATA
  sta Adr
  stz I
@Read:
  ldx I
  stx RTC_RAM_ADDR
  stx Adr                       ; record the NVRAM address, not the port
  stz Adr+1
  lda EXPBUF,x
  sta Exp
  lda RTC_RAM_DATA
  jsr Check
  inc I
  bne @Read
  ldx #0
@Restore:
  stx RTC_RAM_ADDR
  lda RTCSAVE,x
  sta RTC_RAM_DATA
  inx
  bne @Restore
  ldx #0
@Verify:
  stx RTC_RAM_ADDR
  lda RTC_RAM_DATA
  cmp RTCSAVE,x
  beq @Same
  inc RestErr
  bne @Same
  inc RestErr+1
@Same:
  inx
  bne @Verify
  lda SavedB
  sta RTC_CTRL_B
  rts

; ---- 12 VIA ------------------------------------------------------------------------

TestVia:
  Section 12
  lda HW_PRESENT
  and #HW_VIA
  bne @Go
  jmp SkipSec
@Go:
  lda VIA_T1LL
  sta ViaSave
  lda VIA_T1LH
  sta ViaSave+1
  stz CNT
  lda #2
  sta CNT+1
@Write:
  lda CNT
  and #1
  clc
  adc #<VIA_T1LL
  sta StoreOp+1
  sta Adr
  sta PTR
  lda #>VIA_T1LL
  sta StoreOp+2
  sta Adr+1
  sta PTR+1
  jsr PickVal
  sta Val
  sta Exp
  jsr WF
  lda (PTR)
  jsr Check
  jsr DecCnt
  bne @Write
  lda ViaSave
  sta VIA_T1LL
  lda ViaSave+1
  sta VIA_T1LH
  rts

; ---- 13 ACIA -----------------------------------------------------------------------

; Three lines, "X " and then $20-$7E but for '$' and '4' (their complements are STP and
; WAI). Line 0 follows each character with its complement, line 1 with it D4/D5 flipped,
; line 2 with the rotation. The host checks every line.
TestAcia:
  Section 13
  SetTgt SC_DATA
  stz J
@Line:
  lda #'X'
  jsr Out
  jsr Space
  lda #$20
  sta I
@Char:
  lda I
  cmp #'$'
  beq @Skip
  cmp #'4'
  beq @Skip
  jsr TxWait
  lda I
  sta Val
  ldx J
  beq @Comp
  dex
  beq @D45
  jsr WF
  bra @Skip
@Comp:
  eor #$FF
  bra @Forced
@D45:
  eor #$30
@Forced:
  tax
  lda FIdxOf,x
  cmp #$FF
  bne @Have
  jsr WF
  bra @Skip
@Have:
  ldx FIdx
  stx FSave
  sta FIdx
  jsr WF
  lda FSave
  sta FIdx
@Skip:
  inc I
  lda I
  cmp #$7F
  bne @Char
  jsr TxWait
  jsr NewLine
  inc J
  lda J
  cmp #3
  bne @Line
  rts

; Wait for the R6551's transmit register to empty (about 0.5 ms a character at 19200).
TxWait:
  ldx #0
  ldy #8
@W:
  lda SC_STATUS
  and #SC_TDRE
  bne @Done
  dex
  bne @W
  dey
  bne @W
@Done:
  rts

; ---- Output ------------------------------------------------------------------------

Out:
  phx
  phy
  jsr SerialChrout
  ply
  plx
  rts

PrintTotal:
  lda Total+2
  jsr PrintHex
  lda Total+1
  jsr PrintHex
  lda Total
  jmp PrintHex

PrintStr:
  stx PTR2
  sty PTR2+1
  ldy #0
@C:
  lda (PTR2),y
  beq @Done
  jsr Out
  iny
  bne @C
@Done:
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
  .byte $0D, $0A, "P18 WRITE CHECK", $0D, $0A, $00

.include "writecheck-tables.inc"

Pass:       .res 1
Mode:       .res 1
CurSec:        .res 1
FIdx:       .res 1
FSave:      .res 1
FOp:        .res 1
FPre:       .res 1
SavedS:     .res 1
Val:        .res 1
Exp:        .res 1
Got:        .res 1
Adr:        .res 2
AdrSave:    .res 2
Seed:       .res 2
Key:        .res 1
Sum:        .res 2
Xor:        .res 1
Tmo:        .res 1
Matched:    .res 1
ChipB:      .res 1
FCmd:       .res 1
PData:      .res 1
Restoring:  .res 1
RestErr:    .res 2
Win:        .res 1
WinHi:      .res 1
LatchHi:    .res 1
SavedB:     .res 1
ViaSave:    .res 2
Total:      .res 3
Er:         .res NSEC * 2
Wr0:        .res NSEC
Wr1:        .res NSEC
Wr2:        .res NSEC
Recs:       .res NSEC
Skip:       .res NSEC

.assert * < EXPBUF, error, "the program must end below EXPBUF"
