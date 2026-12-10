// What the bench tools share: where things are, how a program is built, and the images the
// summaries check against. Everything is found from this file's place in Tools/bench/lib/, so the
// tools run from any of the five repositories, with no outside paths.

import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

export const LIB = dirname(fileURLToPath(import.meta.url))
export const HERE = dirname(LIB)                 // Tools/bench
export const PROGRAMS = join(HERE, 'programs')
export const REPO = resolve(HERE, '..', '..')    // the repository this copy is in
export const BUILD = join(REPO, 'Tools', 'work', 'bench')   // builds: Tools/work/ is ignored by git and by sync.py
export const KICAD = dirname(REPO)               // the folder the five repositories sit in

/** The folder of one of the five repositories, beside this one: repoDir('ACE'). */
export const repoDir = (r) => join(KICAD, `AC6502-${r}`)

/** This copy's repository: ACE, COB, DEV, KIM or VCS. */
export const THIS_REPO = /6502-([A-Z]+)$/.exec(REPO)?.[1] ?? null

export const sleep = (ms) => new Promise((done) => setTimeout(done, ms))

/** The value after a flag in argv, or undefined. */
export const arg = (name, args = process.argv) => {
  const i = args.indexOf(name)
  return i > 0 ? args[i + 1] : undefined
}

/** A timestamp for file names: 2026-11-28T14-05-09. */
export const stamp = (d = new Date()) => d.toISOString().replace(/[:.]/g, '-').slice(0, 19)

/** A run's label as it goes into a file name. */
export const slug = (s) => (s ? s.replace(/\W+/g, '_') : '')

/**
 * Builds programs/NAME.asm into Tools/work/bench/OUT.prg (OUT defaults to NAME) with the machine's
 * include and linker files, and returns the program's bytes.
 */
export function buildPrg(name, { defines = [], out = name, sub = '' } = {}) {
  const dir = join(BUILD, sub)
  mkdirSync(dir, { recursive: true })
  const prg = join(dir, `${out}.prg`)
  execFileSync('cl65', ['-t', 'none', '-C', join(LIB, 'prg.cfg'), '--asm-include-dir', LIB,
    '--asm-include-dir', PROGRAMS, ...defines.flatMap((d) => ['--asm-define', d]),
    '-g', '-Ln', join(dir, `${out}.lbl`), '-l', join(dir, `${out}.lst`), '-o', prg, join(PROGRAMS, `${name}.asm`)],
  { stdio: ['ignore', 'inherit', 'inherit'] })
  return readFileSync(prg)
}

/**
 * The machine's BIOS image, which the summaries decode ROM pages from: --bios FILE, BIOS_IMAGE,
 * or Tools/work/bench/BIOS.bin. ROM images aren't kept in git: copy the release the machine runs (from
 * AC6502-BIOS) to Tools/work/bench/BIOS.bin, or name it.
 */
export function biosImage(args = process.argv) {
  const p = arg('--bios', args) ?? process.env.BIOS_IMAGE ?? join(BUILD, 'BIOS.bin')
  if (!existsSync(p)) {
    throw new Error(`no BIOS image at ${p}: copy the machine's BIOS release to Tools/work/bench/BIOS.bin, or give --bios FILE`)
  }
  return p
}

/** The loader cart's fingerprinted image: --image FILE, or Tools/work/bench/CartReads-1M.crt (build.mjs makes it). */
export function cartImage(args = process.argv) {
  return arg('--image', args) ?? join(BUILD, 'CartReads-1M.crt')
}
