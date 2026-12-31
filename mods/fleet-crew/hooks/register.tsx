import { atom, read, update } from 'claude-code'
import type { CommandPresentation, EngineInterface, Register, Timer } from 'claude-code'

import { fleetScript, isFleetSafe, leavers, parseFleet, parseUsageReport, usageOf } from './crew'
import type { Include } from './crew'
import { crewTree } from './draw'
import { hasNewCall, trackNext, withTimes, worktreeOf } from './pace'
import type { Track } from './pace'
import type { Crew, Member } from '../types'

const PANE = 'fleet-crew'
const TITLE = 'Fleet crew'
const POLL_MS = 3000
// Longer apart than this and a change may be old news.
const WATCH_MS = 3 * POLL_MS
const DOCK_COLUMNS = 110
const CHECK_MS = 60_000
const RETRY_MS = 10 * CHECK_MS
const USAGE_ARGV = ['claude', '-p', '/usage', '--safe-mode', '--no-session-persistence']
const crew = atom({ plugin: 'fleet-crew', key: 'crew' } as const, { members: [], error: '' }, { shape: 'crew-2' })

const usage = atom({ plugin: 'fleet-crew', key: 'usage' } as const, { windows: [], asOf: '', forecast: null }, { shape: 'usage-2' })
// In state, not module scope: a reload must not make an old reading look fresh.
const usageReadAt = atom({ plugin: 'fleet-crew', key: 'usageReadAt' } as const, null, { shape: 'usageReadAt-1' })
const usageCheck = atom({ plugin: 'fleet-crew', key: 'usageCheck' } as const, null, { shape: 'usageCheck-1' })

const sound = atom({ plugin: 'fleet-crew', key: 'sound' } as const, true, { shape: 'sound-1' })
// In the store, so every session keeps the choice.
const SOUND_KEY = 'sound'
// The alert Windows itself uses. SystemSounds returns at once and dies with its process, hence the wait.
const WINDOWS_SOUND = ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', '[System.Media.SystemSounds]::Exclamation.Play(); Start-Sleep -Milliseconds 1200']

type Config = { include: Include; fleetCommand: string }

// Module scope is fine: a reload starts it over and the next poll refills it.
let lastCrew = ''
let tracks = new Map<string, Track>()
let lookedAt = 0
let inFlight: Promise<void> | null = null
let timer: Timer | null = null
let nextCheckAt = 0
let isChecking = false

// A forced poll (opening the pane) waits for one in flight rather than being
// dropped: that one may have skipped fleet because the pane was still closed.
async function poll($: EngineInterface, config: Config, force: boolean): Promise<void> {
  if (inFlight) {
    if (!force) return
    await inFlight.catch(() => undefined)
    return poll($, config, true)
  }
  inFlight = pollOnce($, config, force)
  try {
    await inFlight
  } finally {
    inFlight = null
  }
}

async function refreshUsage($: EngineInterface): Promise<void> {
  const { rateLimits } = await $.session.usage()
  const readAt = await read($, usageReadAt)
  const check = await read($, usageCheck)
  const now = await $.clock.now()
  const next = check && check.at > (readAt ?? 0) ? usageOf(check.limits, check.at, now) : usageOf(rateLimits, readAt, now)
  if (JSON.stringify(next) !== JSON.stringify(await read($, usage))) await update($, usage, () => next)
}

// A quiet session's own figures stand still while other agents spend, so ask
// `/usage`, which calls no model and costs no tokens.
async function checkUsage($: EngineInterface): Promise<void> {
  const now = await $.clock.now()
  const readAt = await read($, usageReadAt)
  if (isChecking || now < nextCheckAt || (readAt !== null && now - readAt < CHECK_MS)) return
  isChecking = true
  nextCheckAt = now + RETRY_MS
  try {
    const { exitCode, stdout } = await $.process.run(USAGE_ARGV, { timeoutMs: 30_000 })
    const limits = exitCode === 0 ? parseUsageReport(stdout, now) : []
    if (limits.length === 0) return
    nextCheckAt = now + CHECK_MS
    await update($, usageCheck, () => ({ limits, at: now }))
    await refreshUsage($)
  } finally {
    isChecking = false
  }
}

async function scriptPath($: EngineInterface, config: Config): Promise<string> {
  return fleetScript(config.fleetCommand, {
    home: (await $.env.get('HOME')) ?? '',
    dotfiles: (await $.env.get('DOTFILES_DIR')) ?? '',
  })
}

const isSoundOn = async ($: EngineInterface): Promise<boolean> => (await $.store.get(SOUND_KEY)) !== false

// tmux swallows a bell unless it is told not to, and Claude Code finds no way to
// notify inside tmux, so on WSL Windows plays its own alert.
async function ring($: EngineInterface): Promise<void> {
  if (await $.env.get('WSL_DISTRO_NAME')) await $.process.run(WINDOWS_SOUND, { timeoutMs: 10_000 })
  else await $.ui.notify('An agent needs you', { title: TITLE })
}

async function setSound($: EngineInterface, isOn: boolean): Promise<void> {
  await $.store.set(SOUND_KEY, isOn)
  await update($, sound, () => isOn)
  // Heard at once, so the person knows what to listen for.
  if (isOn) void ring($).catch(() => undefined)
}

// The id comes from the drawing, so it only picks from the crew on show.
async function jumpTo($: EngineInterface, config: Config, id: unknown): Promise<void> {
  const member = (await read($, crew)).members.find(m => m.id === id)
  if (!member || !isFleetSafe(member)) return
  if (!(await $.env.get('TMUX'))) {
    $.ui.toast(`Not inside tmux. In a terminal, run: fleet attach ${member.name}`)
    return
  }
  const { exitCode, stderr } = await $.process.run([await scriptPath($, config), 'attach', member.name], { timeoutMs: 10_000 })
  if (exitCode !== 0) $.ui.toast(stderr.trim().split('\n')[0]?.slice(0, 200) || `fleet attach ${member.name} failed`)
}

// fleet does not say when an agent started. Git writes the worktree's `.git`
// file once, as `fleet new` makes it, so its age is the agent's.
async function madeAt($: EngineInterface, cwd: string): Promise<number | null> {
  const root = worktreeOf(cwd)
  if (root === null) return null
  const stat = await $.fs.stat(`${root}/.git`).catch(() => null)
  return stat?.kind === 'file' ? stat.mtimeMs : null
}

async function timed($: EngineInterface, members: readonly Member[], now: number): Promise<Member[]> {
  const next = new Map<string, Track>()
  const shown = await Promise.all(
    members.map(async m => {
      const track = trackNext(tracks.get(m.id), m, now, m.isManaged ? await madeAt($, m.cwd) : null)
      next.set(m.id, track)
      return withTimes(m, track, now)
    }),
  )
  tracks = next
  return shown
}

// Runs fleet only while the pane is open, and writes state only when its
// what it shows changed, so an idle crew redraws nothing.
async function pollOnce($: EngineInterface, config: Config, force: boolean): Promise<void> {
  if (!force && !(await $.ui.panes()).some(p => p.id === PANE)) return
  await refreshUsage($).catch(() => undefined)
  // Not awaited: it takes seconds, and the crew should not wait for it.
  if (!force) void checkUsage($).catch(() => undefined)
  const ran = await $.process.run([await scriptPath($, config), 'ls', '--json'], { timeoutMs: 10_000 }).catch((err: unknown) => ({
    exitCode: 127,
    stdout: '',
    stderr: err instanceof Error ? err.message : String(err),
  }))
  const next: Crew =
    ran.exitCode === 0
      ? parseFleet(ran.stdout, config.include)
      : { members: [], error: (ran.stderr.trim().split('\n')[0] ?? '').slice(0, 120) || `exit ${ran.exitCode}` }
  // Another session may have changed it.
  const isOn = await isSoundOn($)
  if (isOn !== (await read($, sound))) await update($, sound, () => isOn)
  if (!next.error) {
    const now = await $.clock.now()
    const isWatching = !force && now - lookedAt <= WATCH_MS
    const before = tracks
    next.members = await timed($, next.members, now)
    lookedAt = now
    if (isWatching && hasNewCall(before, next.members) && isOn) void ring($).catch(() => undefined)
  }
  const drawn = JSON.stringify(next)
  if (drawn === lastCrew) return
  lastCrew = drawn
  await update($, crew, () => next)
}

async function listLeavers($: EngineInterface, script: string): Promise<string[]> {
  const { exitCode, stdout } = await $.process.run([script, 'ls', '--json'], { timeoutMs: 10_000 })
  return exitCode === 0 ? leavers(parseFleet(stdout, 'managed').members) : []
}

// Plain `fleet rm`: the worktree and branch stay.
async function sendHome($: EngineInterface, config: Config): Promise<void> {
  // A fleet agent's own /clear must not remove it or its crewmates.
  if (await $.env.get('FLEET_AGENT')) return
  const script = await scriptPath($, config)
  const failed: string[] = []
  let gone = 0
  for (const name of await listLeavers($, script)) {
    // It may have a new prompt since the first look.
    if (!(await listLeavers($, script)).includes(name)) continue
    const ran = await $.process.run([script, 'rm', name], { timeoutMs: 10_000 }).catch(() => null)
    if (ran?.exitCode === 0) gone += 1
    else failed.push(name)
  }
  if (gone > 0) $.ui.toast(`${gone} finished ${gone === 1 ? 'agent' : 'agents'} left the crew. Worktrees and branches kept.`)
  if (failed.length > 0) $.ui.toast(`fleet rm failed: ${failed.join(', ')}`)
  if ((await $.ui.panes()).some(p => p.id === PANE)) await poll($, config, true)
}

// Above the prompt a pane gets a third of the window at most, or whatever height
// the person last dragged one to, and `rows` cannot raise either. The full seat
// can; Esc or typing returns it to its place above the prompt.
const canDock = (at: CommandPresentation | undefined): boolean => at === undefined || (at.isFullscreen && at.columns >= DOCK_COLUMNS)

async function togglePane($: EngineInterface, config: Config, at: CommandPresentation | undefined): Promise<boolean> {
  if ((await $.ui.panes()).some(p => p.id === PANE)) {
    await $.ui.close({ id: PANE })
    return false
  }
  await poll($, config, true)
  await $.ui.open({ id: PANE, title: TITLE, ...(canDock(at) ? {} : { placement: 'full' as const }) })
  return true
}

export const register: Register = (on, options) => {
  const config: Config = {
    include: options.include === 'all' ? 'all' : 'managed',
    fleetCommand: typeof options.fleetCommand === 'string' ? options.fleetCommand : '',
  }

  const isTidy = options.tidyOnClear !== false

  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await $.command.register({ name: 'crew', description: 'Show or hide the fleet crew panel; /crew sound turns its alert on or off' })
    // session.start comes again on /clear and resume in the same module:
    // one timer, and the next poll writes even if fleet's output is unchanged.
    lastCrew = ''
    nextCheckAt = 0
    timer?.cancel()
    timer = $.clock.every(POLL_MS, () => void poll($, config, false).catch(() => undefined))
    return started
  })

  on('session.end', async ($, e, next) => {
    const ended = await next(e)
    // Not awaited: /clear should not wait for fleet.
    if (e.reason === 'clear' && isTidy) void sendHome($, config).catch(() => undefined)
    return ended
  })

  on('session.measure', async ($, e, next) => {
    if (e.rateLimits.length > 0) {
      const now = await $.clock.now()
      await update($, usageReadAt, () => now)
    }
    return next(e)
  })

  on('command.run', { command: 'crew' }, async ($, e) => {
    const [word, choice] = e.args.trim().split(/\s+/)
    if (word === 'sound') {
      const isOn = choice === 'on' || (choice !== 'off' && !(await isSoundOn($)))
      await setSound($, isOn)
      return { text: isOn ? 'Sound on: you hear when an agent starts to need you, while the panel is open.' : 'Sound off.' }
    }
    const isOpen = await togglePane($, config, e.presentation)
    return { text: isOpen ? 'All hands on deck. Click an agent to open it.' : 'Crew dismissed.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const ui = $.ui.resolve(e)
    const value = await read($, crew)
    const limits = await read($, usage)
    const isOn = await read($, sound)
    const room = { cols: e.props.bodyColumns || 40, rows: e.props.scroll.bodyRows || 24 }
    if ((e.surface === 'terminal' || e.surface === 'desktop') && 'Client' in ui) {
      const { Client } = ui
      return <Client key="stage" module="./stage.tsx" props={{ crew: value, usage: limits, room, isSoundOn: isOn }} />
    }
    return crewTree(ui, value, limits, 0, room, null, null)
  })

  on('ui.message', { component: 'Pane', requestId: PANE }, async ($, e, next) => {
    const data = typeof e.data === 'object' && e.data !== null ? (e.data as { jump?: unknown; sound?: unknown }) : {}
    if (typeof data.sound === 'boolean') await setSound($, data.sound)
    if (data.jump !== undefined) await jumpTo($, config, data.jump).catch(() => $.ui.toast('fleet attach did not run'))
    return next(e)
  })
}
