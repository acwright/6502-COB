#!/usr/bin/env node
// Decodes a memory dump that a card build saved to the CompactFlash card (RRDUMP.BIN from
// romreads, BMDUMP.BIN from busmargin) back into the lines the serial build prints, then
// summarizes and logs it as run.mjs would. The card builds print to the screen and save their
// memory to the card, for a machine with no serial port to spare:
//
//   node build.mjs --card                      Tools/work/bench/cf/ROMREADS.PRG and BUSMARG.PRG, and their labels
//   node dumpdecode.mjs romreads|busmargin DUMP.BIN [--label TEXT] [--bios FILE] [--session NAME] [--setup FILE]
//
// The dump is the program's memory from $0801. Symbols come from Tools/work/bench/cf/<name>.lbl, written by
// the card build, so decode with the build that made the dump (or name its labels with --lbl).

import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { BUILD } from './lib/bench.mjs'
import { Session } from './lib/benchlog.mjs'
import { summarizeBusmargin, summarizeRom } from './summarize.mjs'
const [name, dumpPath] = process.argv.slice(2)
const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : undefined }
if (!['romreads', 'busmargin'].includes(name) || !dumpPath) {
  console.error('usage: node dumpdecode.mjs romreads|busmargin DUMP.BIN [--label TEXT] [--bios BIOS.bin]')
  process.exit(2)
}
const dump = readFileSync(dumpPath)
const sym = Object.fromEntries(readFileSync(arg('--lbl') ?? join(BUILD, 'cf', `${name}.lbl`), 'utf8').split('\n')
  .map((l) => /^al ([0-9A-F]+) \.(\w+)$/.exec(l)).filter(Boolean).map((m) => [m[2], parseInt(m[1], 16)]))
const at = (addr) => dump[addr - 0x0801]
const word = (addr) => at(addr) | (at(addr + 1) << 8)
const hex = (n, w = 2) => n.toString(16).toUpperCase().padStart(w, '0')
const lines = []

if (name === 'romreads') {
  const FIRST_PAGE = 0xc0, MAXREC = 400, RECSIZE = 5
  const passes = word(sym.Pass), total = word(sym.Total), recN = Math.min(word(sym.RecN), MAXREC)
  lines.push(`P ${hex(passes, 4)} ${hex(total, 4)}`)
  for (let i = 0; i < 256 - FIRST_PAGE; i++) {
    const n = word(sym.Counts + i * 2)
    if (n) lines.push(`C ${hex(FIRST_PAGE + i)} ${hex(n, 4)}`)
  }
  for (let r = 0; r < recN; r++) {
    const a = sym.RecBuf + r * RECSIZE
    lines.push('R ' + [0, 1, 2, 3, 4].map((k) => hex(at(a + k))).join(' '))
  }
  lines.push(`T ${hex(total, 4)}`)
} else {
  const NPAGES = 128, MAXREC = 600, RECSIZE = 4, RECBUF = 0x2000
  const passes = word(sym.Pass), total = word(sym.Total), recN = Math.min(word(sym.RecN), MAXREC)
  lines.push(`P ${hex(passes, 4)} ${hex(total, 4)}`)
  for (let i = 0; i < NPAGES; i++) {
    const n = word(sym.PageCounts + i * 2)
    if (n) lines.push(`H ${hex(at(sym.Pages + i))} ${hex(n, 4)}`)
  }
  for (let p = 0; p < 256; p++) {
    const n = at(sym.LowCountsL + p) | (at(sym.LowCountsH + p) << 8)
    if (n) lines.push(`L ${hex(p)} ${hex(n, 4)}`)
  }
  for (let r = 0; r < recN; r++) {
    const a = RECBUF + r * RECSIZE
    lines.push('R ' + [0, 1, 2, 3].map((k) => hex(at(a + k))).join(' '))
  }
  lines.push(`T ${hex(total, 4)}`)
}

const raw = lines.join('\n') + '\n!\n'
const label = arg('--label') ?? ''
const session = new Session(name)
const started = new Date()
const base = `${session.base(name + '-cf', started, label)}`
const summary = name === 'romreads' ? summarizeRom(raw, arg('--bios')) : summarizeBusmargin(raw, arg('--bios'))
writeFileSync(`${base}.txt`, raw)
writeFileSync(`${base}.json`, JSON.stringify({ ...summary, label, source: dumpPath, decoded: started.toISOString() }, null, 2) + '\n')
session.addRun({ name: `${name} (card build)`, label, started, summary, files: [`${base}.txt`, `${base}.json`] })
console.log(raw.split('\n').filter((l) => !l.startsWith('R ')).join('\n'))
console.log(`saved ${base}.txt and .json`)
