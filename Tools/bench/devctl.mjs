#!/usr/bin/env node
// devctl: the DEV Board's agent port from the command line, a command at a time.
//
//   node devctl.mjs info                       any agent command, as typed; its answer, as JSON
//   node devctl.mjs load cart WizardsLab.crt
//   node devctl.mjs upload FILE /ROMs/NAME     a file from this Mac to the SD card
//   node devctl.mjs help                       the commands
//   node devctl.mjs --net info                 the same over the network
//   node devctl.mjs --net=192.168.1.5 info     ... at that address (host or host:port)
//
// It exits 1 when the DEV answers {"ok":false,...}. The port is the board's, or
// devsim's with DEV_PORTS set to the folder `devsim --serve` made. With --net
// and no address, DEV_NET or devsim's own is used (lib/dev.mjs).
// The commands are in Firmware/DB Controller/README.md in AC6502-DEV.

import { readFileSync } from 'node:fs'
import { DevAgent, DevNet } from './lib/dev.mjs'

let args = process.argv.slice(2)
const net = args.find((a) => a === '--net' || a.startsWith('--net='))
args = args.filter((a) => a !== net)
if (!args.length) {
  console.error('devctl [--net[=HOST[:PORT]]] COMMAND ... (devctl help lists them), or devctl upload FILE /PATH/ON/THE/CARD')
  process.exit(2)
}

let agent
try {
  agent = net ? DevNet.open(net.split('=')[1] || undefined) : DevAgent.open()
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
  agent?.close()
}
