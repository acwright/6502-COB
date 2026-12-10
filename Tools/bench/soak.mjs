#!/usr/bin/env node
// An unattended soak through the loader cart: holds the machine's serial port from before
// power-on, waits for the loader's banner, then repeats these until --hours have passed:
//
//   writecheck   programs/writecheck.asm: every part that takes its byte late (the cart's bank
//                register and flash, the CF card's registers and buffer, VRAM, the bank latches and
//                banked RAM, the RTC's memory, the VIA, main RAM, the ACIA) written from RAM, each
//                write followed at once by one of 252 opcodes, and read back (~50 s at 1 MHz)
//   step4d       the read fault: (zp),y reads of the cart's pages through pointers in zero page, 16
//                passes (~75 s); with the VIA found, the VIAON build, whose two VIA-window
//                conditions read the cart instead
//   check-ram    AC6502-ACE Tests/check-ram.asm: the ACE's banked RAM, all 256 banks of both windows
//                (~65 s); left out where that file isn't beside this repository
//   bankreads    step4d's loop run from main RAM and from each banked window, with two of step4d's
//                conditions as the control (~75 s); only when named with --jobs
//
// Each job's raw text and summary go to the session's log folder, in soak-STAMP/, and SOAK.md there
// is rewritten after each job, as is the session's entry in Bench/LOG.md. A job that goes silent for
// 5 minutes is logged as a hang, and the runner waits for the loader's banner again (a reset or
// power cycle) until the time is up.
//
//   ACE_PORT=/dev/cu.usbserial-XXXX node soak.mjs [--hours 3] [--jobs step4d,...] [--bios FILE]
//                                                  [--session NAME] [--setup FILE] [--loader-up]
//   node soak.mjs --summarize writecheck|step4d|bankreads|check-ram FILE    a saved log's summary
//
// --jobs runs only the named jobs, in the same order. --bios gives the ROM image the write check's
// ROM sum is checked against (default Tools/work/bench/BIOS.bin): the BIOS the machine's EEPROM holds.
// --loader-up: the loader is already waiting (a restarted runner), so go straight to its NAK.

import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, writeFileSync, appendFileSync } from 'node:fs'
import { join } from 'node:path'
import { Ace } from './lib/ace.mjs'
import { arg, biosImage, BUILD, buildPrg, cartImage, repoDir, sleep, stamp as stampOf } from './lib/bench.mjs'
import { Session } from './lib/benchlog.mjs'
import { BANKREADS, STEP4D, summarizeStep4 } from './summarize.mjs'

const ACE_TESTS = join(repoDir('ACE'), 'Tests')
const IMAGE = cartImage()
const JOBS = arg('--jobs')?.split(',') ?? null
const HOURS = Number(arg('--hours') ?? 3)
const SILENCE_MS = 300000
const LOADER = 'CART-READS LOADER'
const stamp = stampOf()
let DIR = null
const say = (text) => {
  const line = `${new Date().toISOString().slice(11, 19)}  ${text}`
  console.log(line)
  if (DIR) appendFileSync(join(DIR, 'runner.log'), line + '\n')
}

// ---- Builds ---------------------------------------------------------------------------

const PRG = {
  writecheck: buildPrg('writecheck'),
  step4d: buildPrg('step4d'),
  step4dVia: buildPrg('step4d', { defines: ['VIAON'], out: 'step4d-viaon' }),
  bankreads: buildPrg('bankreads'),
}
if (existsSync(join(ACE_TESTS, 'check-ram.asm'))) {
  execFileSync('ca65', ['-o', join(BUILD, 'check-ram.o'), join(ACE_TESTS, 'check-ram.asm')])
  execFileSync('ld65', ['-C', join(ACE_TESTS, 'check-ram.cfg'), '-o', join(BUILD, 'check-ram.prg'), join(BUILD, 'check-ram.o')])
  PRG.checkram = readFileSync(join(BUILD, 'check-ram.prg'))
}

// What a clean write check must show: the reference BIOS's $A000-$BFFF summed, and the ACIA lines.
const rom = readFileSync(biosImage()).subarray(0x2000, 0x4000)
const ROMSUM = (rom.reduce((a, b) => a + b, 0) & 0xffff).toString(16).toUpperCase().padStart(4, '0')
const ROMXOR = rom.reduce((a, b) => a ^ b, 0).toString(16).toUpperCase().padStart(2, '0')
let XLINE = 'X '
for (let c = 0x20; c < 0x7f; c++) if (c !== 0x24 && c !== 0x34) XLINE += String.fromCharCode(c)
const PASSES = 6
const SECTIONS = ['RAM', 'RAMBULK', 'VDP', 'CFREG', 'CFBUF', 'CFREAD', 'BANKREG', 'FLASHID', 'FLASHPGM',
  'LATCH', 'BANKED', 'RTC', 'VIA', 'ACIA', 'ROM']

// ---- Summaries --------------------------------------------------------------------------

let firstQ = null
function summarizeWrite(raw) {
  const hw = /^H ([0-9A-F]{2})/m.exec(raw)
  const sections = {}
  for (const m of raw.matchAll(/^S ([0-9A-F]{2}) ([0-9A-F]{6}) ([0-9A-F]{4})/gm)) {
    sections[SECTIONS[parseInt(m[1], 16)]] = { writes: parseInt(m[2], 16), errors: parseInt(m[3], 16) }
  }
  for (const m of raw.matchAll(/^K ([0-9A-F]{2})/gm)) sections[SECTIONS[parseInt(m[1], 16)]] = 'skipped'
  const refused = [...new Set([...raw.matchAll(/^N ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => `${SECTIONS[parseInt(m[1], 16)]} refused (status ${m[2]})`))]
  const records = [...raw.matchAll(/^E ([0-9A-F]{2}) ([0-9A-F]{4}) ([0-9A-F]{2}) ([0-9A-F]{2}) ([0-9A-F]{2})/gm)]
    .map((m) => ({ section: SECTIONS[parseInt(m[1], 16)], addr: m[2], expected: m[3], read: m[4], follow: m[5] }))
  const roms = [...raw.matchAll(/^R ([0-9A-F]{4}) ([0-9A-F]{2})/gm)].map((m) => `${m[1]} ${m[2]}`)
  const qs = [...raw.matchAll(/^Q ([0-9A-F]{4})/gm)].map((m) => m[1])
  const xs = [...raw.matchAll(/^(X .*?)\r?$/gm)].map((m) => m[1])
  const passes = [...raw.matchAll(/^P ([0-9A-F]{2})/gm)].length
  const total = /^T ([0-9A-F]{6})/m.exec(raw)
  const restore = /^F ([0-9A-F]{4})/m.exec(raw)
  firstQ ??= qs[0] ?? null
  const problems = []
  if (passes !== PASSES) problems.push(`${passes} of ${PASSES} passes`)
  const romBad = roms.filter((r) => r !== `${ROMSUM} ${ROMXOR}`).length
  if (romBad) problems.push(`ROM sum wrong in ${romBad} of ${roms.length}`)
  const xBad = xs.filter((x) => x !== XLINE).length
  if (xBad || xs.length !== PASSES * 3) problems.push(`ACIA lines: ${xBad} wrong of ${xs.length}`)
  if (qs.some((q) => q !== firstQ)) problems.push(`CF sector sum changed (${[...new Set(qs)].join(', ')} vs ${firstQ})`)
  if (restore && parseInt(restore[1], 16)) problems.push(`restore errors ${parseInt(restore[1], 16)} (cart sector or RTC NVRAM!)`)
  const errors = total ? parseInt(total[1], 16) : null
  if (errors === null) problems.push('no total')
  else if (errors) problems.push(`${errors} write errors`)
  return { job: 'writecheck', hw: hw?.[1], errors, refused, sections, records, roms: [...new Set(roms)], cfSum: [...new Set(qs)],
    aciaLines: xs.length, passes, problems, clean: problems.length === 0 }
}

function summarizeCheckRam(raw) {
  const total = /^TOTAL ([0-9A-F]{6})/m.exec(raw)
  const lines = raw.split(/\r?\n/).filter((l) => /FAILS|TOTAL/.test(l))
  const errors = total ? parseInt(total[1], 16) : null
  return { job: 'check-ram', errors, lines, clean: errors === 0 }
}

// node soak.mjs --summarize writecheck|step4d|check-ram FILE: a saved log's summary, no port.
const si = process.argv.indexOf('--summarize')
if (si > 0) {
  const [kind, file] = process.argv.slice(si + 1)
  const raw = readFileSync(file, 'latin1')
  const s = kind === 'writecheck' ? summarizeWrite(raw) : kind === 'step4d' ? summarizeStep4(raw, IMAGE, STEP4D)
    : kind === 'bankreads' ? summarizeStep4(raw, IMAGE, BANKREADS)
    : summarizeCheckRam(raw)
  console.log(JSON.stringify(s, null, 2))
  process.exit(0)
}
// After --summarize, which needs no log folder: the session, then this soak's own folder in it.
const session = new Session('soak')
DIR = process.env.SOAK_DIR ?? join(session.dir, `soak-${stamp}`)
mkdirSync(DIR, { recursive: true })

// ---- The serial session --------------------------------------------------------------------

const ace = Ace.open()
const rawLog = join(DIR, 'serial.raw')
ace.stream.on('data', (chunk) => appendFileSync(rawLog, chunk))
say(`holding ${ace.path}; logs in ${DIR}`)
say(`expect ROM ${ROMSUM} ${ROMXOR}; ${HOURS} h once the loader starts`)

const rows = []
let hw = null
let started = null
let endAt = null
const counts = { jobs: 0, hangs: 0, resets: 0, runnerErrors: 0 }

function writeReport(final = false) {
  const lines = [`# Soak, ${stamp}`, '',
    `Started ${started ?? '(waiting for the loader)'}; ${final ? 'finished' : 'last update'} ${new Date().toISOString()}.`,
    `HW_PRESENT ${hw ?? '?'}; jobs ${counts.jobs}; hangs ${counts.hangs}; unexpected resets ${counts.resets}.`, '',
    '| # | Job | Started | Result | Detail |', '|---|---|---|---|---|',
    ...rows.map((r, i) => `| ${i + 1} | ${r.job} | ${r.at.slice(11, 19)} | ${r.result} | ${r.detail} |`)]
  const by = (job) => rows.filter((r) => r.job === job)
  lines.push('', '## Totals', '')
  for (const job of ['writecheck', 'step4d', 'bankreads', 'check-ram']) {
    const done = by(job)
    lines.push(`- ${job}: ${done.length} runs, ${done.filter((r) => r.result === 'clean').length} clean, ` +
      `${done.reduce((a, r) => a + (r.errors ?? 0), 0)} errors`)
  }
  writeFileSync(join(DIR, 'SOAK.md'), lines.join('\n') + '\n')
}

async function waitForLoader(ms) {
  say('waiting for the loader banner (power on, or reset)')
  await ace.waitFor(LOADER, ms)
  say('loader is up')
}

async function runJob(name, data, endMark) {
  ace.drain()
  await ace.waitFor((buf) => buf.includes(0x15), 180000) // the loader's NAK
  await ace.xmodemSend(data)
  // No drain here: the program's first lines (the write check's H line) come at once.
  const at = new Date().toISOString()
  let last = Date.now()
  let seen = 0
  for (;;) {
    if (ace.rx.length !== seen) { seen = ace.rx.length; last = Date.now() }
    const text = ace.rx.toString('latin1')
    if (endMark.test(text)) break
    if (text.includes(LOADER)) return { at, raw: text, outcome: 'reset' }
    if (Date.now() - last > SILENCE_MS) return { at, raw: text, outcome: 'hang' }
    await sleep(250)
  }
  await sleep(300)
  return { at, raw: ace.rx.toString('latin1'), outcome: 'done' }
}

function record(job, at, raw, summary, result, detail, errors) {
  const base = join(DIR, `${String(rows.length + 1).padStart(3, '0')}-${job}`)
  writeFileSync(`${base}.txt`, raw)
  writeFileSync(`${base}.json`, JSON.stringify({ ...summary, at }, null, 2) + '\n')
  rows.push({ job, at, result, detail, errors })
  session.addRun({ name: job, started: new Date(at), summary: { ...summary, total: errors ?? undefined,
    outcome: summary.outcome, error: summary.error }, files: [`${base}.txt`, `${base}.json`] })
  counts.jobs++
  say(`${job}: ${result}${detail ? ' - ' + detail : ''}`)
  writeReport()
}

try {
  // --loader-up: the loader is already waiting (a restarted runner), so go straight to its NAK.
  if (!process.argv.includes('--loader-up')) await waitForLoader(4 * 3600000)
  started = new Date().toISOString()
  endAt = Date.now() + HOURS * 3600000
  writeReport()
  while (Date.now() < endAt) {
    const plan = [
      ['writecheck', PRG.writecheck, /^!\s*$/m],
      // The VIAON build unless the VIA is known to be off: reading its timers twice differs.
      ['step4d', hw && !(parseInt(hw, 16) & 0x20) ? PRG.step4d : PRG.step4dVia, /^!\s*$/m],
      ['bankreads', PRG.bankreads, /^!\s*$/m],
      ['check-ram', PRG.checkram, /^DONE\s*$/m],
    ].filter(([job, data]) => data && (JOBS ? JOBS.includes(job) : job !== 'bankreads'))
    for (const [job, data, end] of plan) {
      if (Date.now() >= endAt) break
      let r
      try {
        r = await runJob(job, data, end)
      } catch (error) {
        // A transfer that failed: the loader goes back to sending NAKs, so try again, but
        // stop after ten in a row rather than loop all night.
        record(job, new Date().toISOString(), ace.rx.toString('latin1'), { error: error.message }, 'runner error', error.message, null)
        if (++counts.runnerErrors >= 10) throw new Error('ten transfers in a row failed')
        await sleep(5000)
        break
      }
      counts.runnerErrors = 0
      if (r.outcome !== 'done') {
        counts[r.outcome === 'hang' ? 'hangs' : 'resets']++
        record(job, r.at, r.raw, { outcome: r.outcome }, r.outcome.toUpperCase(),
          r.outcome === 'hang' ? 'silent for 5 min' : 'the loader restarted mid-run', null)
        if (r.outcome === 'hang') await waitForLoader(Math.max(endAt - Date.now(), 60000)).catch(() => {})
        break
      }
      if (job === 'writecheck') {
        const s = summarizeWrite(r.raw)
        hw ??= s.hw
        const skipped = Object.entries(s.sections).filter(([, v]) => v === 'skipped').map(([k]) => k)
        const note = [...s.refused, ...(skipped.length ? [`skipped ${skipped.join(' ')}`] : [])].join('; ')
        record(job, r.at, r.raw, s, s.clean ? 'clean' : 'FAIL',
          [s.problems.join('; ') || `HW ${s.hw}`, note].filter(Boolean).join('; '), s.errors)
      } else if (job === 'step4d') {
        const s = summarizeStep4(r.raw, IMAGE, STEP4D)
        const via = hw && !(parseInt(hw, 16) & 0x20) ? '' : ' (VIAON build)'
        const passes = s.progress?.length ?? 0
        const clean = s.total === 0 && passes === 16
        record(job, r.at, r.raw, s, clean ? 'clean' : 'FAIL', `${s.total} failures, ${passes} passes${via}`, s.total)
      } else if (job === 'bankreads') {
        const s = summarizeStep4(r.raw, IMAGE, BANKREADS)
        const passes = s.progress?.length ?? 0
        const skipped = [...r.raw.matchAll(/^V ([0-9A-F]{2})/gm)].map((m) => BANKREADS[parseInt(m[1], 16)])
        const none = /^N\s*$/m.test(r.raw)
        const ctl = (s.counts[BANKREADS[0]] ?? 0) + (s.counts[BANKREADS[1]] ?? 0)
        const main = (s.counts[BANKREADS[2]] ?? 0) + (s.counts[BANKREADS[3]] ?? 0)
        const bank = BANKREADS.slice(4).reduce((a, n) => a + (s.counts[n] ?? 0), 0)
        const clean = s.total === 0 && passes === 16 && !skipped.length && !none
        record(job, r.at, r.raw, s, clean ? 'clean' : 'FAIL', none ? 'no banked RAM found' :
          `${s.total} failures, ${passes} passes: control ${ctl}, main abs ${main}, banked ${bank}` +
          (skipped.length ? `; copy failed: ${skipped.join(', ')}` : ''), s.total)
      } else {
        const s = summarizeCheckRam(r.raw)
        record(job, r.at, r.raw, s, s.clean ? 'clean' : 'FAIL', s.lines.join('; '), s.errors)
      }
    }
  }
  say('soak time is up')
} catch (error) {
  say(`stopped: ${error.message}`)
} finally {
  writeReport(true)
  say(`report: ${join(DIR, 'SOAK.md')}`)
  ace.close()
}
