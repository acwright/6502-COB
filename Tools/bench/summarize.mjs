// A run's raw text turned into its summary. The runners use these; on its own, for a saved log:
//   node summarize.mjs PROGRAM LOG.txt [--bios FILE] [--image FILE]
// A summary that decodes ROM pages reads the machine's BIOS image (--bios, BIOS_IMAGE or
// Tools/work/bench/BIOS.bin), and one of the loader cart's tests reads the cart's image (--image, or
// Tools/work/bench/CartReads-1M.crt).

import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { biosImage, cartImage } from './lib/bench.mjs'

const BIOS = () => biosImage()

/** The summary of one program's run: image is the cart's image, bios the BIOS image's path or a function giving it. */
export function summarize(name, raw, { image = cartImage(), bios = BIOS } = {}) {
  const b = () => (typeof bios === 'function' ? bios() : bios)
  if (name === 'romreads') return summarizeRom(raw, b())
  if (name === 'openbus') return summarizeOpenBus(raw)
  if (name === 'cartreads') return summarizeCart(raw, image)
  if (name === 'step4') return summarizeStep4(raw, image, undefined, b())
  if (name === 'step4b') return summarizeStep4(raw, image, STEP4B, b())
  if (name === 'step4d') return summarizeStep4(raw, image, STEP4D, b())
  if (name === 'bankreads') return summarizeStep4(raw, image, BANKREADS, b())
  if (name === 'sweep') return summarizeSweep(raw)
  if (name === 'aciareads') return summarizeAcia(raw)
  if (name === 'busmargin') return summarizeBusmargin(raw, b())
  if (name === 'ramwrites') return summarizeRam(raw)
  return {}
}

export function summarizeRom(raw, bios = BIOS()) {
  const rom = readFileSync(bios)
  const romAt = (a) => rom[a - 0x8000]
  const hex = (n) => n.toString(16).toUpperCase().padStart(2, '0')
  const progress = [...raw.matchAll(/^P ([0-9A-F]{4}) ([0-9A-F]{4})/gm)].map((m) => [parseInt(m[1], 16), parseInt(m[2], 16)])
  const pages = Object.fromEntries([...raw.matchAll(/^C ([0-9A-F]{2}) ([0-9A-F]{4})/gm)].map((m) => [m[1], parseInt(m[2], 16)]))
  const total = /^T ([0-9A-F]{4})/m.exec(raw)
  const records = [...raw.matchAll(/^R ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => m.slice(1).map((h) => parseInt(h, 16)))
  const kinds = { ldaReadFlipped: 0, ldaReadFF: 0, ldaReadOther: 0, cmpWasWrong: 0 }
  const others = []
  let romMismatch = 0
  for (const [page, y, first, third, flip] of records) {
    const addr = page * 256 + y
    if (third !== romAt(addr) || flip !== romAt(addr ^ 0x2000)) romMismatch++
    if (first === third) kinds.cmpWasWrong++
    else if (first === flip) kinds.ldaReadFlipped++
    else if (first === 0xff) kinds.ldaReadFF++
    else { kinds.ldaReadOther++; others.push(`${hex(page)}${hex(y)}: read ${hex(first)}, true ${hex(third)}, A13-flipped ${hex(flip)}`) }
  }
  return {
    step: 1,
    passes: progress.length ? progress[progress.length - 1][0] : 0,
    total: total ? parseInt(total[1], 16) : null,
    pages,
    progress,
    records: records.length,
    kinds,
    others: others.slice(0, 40),
    recordsDisagreeingWithBiosBin: romMismatch
  }
}

export function summarizeOpenBus(raw) {
  const rows = [...raw.matchAll(/^M ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{4}) ([0-9A-F]{4}) ([0-9A-F]{4})/gm)]
    .map((m) => ({ mode: m[1] === '00' ? 'lda abs,y' : 'lda (zp),y', page: m[2],
      equalsPage: parseInt(m[3], 16), ff: parseInt(m[4], 16), other: parseInt(m[5], 16) }))
  const others = [...raw.matchAll(/^O ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)].map((m) => m.slice(1).join(' '))
  return { step: 2, rows, others }
}

// Step 3. `image` is the fingerprinted .crt, so each record's true byte can be checked.
export function summarizeCart(raw, image) {
  const d = image ? readFileSync(image) : null
  const hex = (n) => n.toString(16).toUpperCase().padStart(2, '0')
  const at = (bank, addr) => d[((bank >> 6) * 0x80000) + (bank & 0x3f) * 0x2000 + (addr - 0xc000)]
  const progress = [...raw.matchAll(/^P ([0-9A-F]{4}) ([0-9A-F]{4})/gm)].map((m) => [parseInt(m[1], 16), parseInt(m[2], 16)])
  const pages = Object.fromEntries([...raw.matchAll(/^C ([0-9A-F]{2}) ([0-9A-F]{4})/gm)].map((m) => [m[1], parseInt(m[2], 16)]))
  const total = /^T ([0-9A-F]{4})/m.exec(raw)
  const records = [...raw.matchAll(/^R ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => m.slice(1).map((h) => parseInt(h, 16)))
  // What the lda's bad value says, when the lda was the bad read.
  const kinds = { fixedBankSamePage: 0, fixedBankOtherPage: 0, ff: 0, pointerByte: 0, windowData: 0, cmpWasWrong: 0 }
  const chips = { U1: 0, U2: 0 }
  const values = {}
  let thirdNotImage = 0
  for (const [bank, page, y, first, third, flip] of records) {
    chips[bank < 0x40 ? 'U1' : 'U2']++
    if (d && third !== at(bank, page * 256 + y)) thirdNotImage++
    if (first === third) { kinds.cmpWasWrong++; continue }
    values[hex(first)] = (values[hex(first)] ?? 0) + 1
    if (first === flip && first === (page ^ 0x20)) kinds.fixedBankSamePage++
    else if (first >= 0xe0 && first <= 0xfe) kinds.fixedBankOtherPage++
    else if (first === 0xff) kinds.ff++
    else if (first === page) kinds.pointerByte++
    else kinds.windowData++
  }
  return {
    step: 3,
    passes: progress.length ? progress[progress.length - 1][0] : 0,
    total: total ? parseInt(total[1], 16) : null,
    pages,
    progress,
    records: records.length,
    kinds,
    badLdaValues: values,
    chips,
    thirdReadNotMatchingImage: thirdNotImage
  }
}

export const STEP4D = ['zp@3B CF', 'zp@3B D7', 'zp@3B 8F empty', 'zp@3B 97 empty', 'zp@9B CF', 'zp@9B 8F empty',
  'zp@9B 97 empty', 'zp@C3 8F empty']

// bankreads.asm: step4d's loop from main RAM and from both banked-RAM windows.
export const BANKREADS = ['zp@3B D7 main (control)', 'zp@9B D7 main (control)', 'abs@3800 CF main', 'abs@3800 D7 main',
  'abs@8100 CF bank win0', 'abs@8100 D7 bank win0', 'abs@8500 CF bank win1', 'abs@8500 D7 bank win1']

export const STEP4B = ['zp ptr 3B CF', 'abs opnd 003B CF', 'zp ptr C3 CF', 'abs opnd 00C3 CF', 'zp ptr A3 CF',
  'abs opnd 00A3 CF', 'zp ptr 7E CF', 'zp ptr 3B D7']

// Step 4. For each bad first read, the pages that could have answered it, if only 0 -> 1
// flips of the intended page's high byte are allowed: cart pages from the image (with the
// record's bank), ROM pages from BIOS.bin, and the RAM pages step4.asm fills.
export function summarizeStep4(raw, image, names, bios = BIOS()) {
  const d = readFileSync(image)
  const rom = readFileSync(bios)
  const hex = (n) => n.toString(16).toUpperCase().padStart(2, '0')
  const COND = names ?? ['zp CF', 'zp D7', 'abs@00C0 CF', 'abs@0F00 CF', 'abs@4000 CF', 'abs@6000 CF', 'abs@1700 D7',
    'abs@4100 D7', 'zp RAM 4F', 'zp RAM 57', 'zp ROM AF', 'zp ROM B7', 'zp CE']
  const mem = (bank, page, y) => {
    if (page >= 0xe0) return d[0x3f * 0x2000 + (page - 0xe0) * 256 + y]
    if (page >= 0xc0) return d[(bank >> 6) * 0x80000 + (bank & 0x3f) * 0x2000 + (page - 0xc0) * 256 + y]
    if (page >= 0xa0) return rom[page * 256 + y - 0x8000]
    if (page === 0x4f || page === 0x57) return (y * 7 + 0x11) & 0x3f
    if ([0x5f, 0x6f, 0x77, 0x7f].includes(page)) return page
    if (page >= 0x80 && page < 0xa0) return page   // an empty window: the bus keeps the pointer byte
    return undefined
  }
  const counts = Object.fromEntries([...raw.matchAll(/^C ([0-9A-F]{2}) ([0-9A-F]{4})/gm)]
    .map((m) => [COND[parseInt(m[1], 16)], parseInt(m[2], 16)]))
  const progress = [...raw.matchAll(/^P ([0-9A-F]{2})((?: [0-9A-F]{4})+)/gm)]
    .map((m) => m[2].trim().split(' ').map((h) => parseInt(h, 16)))
  const records = [...raw.matchAll(/^R ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => m.slice(1).map((h) => parseInt(h, 16)))
  const sources = {}
  for (const [cond, bank, page, y, first, third] of records) {
    const name = COND[cond]
    sources[name] ??= {}
    let key
    if (first === third) key = 'cmp read was the bad one'
    else {
      const cands = []
      for (let h = 0; h < 256; h++) if ((h & page) === page && h !== page && mem(bank, h, y) === first) cands.push(h)
      key = cands.length ? cands.map((h) => `${hex(h)} (bits ${hex(h ^ page)})`).join(' or ') : `no 0->1 source for ${hex(first)}`
    }
    sources[name][key] = (sources[name][key] ?? 0) + 1
  }
  return { step: 4, total: /^T ([0-9A-F]{4})/m.exec(raw) ? parseInt(/^T ([0-9A-F]{4})/m.exec(raw)[1], 16) : null,
    counts, progress, records: records.length, sources }
}

// Step 4c: failures per zero-page pointer address P.
export function summarizeSweep(raw) {
  const hex = (n) => n.toString(16).toUpperCase().padStart(2, '0')
  const rows = [...raw.matchAll(/^L ([0-9A-F]{2}) ([0-9A-F]{4}) ([0-9A-F]{4}) ([0-9A-F]{4})/gm)]
    .map((m) => ({ p: parseInt(m[1], 16), total: parseInt(m[2], 16), ef: parseInt(m[3], 16), fe: parseInt(m[4], 16) }))
  const swept = [...Array(0x1f).keys()].map((i) => i + 4).concat([...Array(0xa5).keys()].map((i) => i + 0x3a))
  const by = new Map(rows.map((r) => [r.p, r]))
  const failing = swept.filter((p) => (by.get(p)?.total ?? 0) > 0)
  return {
    step: '4c',
    total: /^T ([0-9A-F]{4})/m.exec(raw) ? parseInt(/^T ([0-9A-F]{4})/m.exec(raw)[1], 16) : null,
    swept: swept.length,
    failing: failing.map((p) => `${hex(p)}/${hex(p + 1)}: ${by.get(p).total} (EF ${by.get(p).ef}, FE ${by.get(p).fe})`),
    clean: swept.length - failing.length
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [kind, file] = process.argv.slice(2)
  console.log(JSON.stringify(summarize(kind, readFileSync(file, 'latin1')), null, 2))
}

// The bisection's ACIA check (aciareads.asm): failures per condition, and which bits
// went wrong which way. A slow rise on the R6551's data lines shows as 1 read as 0.
export const ACIA_CONDS = ['SC_CTRL as set', 'SC_CMD as set', 'SC_CTRL = $FF', 'SC_CTRL = $6F',
  'SC_CMD = $E3 + TIC', 'RAM $FF (reference)']
export function summarizeAcia(raw) {
  const progress = [...raw.matchAll(/^P ([0-9A-F]{2})((?: [0-9A-F]{6})+)/gm)]
  const counts = Object.fromEntries([...raw.matchAll(/^C ([0-9A-F]{2}) ([0-9A-F]{6})/gm)]
    .map((m) => [ACIA_CONDS[parseInt(m[1], 16)] ?? m[1], parseInt(m[2], 16)]))
  const total = /^T ([0-9A-F]{6})/m.exec(raw)
  const records = [...raw.matchAll(/^R ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => m.slice(1).map((h) => parseInt(h, 16)))
  const oneReadAsZero = Array(8).fill(0)
  const zeroReadAsOne = Array(8).fill(0)
  let againWrong = 0
  for (const [, expected, read, again] of records) {
    for (let b = 0; b < 8; b++) {
      const e = (expected >> b) & 1
      const r = (read >> b) & 1
      if (e && !r) oneReadAsZero[b]++
      if (!e && r) zeroReadAsOne[b]++
    }
    if (again !== expected) againWrong++
  }
  const passes = progress.length
  return { step: 'aciareads', passes, readsPerCondition: passes * 64 * 256, counts,
    total: total ? parseInt(total[1], 16) : null, records: records.length,
    bits: { oneReadAsZero, zeroReadAsOne }, againWrong }
}

// The margin map (busmargin.asm). Pages $40-$7F hold their own page number,
// so a bad read there names the page the pointer was really latched as; ROM pages are
// decoded from the BIOS image (`bios`, default the 2.x BIOS.bin). For each decoded bad
// read: which bits of the pointer's high byte H flipped, which way, and whether the
// flipped bit was low in both P (the byte before) and H, with how many lines rose.
export function summarizeBusmargin(raw, bios = BIOS()) {
  const rom = readFileSync(bios)
  const mem = (page, off) => (page >= 0x40 && page <= 0x7f ? page : page >= 0x80 ? rom[page * 256 + off - 0x8000] : undefined)
  const hex = (n) => n.toString(16).toUpperCase().padStart(2, '0')
  const pop = (n) => { let c = 0; for (; n; n &= n - 1) c++; return c }
  const progress = [...raw.matchAll(/^P ([0-9A-F]{4}) ([0-9A-F]{4})/gm)].map((m) => [parseInt(m[1], 16), parseInt(m[2], 16)])
  const pages = Object.fromEntries([...raw.matchAll(/^H ([0-9A-F]{2}) ([0-9A-F]{4})/gm)].map((m) => [m[1], parseInt(m[2], 16)]))
  const lows = Object.fromEntries([...raw.matchAll(/^L ([0-9A-F]{2}) ([0-9A-F]{4})/gm)].map((m) => [m[1], parseInt(m[2], 16)]))
  const total = /^T ([0-9A-F]{4})/m.exec(raw)
  const records = [...raw.matchAll(/^R ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => m.slice(1).map((h) => parseInt(h, 16)))
  const bitUp = Array(8).fill(0), bitDown = Array(8).fill(0)
  const kinds = { decoded: 0, cmpWasWrong: 0, ambiguous: 0, undecoded: 0 }
  const pairs = {}, examples = []
  let flippedBitLowInBoth = 0, risingLines = 0
  for (const [p, h, first, third] of records) {
    const truth = mem(h, p)
    let bad
    if (first !== truth) bad = first
    else if (third !== truth) bad = third
    else { kinds.cmpWasWrong++; continue }
    const cands = []
    for (let q = 0x40; q <= 0xff; q++) if (q < 0x80 || q >= 0xc0 || (q >= 0xa0)) { if (mem(q, p) === bad) cands.push(q) }
    // prefer the candidate that differs from H in the fewest bits
    cands.sort((a, b) => pop(a ^ h) - pop(b ^ h))
    if (!cands.length) { kinds.undecoded++; continue }
    if (cands.length > 1 && pop(cands[0] ^ h) === pop(cands[1] ^ h)) { kinds.ambiguous++; continue }
    kinds.decoded++
    const q = cands[0], diff = q ^ h
    for (let b = 0; b < 8; b++) if (diff & (1 << b)) { if (q & (1 << b)) bitUp[b]++; else bitDown[b]++ }
    if ((diff & ~h & ~p & 0xff) === diff) flippedBitLowInBoth++
    risingLines += pop(h & ~p & 0xff)
    const key = `${hex(p)}->${hex(h)} read as ${hex(q)}`
    pairs[key] = (pairs[key] ?? 0) + 1
    if (examples.length < 20) examples.push(`P ${hex(p)}, H ${hex(h)}: latched ${hex(q)} (bits ${hex(diff)})`)
  }
  const topPairs = Object.entries(pairs).sort((a, b) => b[1] - a[1]).slice(0, 25)
  return { step: 'busmargin', passes: progress.length ? progress.at(-1)[0] : 0, total: total ? parseInt(total[1], 16) : null,
    pages, lows, records: records.length, kinds, bitUp, bitDown, flippedBitLowInBoth,
    meanRisingLines: kinds.decoded ? +(risingLines / kinds.decoded).toFixed(2) : null, topPairs, examples }
}

// ramwrites.asm: write-and-verify over RAM $1000-$7FFF. A record whose
// second read is right was a read fault; one whose second read is wrong too was stored wrong.
export const RAM_PATTERNS = ['$00', '$FF', '$55', '$AA', 'page^offset', '~(page^offset)']
export function summarizeRam(raw) {
  const hex = (n) => n.toString(16).toUpperCase().padStart(2, '0')
  const progress = [...raw.matchAll(/^P ([0-9A-F]{4}) ([0-9A-F]{4}) ([0-9A-F]{4})/gm)]
    .map((m) => [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)])
  const byPattern = Object.fromEntries([...raw.matchAll(/^C ([0-9A-F]{2}) ([0-9A-F]{4})/gm)]
    .map((m) => [RAM_PATTERNS[parseInt(m[1], 16)] ?? m[1], parseInt(m[2], 16)]))
  const total = /^T ([0-9A-F]{4})/m.exec(raw)
  const k = /^K ([0-9A-F]{4})/m.exec(raw)
  const records = [...raw.matchAll(/^R ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => m.slice(1).map((h) => parseInt(h, 16)))
  const kinds = { readFault: 0, storedWrong: 0 }
  const bitUp = Array(8).fill(0)
  const bitDown = Array(8).fill(0)
  const examples = []
  for (const [hi, lo, pat, expected, first, second] of records) {
    if (second === expected) kinds.readFault++
    else kinds.storedWrong++
    const diff = first ^ expected
    for (let b = 0; b < 8; b++) if (diff & (1 << b)) (first & (1 << b) ? bitUp : bitDown)[b]++
    if (examples.length < 20) examples.push(`$${hex(hi)}${hex(lo)} ${RAM_PATTERNS[pat]}: expected ${hex(expected)}, read ${hex(first)}, again ${hex(second)}`)
  }
  return { step: 'ramwrites', passes: progress.length ? progress.at(-1)[0] : 0, total: total ? parseInt(total[1], 16) : null,
    codeSumFailures: k ? parseInt(k[1], 16) : null, byPattern, records: records.length, kinds, bitUp, bitDown, examples, progress }
}
