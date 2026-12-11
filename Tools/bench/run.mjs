#!/usr/bin/env node
// One bench run: builds one of programs/, LOADs and RUNs it on the machine over its serial console
// (lib/ace.mjs), prints its lines as they arrive, saves the raw text and a JSON summary in the
// session's log folder, and adds the run to the session's entry in Bench/LOG.md (lib/benchlog.mjs).
//
//   node run.mjs PROGRAM [--cart] [--label TEXT] [--define SYM=VAL] [--session NAME] [--setup FILE]
//
//   romreads    (zp),y reads of ROM pages $C0-$FF, read twice: the read fault's measure, no cart
//   busmargin   the (zp),y pointer swept over RAM and ROM pages (--bios for a 1.x machine's ROM)
//   ramwrites   RAM write and read-back, $1000-$7FFF, with a code sum after every pattern
//   hctwrites   the banked RAM, the RTC's memory and the CF card, written and read back
//   aciareads   the R6551's registers read back
//   openbus     reads of an empty I/O window: what the open bus returns
//   cfinit      brings up a CF card after a 2 MHz boot
//   cartreads, step4, step4b, sweep, step4d
//               the loader cart's read tests (--cart), each checked against the cart's image
//
// Without --cart the machine must be at the BASIC prompt. With --cart the loader cart
// (programs/cartloader.asm, built by build.mjs) must be fitted and waiting: it sends NAK until a
// program arrives, and after each program it waits for the next. ACE_PORT names the serial port,
// or the first /dev/cu.usbserial-* is used. --bios names the BIOS image the summaries decode ROM
// pages from (default Tools/work/bench/BIOS.bin); --image the cart's (default Tools/work/bench/CartReads-1M.crt).
//
// --emulator runs the program in AC6502-EMULATOR instead (the `6502` command, headless, on the BIOS
// image given or Tools/work/bench/BIOS.bin), typed RUN at its prompt: the way to prove a program, and its
// summary, before the bench. It logs like any run, so give it --log-dir: an emulator run isn't a
// bench session. Programs that need the loader cart can't run this way.

import { spawnSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { Ace } from './lib/ace.mjs'
import { arg, biosImage, BUILD, buildPrg, cartImage, sleep } from './lib/bench.mjs'
import { Session } from './lib/benchlog.mjs'
import { summarize } from './summarize.mjs'

export const PROGRAMS = ['romreads', 'openbus', 'cartreads', 'step4', 'step4b', 'sweep', 'step4d', 'aciareads',
  'busmargin', 'ramwrites', 'cfinit', 'hctwrites']

const name = process.argv[2]
if (!PROGRAMS.includes(name)) {
  console.error(`usage: node run.mjs ${PROGRAMS.join('|')} [--cart] [--label TEXT] [--session NAME] [--setup FILE]`)
  process.exit(2)
}
const label = arg('--label') ?? ''
const cart = process.argv.includes('--cart')
const define = arg('--define')

// The session first: a run that can't be logged doesn't start.
const session = new Session(name)

const data = buildPrg(name, { defines: define ? [define] : [] })
console.log(`${name}.prg: ${data.length} bytes; logging to ${session.dir}`)

const started = new Date()
const base = session.base(name, started, label)

if (process.argv.includes('--emulator')) {
  if (cart) throw new Error('--emulator runs from BASIC: the loader cart\'s programs need the cart')
  const r = spawnSync('6502', ['run', '--headless', '--vdp', 'picovdp', '--rom', biosImage(), '--quiet', '--timeout', '60m',
    '--input-after', 'OK', '--exit-on', '\\n!\\r?\\n', join(BUILD, `${name}.prg`)], { input: 'RUN\r', encoding: 'latin1', maxBuffer: 1 << 28 })
  const raw = r.stdout
  writeFileSync(`${base}.txt`, raw)
  if (!/^!\s*$/m.test(raw)) {
    session.addRun({ name, label, started, summary: { error: `the emulator stopped before the program finished (exit ${r.status})` }, files: [`${base}.txt`] })
    throw new Error(`the emulator stopped before the program finished (exit ${r.status}): ${r.stderr.slice(-300)}`)
  }
  const summary = { ...summarize(name, raw, { image: cartImage(), bios: () => biosImage() }), label, emulator: true,
    started: started.toISOString(), finished: new Date().toISOString() }
  writeFileSync(`${base}.json`, JSON.stringify(summary, null, 2) + '\n')
  const run = session.addRun({ name, label, started, summary, files: [`${base}.txt`, `${base}.json`] })
  console.log(JSON.stringify(summary, null, 2))
  console.log(`saved ${base}.txt and .json; ${name}: ${run.result}`)
  process.exit(0)
}

const ace = Ace.open()

try {
  const onBlock = (n, of) => { if (n === of || n % 4 === 0) process.stdout.write(`\r  block ${n}/${of}`) }
  if (cart) {
    // The loader sends NAK about once a second while it waits; XModemLoad gives up after about a
    // minute and starts again, so this waits a little longer.
    console.log('waiting for the loader cart\'s NAK (press RESET if it never comes) ...')
    ace.drain()
    await ace.waitFor((buf) => buf.includes(0x15), 600000)
    await ace.xmodemSend(data, onBlock)
    // No drain here: the program's first lines (the write check's H line) come at once.
    console.log('\nsent; waiting for the program')
  } else {
    // Back to the prompt, whatever the machine was doing.
    ace.write([0x18, 0x18, 0x18])
    await sleep(2000)
    ace.write('\r')
    await sleep(800)
    ace.drain()
    console.log('LOAD over XMODEM ...')
    await ace.run(data, { onBlock })
    console.log('\nRUN; waiting for the program')
  }

  // Stream lines until the done mark. A progress line arrives every ~40 s.
  let shown = 0
  let last = Date.now()
  for (;;) {
    const text = ace.rx.toString('latin1')
    const lines = text.split(/\r?\n/)
    for (; shown < lines.length - 1; shown++) {
      const line = lines[shown].trim()
      if (line) console.log(`  ${new Date().toISOString().slice(11, 19)}  ${line}`)
      last = Date.now()
    }
    if (/^!\s*$/m.test(text)) break
    if (Date.now() - last > 180000) throw new Error('nothing from the machine for 3 minutes')
    await sleep(250)
  }
  const raw = ace.rx.toString('latin1')
  writeFileSync(`${base}.txt`, raw)
  const summary = summarize(name, raw, { image: cartImage(), bios: () => biosImage() })
  summary.label = label
  summary.started = started.toISOString()
  summary.finished = new Date().toISOString()
  writeFileSync(`${base}.json`, JSON.stringify(summary, null, 2) + '\n')
  const run = session.addRun({ name, label, started, summary, files: [`${base}.txt`, `${base}.json`] })
  console.log('\n' + JSON.stringify(summary, null, 2))
  console.log(`\nsaved ${base}.txt and .json; ${name}: ${run.result}, logged in Bench/LOG.md`)
} catch (error) {
  writeFileSync(`${base}.txt`, ace.rx.toString('latin1'))
  session.addRun({ name, label, started, summary: { error: error.message }, files: [`${base}.txt`] })
  throw error
} finally {
  ace.close()
}
