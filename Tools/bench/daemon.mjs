#!/usr/bin/env node
// Holds the machine's serial port open for a whole bench session and runs programs from a queue
// through the loader cart. The loader hangs if it prints into a closed port, so a session with the
// loader cart keeps one process on the port from before power-on to the end.
//
//   node daemon.mjs [--session NAME] [--setup FILE]
//                       holds the port; everything the machine sends goes to the session's
//                       daemon-STAMP.raw, and each finished run to the session's log (lib/benchlog.mjs)
//   node daemon.mjs queue PROGRAM [--label TEXT] [--define SYM=VAL] [--image FILE] [--after-boot]
//                       adds a run; the daemon sends it at the loader's next NAK. --after-boot waits
//                       for the loader's banner first, so the run goes only to a machine just started
//
// Each finished run is saved as NAME-STAMP-LABEL.txt and .json in the session's folder, and the
// session's entry in Bench/LOG.md is rewritten. The queue is Tools/work/bench/queue/: NAME.job waits, .taken
// was sent, .done names the summary, .failed says why.

import { appendFileSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { Ace } from './lib/ace.mjs'
import { arg, biosImage, BUILD, buildPrg, sleep, stamp } from './lib/bench.mjs'
import { Session } from './lib/benchlog.mjs'
import { summarize } from './summarize.mjs'

const QUEUE = join(BUILD, 'queue')
mkdirSync(QUEUE, { recursive: true })
const LOADER = 'CART-READS LOADER'

if (process.argv[2] === 'queue') {
  const args = process.argv.slice(3)
  const job = { name: args[0], label: arg('--label', args) ?? '', define: arg('--define', args), image: arg('--image', args),
    boot: args.includes('--after-boot') }
  const file = join(QUEUE, `${Date.now()}-${job.name}.job`)
  writeFileSync(file, JSON.stringify(job))
  console.log(`queued ${file}`)
  process.exit(0)
}

const session = new Session('daemon')
const ace = Ace.open()
const rawLog = join(session.dir, `daemon-${stamp()}.raw`)
ace.stream.on('data', (chunk) => appendFileSync(rawLog, chunk))
console.log(`holding ${ace.path}; logging to ${session.dir}`)

for (;;) {
  const jobs = readdirSync(QUEUE).filter((f) => f.endsWith('.job')).sort()
  if (!jobs.length) { await sleep(500); continue }
  const jobFile = join(QUEUE, jobs[0])
  const job = JSON.parse(readFileSync(jobFile, 'utf8'))
  let started = new Date()
  try {
    const data = buildPrg(job.name, { defines: job.define ? [job.define] : [] })
    ace.drain()
    if (job.boot) {
      console.log(`${job.name} (${job.label}): waiting for the loader to start (power on or reset)`)
      await ace.waitFor(LOADER, 3600000)
    }
    console.log(`${job.name} (${job.label}): waiting for the loader's NAK`)
    await ace.waitFor((buf) => buf.includes(0x15), 3600000)
    await ace.xmodemSend(data)
    // No drain here: the program's first lines (the write check's H line) come at once.
    started = new Date()
    console.log(`${job.name}: sent at ${started.toISOString().slice(11, 19)}`)
    let last = Date.now()
    let seen = 0
    for (;;) {
      if (ace.rx.length !== seen) { seen = ace.rx.length; last = Date.now() }
      const text = ace.rx.toString('latin1')
      if (/^!\s*$/m.test(text)) break
      if (text.includes(LOADER)) throw new Error('the loader restarted during the run (a reset)')
      if (Date.now() - last > 180000) throw new Error('nothing from the machine for 3 minutes')
      await sleep(250)
    }
    const raw = ace.rx.toString('latin1')
    const base = session.base(job.name, started, job.label)
    writeFileSync(`${base}.txt`, raw)
    const summary = { ...summarize(job.name, raw, { image: job.image, bios: () => biosImage() }), label: job.label,
      started: started.toISOString(), finished: new Date().toISOString() }
    writeFileSync(`${base}.json`, JSON.stringify(summary, null, 2) + '\n')
    const run = session.addRun({ name: job.name, label: job.label, started, summary, files: [`${base}.txt`, `${base}.json`] })
    writeFileSync(jobFile.replace(/\.job$/, '.done'), `${base}.json\n`)
    console.log(`${job.name}: ${run.result}, ${base}.json`)
  } catch (error) {
    writeFileSync(jobFile.replace(/\.job$/, '.failed'), `${error.message}\n${ace.rx.toString('latin1').slice(-400)}\n`)
    session.addRun({ name: job.name, label: job.label, started, summary: { error: error.message } })
    console.log(`${job.name}: FAILED: ${error.message}`)
  }
  if (existsSync(jobFile)) renameSync(jobFile, jobFile + '.taken')
}
