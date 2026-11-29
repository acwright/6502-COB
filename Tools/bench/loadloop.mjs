#!/usr/bin/env node
// XMODEM loads, over and over: LOADs and RUNs programs/nop.asm, with the same after-load watch
// acectl uses (lib/ace.mjs watchForReplay), and counts the loads that fail and the times old input
// is replayed. Written for a serial fault once seen at 2 MHz under BIOS 1.6, closed when 100 loads
// showed none.
//
//   node loadloop.mjs [--loads N] [--label TEXT] [--enter] [--session NAME] [--setup FILE]
//
// The machine must be at BASIC's prompt with no cart. --enter first sends a Return, for BIOS 1.6's
// splash. The result goes to the session's log folder as loadloop-STAMP-LABEL.json, rewritten after
// every load, and into Bench/LOG.md at the end.

import { writeFileSync } from 'node:fs'
import { Ace } from './lib/ace.mjs'
import { arg, buildPrg, sleep } from './lib/bench.mjs'
import { Session } from './lib/benchlog.mjs'

const loads = Number(arg('--loads') ?? 100)
const label = arg('--label') ?? ''
const session = new Session('loadloop')
const data = new Uint8Array(buildPrg('nop'))

const ace = Ace.open()
const started = new Date()
const out = `${session.base('loadloop', started, label)}.json`
const result = { label, loads: 0, errors: [], replays: [], started: started.toISOString() }
const save = () => writeFileSync(out, JSON.stringify({ ...result, replays: ace.replays, finished: new Date().toISOString() }, null, 2) + '\n')

try {
  if (process.argv.includes('--enter')) { ace.write('\r'); await sleep(3000) }
  for (let i = 1; i <= loads; i++) {
    const before = ace.replays.length
    try {
      await ace.load(data)
      ace.write('RUN\r')
      await sleep(1000)
      await ace.watchForReplay()
      result.loads = i
    } catch (error) {
      result.errors.push({ load: i, at: new Date().toISOString(), error: error.message })
      ace.write([0x18, 0x18, 0x18])                // CAN, in case a transfer is still open
      await sleep(3000)
      ace.write('\r')
      await sleep(1000)
    }
    const flag = ace.replays.length > before ? ' REPLAY' : ''
    console.log(`load ${i}/${loads}: replays ${ace.replays.length}, errors ${result.errors.length}${flag}`)
    save()
  }
} finally {
  save()
  session.addRun({ name: 'loadloop', label, started, summary: { ...result, replays: ace.replays }, files: [out] })
  ace.close()
}
console.log(`saved ${out}`)
