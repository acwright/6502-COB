#!/usr/bin/env node
// devctl: the DEV Board's agent port from the command line, a command at a time.
//
//   node devctl.mjs info                       any agent command, as typed; its answer, as JSON
//   node devctl.mjs load cart WizardsLab.crt
//   node devctl.mjs upload FILE /ROMs/NAME     a file from this Mac to the SD card
//   node devctl.mjs help                       the commands
//
// It exits 1 when the DEV answers {"ok":false,...}. The port is the board's, or
// devsim's with DEV_PORTS set to the folder `devsim --serve` made (lib/dev.mjs).
// The commands are in Firmware/DB Controller/README.md in 6502-DEV.

import { readFileSync } from 'node:fs'
import { DevAgent } from './lib/dev.mjs'

const args = process.argv.slice(2)
if (!args.length) {
  console.error('devctl COMMAND ... (devctl help lists them), or devctl upload FILE /PATH/ON/THE/CARD')
  process.exit(2)
}

const agent = DevAgent.open()
try {
  let answer
  if (args[0] === 'upload' && args.length === 3 && !/^\d+$/.test(args[1])) {
    const data = readFileSync(args[1])
    answer = await agent.upload(data, args[2], (done, total) => process.stderr.write(`\r${done} of ${total} bytes`))
    process.stderr.write('\n')
  } else {
    answer = await agent.command(args.join(' '))
  }
  console.log(JSON.stringify(answer))
  process.exitCode = answer.ok ? 0 : 1
} catch (error) {
  console.error(`devctl: ${error.message}`)
  process.exitCode = 1
} finally {
  agent.close()
}
