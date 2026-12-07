// The DEV Board's three USB serial ports, from the Mac, and its agent port: one
// line in, one line of JSON out. Its firmware's README lists the commands.
//
// The ports, in this order of looking:
//   DEV_PORTS   a folder holding links named menu, console and agent: what
//               `devsim --serve FOLDER` makes, so the tools reach devsim as they
//               would the board
//   the Teensy  its three /dev/cu.usbmodem* ports, which share a name but for
//               the last digit: the menu, the console and the agent, in order
//
// The console is the AC6502's own, as an ACE's serial port: lib/ace.mjs takes it
// as ACE_PORT, or from DEV_PORTS when that is set.
//
// Like lib/ace.mjs, no serialport dependency: the tty is opened non-blocking,
// set raw with stty, and read through Node's tty stream on its descriptor.

import { execFileSync } from 'node:child_process'
import { constants, existsSync, openSync, readdirSync, writeSync } from 'node:fs'
import { join } from 'node:path'
import { ReadStream } from 'node:tty'

export class DevError extends Error {}

const crcTable = Array.from({ length: 256 }, (_, n) => {
  let c = n
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
  return c >>> 0
})

/** CRC-32, as the firmware checks an upload. */
export function crc32(bytes) {
  let c = 0xffffffff
  for (const b of bytes) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}

/** { menu, console, agent }, or null if there is no DEV to be found. */
export function devPorts() {
  if (process.env.DEV_PORTS) {
    const dir = process.env.DEV_PORTS
    const ports = { menu: join(dir, 'menu'), console: join(dir, 'console'), agent: join(dir, 'agent') }
    return Object.values(ports).every((p) => existsSync(p)) ? ports : null
  }
  const modems = readdirSync('/dev').filter((name) => name.startsWith('cu.usbmodem')).sort()
  const groups = new Map()
  for (const name of modems) {
    const stem = name.slice(0, -1)
    groups.set(stem, [...(groups.get(stem) ?? []), `/dev/${name}`])
  }
  const triple = [...groups.values()].find((g) => g.length === 3)
  return triple ? { menu: triple[0], console: triple[1], agent: triple[2] } : null
}

/** One of the DEV's ports, raw, as lines or bytes. */
export class DevPort {
  constructor(path) {
    this.path = path
    this.fd = openSync(path, constants.O_RDWR | constants.O_NOCTTY | constants.O_NONBLOCK)
    execFileSync('stty', ['-f', path, '19200', 'raw', '-echo', '-crtscts', 'clocal', 'cs8', '-cstopb', '-parenb'])
    this.rx = Buffer.alloc(0)
    this.waiters = new Set()
    this.stream = new ReadStream(this.fd)
    this.stream.on('data', (chunk) => {
      this.rx = Buffer.concat([this.rx, chunk])
      for (const wake of this.waiters) wake()
    })
    this.stream.on('error', () => {})
  }

  close() {
    this.stream.destroy()
  }

  drain() {
    this.rx = Buffer.alloc(0)
  }

  write(bytes) {
    const data = typeof bytes === 'string' ? Buffer.from(bytes, 'latin1') : Buffer.from(bytes)
    for (let at = 0; at < data.length; ) {
      try {
        at += writeSync(this.fd, data, at, data.length - at)
      } catch (error) {
        if (error.code !== 'EAGAIN') throw error
      }
    }
  }

  /** Waits until `take(buffer)` returns something other than undefined, and returns it. */
  async waitFor(take, timeoutMs = 5000) {
    const found = take(this.rx)
    if (found !== undefined) return found
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.waiters.delete(wake)
        reject(new DevError(`nothing from ${this.path} for ${timeoutMs / 1000} s`))
      }, timeoutMs)
      const wake = () => {
        const result = take(this.rx)
        if (result === undefined) return
        clearTimeout(timer)
        this.waiters.delete(wake)
        resolve(result)
      }
      this.waiters.add(wake)
    })
  }

  /** The next line, without its end. */
  async line(timeoutMs = 5000) {
    return this.waitFor((buf) => {
      const end = buf.indexOf(0x0a)
      if (end < 0) return undefined
      const text = buf.subarray(0, end).toString('latin1').replace(/\r$/, '')
      this.rx = buf.subarray(end + 1)
      return text
    }, timeoutMs)
  }
}

/** The agent port. */
export class DevAgent {
  static open(path = devPorts()?.agent) {
    if (!path) throw new DevError('no DEV found: plug the DEV Board in, or set DEV_PORTS to a devsim --serve folder')
    return new DevAgent(path)
  }

  constructor(path) {
    this.port = new DevPort(path)
  }

  close() {
    this.port.close()
  }

  /** One command: its answer, parsed. A step at 1 Hz takes seconds, so the wait is long. */
  async command(line, timeoutMs = 30000) {
    this.port.drain()
    this.port.write(`${line}\n`)
    const answer = await this.port.line(timeoutMs)
    try {
      return JSON.parse(answer)
    } catch {
      throw new DevError(`not JSON from the agent port: ${answer}`)
    }
  }

  /** Like command(), but throws when the DEV says no. */
  async must(line, timeoutMs) {
    const answer = await this.command(line, timeoutMs)
    if (!answer.ok) throw new DevError(`${line.split(' ')[0]}: ${answer.message}`)
    return answer
  }

  /** A file to the SD card, in pieces of 256 bytes, checked whole before it replaces anything. */
  async upload(data, path, onPiece) {
    await this.must(`upload ${data.length} ${crc32(data).toString(16).padStart(8, '0')} ${path}`)
    try {
      for (let at = 0; at < data.length; at += 256) {
        await this.must(`data ${at} ${data.subarray(at, at + 256).toString('hex').toUpperCase()}`)
        onPiece?.(Math.min(at + 256, data.length), data.length)
      }
      return await this.must('end')
    } catch (error) {
      await this.command('cancel').catch(() => {})
      throw error
    }
  }
}
