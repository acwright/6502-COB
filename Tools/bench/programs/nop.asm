; The BIOS 1.6 serial check (2026-11-10): the smallest program `loadloop.mjs` can
; LOAD over XMODEM and RUN. It returns to BASIC at once.

.setcpu "65C02"
.include "machine.inc"

.segment "CODE"
  BasicStub
  rts
