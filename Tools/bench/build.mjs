#!/usr/bin/env node
// Builds the bench programs, so a broken one shows before the bench, not at it. The runners build
// what they send themselves; this builds everything at once, and the two things they don't:
//
//   node build.mjs           every program in programs/ to Tools/work/bench/NAME.prg, and the loader cart's
//                            images, Tools/work/bench/CartReads-1M.crt and CartReads-512K.crt
//   node build.mjs --card    also the card builds of romreads and busmargin, Tools/work/bench/cf/ROMREADS.PRG
//                            and BUSMARG.PRG, which print to the screen and save their results to
//                            the CF card (decode them with dumpdecode.mjs)
//
// The loader cart: programs/cartloader.asm linked as a 1 MB or 512 KB Flash Cart image
// (lib/6502-1M.cfg, lib/6502-512K.cfg), then fingerprinted by programs/make-image.py: every window
// bank filled with seeded random bytes below $E0, every unused byte of the fixed bank with its own
// page number. Program it into the cart with 6502-flash. Its crc32 is printed: the 1 MB image the
// bench sessions of 2026-11-09 to 2026-11-27 used is c39505a9, the 512 KB one 5747c0f7.

import { execFileSync } from 'node:child_process'
import { copyFileSync, mkdirSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { BUILD, buildPrg, LIB, PROGRAMS } from './lib/bench.mjs'

mkdirSync(BUILD, { recursive: true })
const skip = new Set(['cartloader'])
let n = 0
for (const f of readdirSync(PROGRAMS).filter((f) => f.endsWith('.asm')).sort()) {
  const name = f.slice(0, -4)
  if (skip.has(name)) continue
  const data = buildPrg(name)
  console.log(`${name}.prg: ${data.length} bytes`)
  n++
}

for (const [size, cfg] of [['1M', '6502-1M.cfg'], ['512K', '6502-512K.cfg']]) {
  const linked = join(BUILD, `cartloader-${size}-linked.crt`)
  const map = join(BUILD, `cartloader-${size}.map`)
  execFileSync('cl65', ['-t', 'none', '-C', join(LIB, cfg), '--asm-include-dir', LIB, '-m', map,
    '-l', join(BUILD, `cartloader-${size}.lst`), '-o', linked, join(PROGRAMS, 'cartloader.asm')], { stdio: 'inherit' })
  execFileSync('python3', [join(PROGRAMS, 'make-image.py'), linked, map, join(BUILD, `CartReads-${size}.crt`)], { stdio: 'inherit' })
}

if (process.argv.includes('--card')) {
  for (const [name, card] of [['romreads', 'ROMREADS.PRG'], ['busmargin', 'BUSMARG.PRG']]) {
    buildPrg(name, { defines: ['CONSOLE=1', 'CFSAVE=1'], sub: 'cf' })
    copyFileSync(join(BUILD, 'cf', `${name}.prg`), join(BUILD, 'cf', card))
    console.log(`cf/${card}`)
  }
}
console.log(`${n} programs and the loader cart built in ${BUILD}`)
