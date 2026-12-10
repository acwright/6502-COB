// The bench log, written by the tools themselves, so a session can't be run without being logged.
//
// A session is a sitting at the bench on one machine. Its log goes in the repository of that
// machine (an ACE session in AC6502-ACE, a KIM session in AC6502-KIM whatever it's built from), or,
// for a board tested on its own, in that board's repository:
//
//   Bench/logs/<date>-<session>/   every run's raw text and summary, setup.json and runs.jsonl
//   Bench/LOG.md                   one entry per session, newest first, rewritten after every run
//
// Every other repository whose board the session used gets a one-line pointer in its own
// Bench/LOG.md, under "Sessions on other machines".
//
// The runners take the same three flags:
//   --session NAME   the session's folder: logs/<today>-NAME/ (default: the program's name). A run
//                    with the same NAME on the same day joins that session.
//   --setup FILE     the session's setup, as JSON (Tools/bench/setup.example.json). Needed for the
//                    first run of a session; kept in the folder as setup.json, and read from there
//                    after. A later --setup replaces it.
//   --log-dir DIR    log somewhere other than a repository's Bench/, such as a scratch folder for a
//                    run against the emulator. DIR gets its own LOG.md and logs/.

import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, relative } from 'node:path'
import { arg, repoDir, THIS_REPO } from './bench.mjs'

export const MACHINES = { ACE: 'ACE', KIM: 'KIM', COB: 'COB', VCS: 'VCS', DEV: 'DEV' }
const GITHUB = 'https://github.com/AC6502/AC6502-'
const OTHER = '## Sessions on other machines'

const localDate = (d = new Date()) => d.toLocaleDateString('sv-SE')   // YYYY-MM-DD, the bench's own day

/** GitHub's anchor for a heading. */
export function anchor(heading) {
  return heading.toLowerCase().replace(/[^a-z0-9 _-]/g, '').replace(/ /g, '-')
}

function logHeader(repo) {
  return [`# Bench log`, '',
    `Every bench session on ${repo ? `the ${repo}` : 'this machine'}, newest first, one entry per session. Each entry gives the`,
    'machine and its boards, the parts that matter with their date codes or lots, the jumpers and switches, the clock,',
    "the ROM, the program, the result, the session's log folder, and a one-line conclusion. A session on another",
    "machine that used a board from this repository has a one-line pointer under *Sessions on other machines*.",
    '', '---', ''].join('\n')
}

/** Reads LOG.md, or starts one. */
function readLog(path, repo) {
  return existsSync(path) ? readFileSync(path, 'utf8') : logHeader(repo)
}

/** Puts a new entry above the newest one, or replaces the session's own entry in place. */
function placeEntry(text, marker, entry) {
  const at = text.indexOf(marker)
  if (at >= 0) {
    const start = text.lastIndexOf('\n## ', at) + 1
    const rest = text.slice(at)
    const ends = [rest.search(/\n## /), rest.search(/\n---\s*\n/)].filter((i) => i >= 0)
    const end = ends.length ? at + Math.min(...ends) + 1 : text.length
    return text.slice(0, start) + entry + '\n' + text.slice(end).replace(/^\n+/, '\n')
  }
  const first = text.search(/^## /m)
  if (first < 0) return text.replace(/\n*$/, '\n\n') + entry
  return text.slice(0, first) + entry + '\n' + text.slice(first)
}

/** Adds a pointer line to another repository's log, once. */
function addPointer(path, repo, marker, line) {
  let text = readLog(path, repo)
  if (text.includes(marker)) return false
  if (!text.includes(OTHER)) {
    text = text.replace(/\n*$/, '\n\n') + `${OTHER}\n\nSessions logged in another machine's repository that used a board from this one, newest first.\n\n`
  }
  const at = text.indexOf(OTHER)
  const intro = text.indexOf('\n\n', at + OTHER.length + 2)   // after the section's one-line intro
  const insert = intro >= 0 ? intro + 2 : text.length
  text = text.slice(0, insert) + `${line} ${marker}\n` + text.slice(insert)
  writeFileSync(path, text)
  return true
}

const fmt = (v) => (Array.isArray(v) ? v.join('; ') : v)

/** One run's result in a few words, from its summary. */
export function resultOf(summary) {
  if (!summary) return 'no summary'
  if (summary.error) return `error: ${summary.error}`
  if (summary.outcome && summary.outcome !== 'done') return summary.outcome
  if (typeof summary.total === 'number') return `${summary.total.toLocaleString('en-US')} failures`
  if (typeof summary.errors === 'number') return `${summary.errors.toLocaleString('en-US')} errors`
  if (typeof summary.loads === 'number') {
    return `${summary.loads} loads, ${summary.replays?.length ?? 0} replays, ${summary.errors?.length ?? 0} errors`
  }
  if (summary.clean === true) return 'clean'
  if (summary.clean === false) return 'fail'
  return 'done'
}

export class Session {
  /**
   * Opens (or starts) today's session folder. name: --session, or the program's name. Throws if a new
   * session has no setup, so nothing runs unlogged.
   */
  constructor(program, args = process.argv) {
    const name = arg('--session', args) ?? program
    const setupFile = arg('--setup', args)
    const logDir = arg('--log-dir', args)
    let setup = setupFile ? JSON.parse(readFileSync(setupFile, 'utf8')) : null
    // Where it's logged: the machine's repository, or the board's for a board tested on its own.
    const repo = arg('--repo', args) ?? setup?.repo ?? MACHINES[setup?.machine] ?? THIS_REPO
    this.root = logDir ?? join(repoDir(repo), 'Bench')
    this.repo = logDir ? null : repo
    this.date = localDate()
    this.folder = `${this.date}-${name.replace(/[^A-Za-z0-9._-]+/g, '-')}`
    this.dir = join(this.root, 'logs', this.folder)
    const saved = join(this.dir, 'setup.json')
    if (!setup && existsSync(saved)) setup = JSON.parse(readFileSync(saved, 'utf8'))
    if (!setup) {
      throw new Error(`a new session needs --setup FILE: what machine, boards, parts, jumpers, clock and ROM it runs on ` +
        `(Tools/bench/setup.example.json). It is logged in ${relative(process.cwd(), this.dir) || this.dir}`)
    }
    this.setup = setup
    mkdirSync(this.dir, { recursive: true })
    const isNew = !existsSync(saved)
    writeFileSync(saved, JSON.stringify(setup, null, 2) + '\n')
    this.marker = `<!-- bench session: logs/${this.folder}/ -->`
    if (isNew) this.pointers()
    this.write()
  }

  /** The base path for a run's files: logs/<folder>/NAME-STAMP-LABEL. */
  base(name, started, label) {
    const s = started.toISOString().replace(/[:.]/g, '-').slice(0, 19)
    return join(this.dir, `${name}-${s}${label ? '-' + label.replace(/\W+/g, '_') : ''}`)
  }

  /** Records a finished run and rewrites the session's entry. */
  addRun({ name, label = '', started, finished = new Date(), summary, files = [] }) {
    const run = { name, label, started: started.toISOString?.() ?? started, finished: finished.toISOString?.() ?? finished,
      result: resultOf(summary), files: files.map((f) => relative(this.dir, f)) }
    appendFileSync(join(this.dir, 'runs.jsonl'), JSON.stringify(run) + '\n')
    this.write()
    return run
  }

  runs() {
    const p = join(this.dir, 'runs.jsonl')
    return existsSync(p) ? readFileSync(p, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []
  }

  heading() {
    return `## ${this.date} · ${this.setup.title ?? this.folder.slice(11)}`
  }

  entry() {
    const s = this.setup
    const boards = (s.boards ?? []).map((b) => `the ${b.board} Rev ${b.rev}${b.repo && b.repo !== this.repo ? ` (AC6502-${b.repo})` : ''}${b.note ? `, ${b.note}` : ''}`)
    const lines = [this.heading(), this.marker, '']
    const field = (k, v) => { if (v !== undefined && v !== null && v !== '') lines.push(`- **${k}:** ${fmt(v)}`) }
    field('Machine', s.machine && boards.length ? `${s.machine}: ${boards.join('; ')}` : s.machine ?? boards.join('; '))
    field('Parts', s.parts)
    field('Supply', s.supply)
    field('Jumpers and switches', s.jumpers)
    field('Clock', s.clock)
    field('ROM', s.rom)
    const runs = this.runs()
    const by = new Map()
    for (const r of runs) {
      const k = r.name
      if (!by.has(k)) by.set(k, [])
      by.get(k).push(r)
    }
    field('Program', [...by.keys()].map((k) => `\`${k}\``).join(', ') || '(none yet)')
    if (runs.length) {
      lines.push('- **Result**, run by run in order:')
      for (const [k, rs] of by) {
        lines.push(`  - \`${k}\` ×${rs.length}: ${rs.map((r) => (r.label ? `${r.result} (${r.label})` : r.result)).join(', ')}`)
      }
    } else {
      field('Result', '(no run finished yet)')
    }
    field('Log', `[\`logs/${this.folder}/\`](logs/${this.folder}/)`)
    field('Conclusion', s.conclusion ?? '(to be written)')
    return lines.join('\n') + '\n'
  }

  write() {
    const path = join(this.root, 'LOG.md')
    mkdirSync(this.root, { recursive: true })
    writeFileSync(path, placeEntry(readLog(path, this.repo), this.marker, this.entry()))
  }

  /** A one-line pointer in the log of every other repository whose board the session used. */
  pointers() {
    if (!this.repo) return
    const link = `${GITHUB}${this.repo}/blob/main/Bench/LOG.md#${anchor(this.heading().slice(3))}`
    const title = this.setup.title ?? this.folder.slice(11)
    const others = new Map()
    for (const b of this.setup.boards ?? []) {
      if (b.repo && b.repo !== this.repo) others.set(b.repo, [...(others.get(b.repo) ?? []), `${b.board} Rev ${b.rev}`])
    }
    for (const [r, names] of others) {
      const path = join(repoDir(r), 'Bench', 'LOG.md')
      if (!existsSync(repoDir(r))) continue
      mkdirSync(join(repoDir(r), 'Bench'), { recursive: true })
      addPointer(path, r, `<!-- pointer: AC6502-${this.repo} logs/${this.folder}/ -->`,
        `- **${this.date} · ${names.join(', ')}:** used on the ${this.setup.machine ?? this.repo} for "${title}". See AC6502-${this.repo} [\`Bench/LOG.md\`](${link}).`)
    }
  }
}
