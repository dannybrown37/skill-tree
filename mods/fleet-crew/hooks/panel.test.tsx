import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { On } from 'claude-code'

const PANE = {
  plugin: 'fleet-crew',
  component: 'Pane',
  requestId: 'fleet-crew',
  props: { title: 'Fleet crew', isFocused: false, bodyColumns: 60, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
} as const

const ROWS = [
  {
    name: 'bike-endless',
    kind: 'claude',
    state: 'working',
    managed: true,
    where: 'fleet',
    cwd: '/home/danny/projects/the-letter-station-worktrees/bike-endless',
    message: 'Make the bike ride endless',
    steps: { done: 3, total: 5, note: 'track gen' },
  },
  {
    name: 'https-serve',
    kind: 'claude',
    state: 'waiting',
    managed: true,
    where: 'fleet',
    cwd: '/home/danny/projects/homestead-hq-worktrees/https-serve',
    message: 'Serve over https',
    steps: null,
  },
]

type World = { stuck?: string; wakes?: string; store?: Record<string, boolean>; env?: Record<string, string>; sounds?: number; jumps?: string[][]; jumpFails?: string; madeAt?: number;  placement?: string | undefined; runs: string[][]; checks: string[][]; report: string; out: { stdout: string; exitCode: number; stderr: string }; panes: string[]; slowPanes?: boolean }

async function boot($: Engine, on: On, world: World) {
  const clock = mock.clock(on, { now: 0 })
  mock.env(on, { HOME: '/h', DOTFILES_DIR: '/d', WSL_DISTRO_NAME: 'Debian', TMUX: '/tmp/tmux,1,0', ...world.env })
  if (world.store) on('store.get', (_$, e) => ({ value: world.store?.[e.key] }) as never)
  else mock.store(on)
  on('command.register', () => ({ value: { command: 'crew' } }))
  on('ui.panes', async () => {
    const shown = world.panes.map(id => ({ id }))
    if (world.slowPanes) {
      world.slowPanes = false
      await clock.sleep(500)
    }
    return { value: shown } as never
  })
  on('ui.open', (_$, e) => {
    world.panes.push(e.id)
    world.placement = e.placement
    return { value: { isPlaced: true } }
  })
  on('ui.close', (_$, e) => {
    world.panes = world.panes.filter(id => id !== e.id)
    return { value: undefined } as never
  })
  on('process.run', (_$, e) => {
    if (e.argv[0] === 'claude') {
      world.checks.push([...e.argv])
      return { value: { stdout: world.report, stderr: '', exitCode: 0, isStdoutTruncated: false, isStderrTruncated: false } }
    }
    if (e.argv[0] === 'powershell.exe') {
      world.sounds = (world.sounds ?? 0) + 1
      return { value: { stdout: '', stderr: '', exitCode: 0, isStdoutTruncated: false, isStderrTruncated: false } }
    }
    if (e.argv[1] === 'attach') {
      world.jumps = [...(world.jumps ?? []), [...e.argv]]
      return { value: { stdout: '', stderr: world.jumpFails ?? '', exitCode: world.jumpFails ? 1 : 0, isStdoutTruncated: false, isStderrTruncated: false } }
    }
    world.runs.push([...e.argv])
    if (e.argv[1] === 'rm') {
      if (world.wakes) world.out.stdout = world.out.stdout.replace(`"name":"${world.wakes}","kind":"claude","state":"idle"`, `"name":"${world.wakes}","kind":"claude","state":"working"`)
      const isStuck = e.argv[2] === world.stuck
      return { value: { stdout: '', stderr: '', exitCode: isStuck ? 1 : 0, isStdoutTruncated: false, isStderrTruncated: false } }
    }
    return { value: { ...world.out, isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('fs.stat', (_$, e) => {
    if (world.madeAt === undefined || !e.path.endsWith('/.git')) throw new Error('fs.stat failed: ENOENT')
    return { value: { kind: 'file', size: 1, mtimeMs: world.madeAt, isLink: false, version: '1' } } as never
  })
  on('session.start', (_$, e) => ({ cwd: e.cwd }) as never)
  await $.session.start({ source: 'startup', cwd: '/', surface: 'terminal', isInteractive: true } as never)
  return clock
}

const fresh = (): World => ({ runs: [], checks: [], report: '', out: { stdout: JSON.stringify(ROWS), exitCode: 0, stderr: '' }, panes: [] })

test('/crew opens the panel after one fleet poll, and closes it again', async ($, on) => {
  const world = fresh()
  await boot($, on, world)
  expect(await $.command.run({ command: 'crew', args: '' } as never)).toMatchObject({ text: 'All hands on deck. Click an agent to open it.' })
  expect(world.panes).toEqual(['fleet-crew'])
  expect(world.runs).toEqual([['/d/scripts/fleet.sh', 'ls', '--json']])
  expect(await $.command.run({ command: 'crew', args: '' } as never)).toMatchObject({ text: 'Crew dismissed.' })
  expect(world.panes).toEqual([])
})

const seats: [string, { isFullscreen: boolean; columns: number }, string | undefined][] = [
  ['docked, it is already as tall as the window', { isFullscreen: true, columns: 110 }, undefined],
  ['too narrow to dock, it asks for the whole window', { isFullscreen: true, columns: 109 }, 'full'],
  ['off fullscreen nothing docks, so it asks too', { isFullscreen: false, columns: 200 }, 'full'],
]
for (const [name, presentation, placement] of seats) {
  test(name, async ($, on) => {
    const world = fresh()
    await boot($, on, world)
    await $.command.run({ command: 'crew', args: '', presentation } as never)
    expect(world.placement).toBe(placement)
  })
}

test('polls every 3s only while the panel is open', async ($, on) => {
  const world = fresh()
  const clock = await boot($, on, world)
  await clock.advance(9000)
  expect(world.runs).toHaveLength(0)
  await $.command.run({ command: 'crew', args: '' } as never)
  await clock.advance(9000)
  expect(world.runs).toHaveLength(4)
})

test('a second session.start (/clear, resume) keeps one poll timer, not two', async ($, on) => {
  const world = fresh()
  const clock = await boot($, on, world)
  await $.session.start({ source: 'clear', cwd: '/', surface: 'terminal', isInteractive: true } as never)
  await $.command.run({ command: 'crew', args: '' } as never)
  await clock.advance(9000)
  expect(world.runs).toHaveLength(4)
})

test('a second session.start refills the crew even when fleet prints the same thing', async ($, on) => {
  const world = fresh()
  let writes = 0
  on('state.set', (_$, e, next) => {
    writes += 1
    return next(e)
  })
  const clock = await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const opened = writes
  await $.session.start({ source: 'clear', cwd: '/', surface: 'terminal', isInteractive: true } as never)
  await clock.advance(3000)
  expect(writes).toBe(opened + 1)
})

test('/crew during an in-flight clock poll still loads the crew before opening', async ($, on) => {
  const world = fresh()
  const clock = await boot($, on, world)
  world.slowPanes = true
  await clock.advance(3000)
  const ran = $.command.run({ command: 'crew', args: '' } as never)
  await clock.advance(500)
  await ran
  expect(world.runs).toHaveLength(1)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: 'https-serve', in: 'stage' })).toBeDefined()
  await ui.unmount()
})

for (const surface of ['terminal', 'desktop'] as const) {
  test(`${surface}: each agent is a character with its quip and step bar`, async ($, on) => {
    const world = fresh()
    await boot($, on, world)
    await $.command.run({ command: 'crew', args: '' } as never)
    const ui = await $.ui.mount({ ...PANE, surface })
    const scope = { in: 'stage' }
    expect(await ui.find({ type: 'Text', text: 'https-serve', ...scope })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /bike-endless/, ...scope })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'track gen', ...scope })).toBeDefined()
    // No steps: the brief stands in for the bar.
    expect(await ui.find({ type: 'Text', text: 'Serve over https', ...scope })).toBeDefined()
    // The waiting crab holds up its ? bubble.
    expect(await ui.find({ type: 'Text', text: /\?/, ...scope })).toBeDefined()
    await ui.unmount()
  })

  test(`${surface}: the crew animates, and holds still under reduced motion`, async ($, on) => {
    const world = fresh()
    await boot($, on, world)
    await $.command.run({ command: 'crew', args: '' } as never)
    const ui = await $.ui.mount({ ...PANE, surface })
    const frame = async () => JSON.stringify(await ui.drawn({ in: 'stage' }))
    const first = await frame()
    await ui.advance(400)
    expect(await frame()).not.toBe(first)

    await ui.setMotionReduced(true)
    const still = await frame()
    await ui.advance(4000)
    expect(await frame()).toBe(still)
    await ui.unmount()
  })
}

const agent = (name: string, state: string, steps: unknown) => ({ ...ROWS[0], name, state, steps, message: 'brief' })
const CROWD = [
  agent('needs-an-answer', 'waiting', { done: 1, total: 4, note: 'which port?' }),
  ...Array.from({ length: 6 }, (_, i) => agent(`busy-agent-${i}`, 'working', { done: i, total: 7, note: 'tests' })),
  ...Array.from({ length: 7 }, (_, i) => agent(`done-agent-${i}`, 'idle', { done: 5, total: 5, note: 'PR open' })),
  agent('sleepy-agent', 'idle', null),
]

for (const surface of ['terminal', 'desktop'] as const) {
  test(`${surface}: 15 agents in a short pane are a row each, whole names, the done folded`, async ($, on) => {
    const world = fresh()
    world.out.stdout = JSON.stringify(CROWD)
    await boot($, on, world)
    await $.command.run({ command: 'crew', args: '' } as never)
    const props = { ...PANE.props, placement: 'inline', scroll: { offset: 0, bodyRows: 10 } } as const
    const ui = await $.ui.mount({ ...PANE, props, surface })
    const scope = { in: 'stage' }
    for (const { name } of CROWD.filter(a => !a.name.startsWith('done'))) {
      expect(await ui.find({ type: 'Text', text: name, ...scope })).toBeDefined()
    }
    expect(await ui.find({ type: 'Text', text: '? needs you', ...scope })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^█+[▏▎▍▌▋▊▉]? *3\/7/, ...scope })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '7 done', ...scope })).toBeDefined()

    const frame = async () => JSON.stringify(await ui.drawn(scope))
    const first = await frame()
    await ui.advance(400)
    expect(await frame()).not.toBe(first)
    await ui.setMotionReduced(true)
    const still = await frame()
    await ui.advance(4000)
    expect(await frame()).toBe(still)
    await ui.unmount()
  })
}

test('a pane kept at 3 rows still shows every active agent, moving unless motion is reduced', async ($, on) => {
  const world = fresh()
  world.out.stdout = JSON.stringify(CROWD)
  await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const props = { ...PANE.props, bodyColumns: 71, placement: 'inline', scroll: { offset: 0, bodyRows: 3 } } as const
  const ui = await $.ui.mount({ ...PANE, props, surface: 'terminal' })
  const scope = { in: 'stage' }
  for (const { name } of CROWD.filter(a => a.state !== 'idle')) {
    expect(await ui.find({ type: 'Text', text: new RegExp(name), ...scope })).toBeDefined()
  }
  const frame = async () => JSON.stringify(await ui.drawn(scope))
  const first = await frame()
  await ui.advance(400)
  expect(await frame()).not.toBe(first)
  await ui.setMotionReduced(true)
  expect(await frame()).toBe(first)
  await ui.unmount()
})

test('unchanged fleet output writes nothing; changed output redraws', async ($, on) => {
  const world = fresh()
  let writes = 0
  on('state.set', (_$, e, next) => {
    writes += 1
    return next(e)
  })
  const clock = await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const opened = writes
  await clock.advance(6000)
  expect(writes).toBe(opened)
  world.out = { ...world.out, stdout: JSON.stringify([{ ...ROWS[0], state: 'idle', steps: { done: 5, total: 5 } }]) }
  await clock.advance(3000)
  expect(writes).toBe(opened + 1)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /✓ done/, in: 'stage' })).toBeDefined()
  await ui.unmount()
})

test('times: from the worktree, then left at the pace of the steps', async ($, on) => {
  const world = { ...fresh(), madeAt: 0 }
  const clock = await boot($, on, world)
  await clock.advance(30 * 60_000)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const scope = { in: 'stage' }
  expect(await ui.find({ type: 'Text', text: /^30m$/, ...scope })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /3\/5 · ≈ 20m left/, ...scope })).toBeDefined()
  world.out = { ...world.out, stdout: JSON.stringify([{ ...ROWS[0], steps: { done: 4, total: 5, note: 'track gen' } }]) }
  await clock.advance(3000)
  expect(await ui.find({ type: 'Text', text: /4\/5 · ≈ 8m left/, ...scope })).toBeDefined()
  await clock.advance(4 * 60_000)
  expect(await ui.find({ type: 'Text', text: /4\/5 · ≈ 4m left/, ...scope })).toBeDefined()
  await ui.unmount()
})

test('an agent that stalls loses its time left, also when its last step was never seen', async ($, on) => {
  const world = { ...fresh(), madeAt: 0 }
  const clock = await boot($, on, world)
  await clock.advance(30 * 60_000)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const left = () => ui.find({ type: 'Text', text: /≈ .* left/, in: 'stage' })
  expect(await left()).toBeDefined()
  await clock.advance(21 * 60_000)
  expect(await left()).toBeUndefined()
  await ui.unmount()
})

test('without a worktree the time counts from first sight, and no time left is guessed', async ($, on) => {
  const world = fresh()
  const clock = await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  await clock.advance(5 * 60_000)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: '5m+', in: 'stage' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /left/, in: 'stage' })).toBeUndefined()
  await ui.unmount()
})

test('a fleet failure shows as a line, not a crash', async ($, on) => {
  const world = fresh()
  world.out = { stdout: '', exitCode: 1, stderr: 'fleet: error: tmux not running\n' }
  await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /can't reach fleet: fleet: error: tmux not running/, in: 'stage' })).toBeDefined()
  await ui.unmount()
})

test('include=all brings unmanaged sessions aboard', { options: { include: 'all' } }, async ($, on) => {
  const world = fresh()
  world.out.stdout = JSON.stringify([...ROWS, { ...ROWS[0], name: 'tarn', managed: false, cwd: '/home/danny/projects/tarn' }])
  await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /^tarn/, in: 'stage' })).toBeDefined()
  await ui.unmount()
})

for (const surface of ['vscode', 'mobile'] as const) {
  test(`${surface}: no Client there, so a still frame`, async ($, on) => {
    const world = fresh()
    await boot($, on, world)
    await $.command.run({ command: 'crew', args: '' } as never)
    const ui = await $.ui.mount({ ...PANE, surface })
    expect(await ui.find({ type: 'Text', text: /bike-endless/ })).toBeDefined()
    await ui.unmount()
  })
}

const HOUR = 3_600_000
const LIMITS = [
  { kind: 'five_hour', percentUsed: 72, resetsAt: new Date(3 * HOUR).toISOString() },
  { kind: 'seven_day', percentUsed: 41, resetsAt: new Date(72 * HOUR).toISOString() },
]
const measured = (rateLimits: typeof LIMITS) => ({ context: {}, rateLimits, changed: ['rateLimits'] }) as never

test('the top line shows the 5-hour and weekly limits, and goes when there is no reading', async ($, on) => {
  const world = fresh()
  let rateLimits = LIMITS
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits } }) as never)
  const clock = await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const props = { ...PANE.props, bodyColumns: 90 } as const
  const ui = await $.ui.mount({ ...PANE, props, surface: 'terminal' })
  const line = () => ui.find({ type: 'Text', text: /^5h ███████▎ {3}72% · resets .+ {3}week ████▏ {6}41% · resets \w{3}$/, in: 'stage' })
  expect(await line()).toBeDefined()
  rateLimits = []
  await clock.advance(3000)
  expect(await ui.find({ type: 'Text', text: /resets/, in: 'stage' })).toBeUndefined()
  await ui.unmount()
})

test('the limit forecast stands beside fresh figures and goes with old ones', async ($, on) => {
  const world = fresh()
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: LIMITS } }) as never)
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  const clock = await boot($, on, world)
  await $.session.measure(measured(LIMITS))
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, props: { ...PANE.props, bodyColumns: 100 }, surface: 'terminal' })
  const forecast = () => ui.find({ type: 'Text', text: /5h full in ≈ 45m/, in: 'stage' })
  expect(await forecast()).toBeDefined()
  await clock.advance(6 * 60_000)
  expect(await forecast()).toBeUndefined()
  await ui.unmount()
})

test('an old reading says when it is from', async ($, on) => {
  const world = fresh()
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: LIMITS } }) as never)
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  const clock = await boot($, on, world)
  await $.session.measure(measured(LIMITS))
  await $.command.run({ command: 'crew', args: '' } as never)
  const props = { ...PANE.props, bodyColumns: 100 } as const
  const ui = await $.ui.mount({ ...PANE, props, surface: 'terminal' })
  const age = () => ui.find({ type: 'Text', text: /as of \d/, in: 'stage' })
  expect(await age()).toBeUndefined()
  await clock.advance(6 * 60_000)
  expect(await age()).toBeDefined()
  await $.session.measure(measured(LIMITS))
  await clock.advance(3000)
  expect(await age()).toBeUndefined()
  await ui.unmount()
})

test('the time of a reading is kept in state, so a mod reload cannot pass an old one off as fresh', async ($, on) => {
  const kept: unknown[] = []
  on('state.set', (_$, e, next) => {
    kept.push(e)
    return next(e)
  })
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  const clock = await boot($, on, fresh())
  await clock.advance(1000)
  await $.session.measure(measured([]))
  expect(kept).toHaveLength(0)
  await $.session.measure(measured(LIMITS))
  expect(JSON.stringify(kept)).toMatch(/usageReadAt.*1000/)
})

test('a failed usage read still shows the crew', async ($, on) => {
  const world = fresh()
  on('session.usage', () => {
    throw new Error('no usage')
  })
  await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: 'https-serve', in: 'stage' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /resets/, in: 'stage' })).toBeUndefined()
  await ui.unmount()
})

const REPORT = 'Current session: 88% used · 2h of 5h · resets Jan 1, 11pm (UTC)\nCurrent week (all models): 91% used · resets Jan 3, 2am (UTC)\n'

test('a quiet chat asks /usage once a minute, only while the panel is open, and shows the answer', async ($, on) => {
  const world = { ...fresh(), report: REPORT }
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: LIMITS } }) as never)
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  const clock = await boot($, on, world)
  await $.session.measure(measured(LIMITS))
  await clock.advance(120_000)
  expect(world.checks).toHaveLength(0)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, props: { ...PANE.props, bodyColumns: 100 }, surface: 'terminal' })
  await clock.advance(6000)
  expect(world.checks).toEqual([['claude', '-p', '/usage', '--safe-mode', '--no-session-persistence']])
  expect(await ui.find({ type: 'Text', text: /^5h .*88%.*week .*91%/, in: 'stage' })).toBeDefined()
  await clock.advance(60_000)
  expect(world.checks).toHaveLength(2)
  await $.command.run({ command: 'crew', args: '' } as never)
  await clock.advance(180_000)
  expect(world.checks).toHaveLength(2)
  await ui.unmount()
})

test("the chat's own newer reading wins, and holds off the next check", async ($, on) => {
  const world = { ...fresh(), report: REPORT }
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: LIMITS } }) as never)
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  const clock = await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  await clock.advance(6000)
  expect(world.checks).toHaveLength(1)
  const ui = await $.ui.mount({ ...PANE, props: { ...PANE.props, bodyColumns: 100 }, surface: 'terminal' })
  await clock.advance(50_000)
  await $.session.measure(measured(LIMITS))
  await clock.advance(30_000)
  expect(await ui.find({ type: 'Text', text: /^5h .*72%/, in: 'stage' })).toBeDefined()
  expect(world.checks).toHaveLength(1)
  await ui.unmount()
})

test('a check with no figures keeps the last reading and waits ten minutes', async ($, on) => {
  const world = { ...fresh(), report: 'You are using an API key.' }
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: LIMITS } }) as never)
  const clock = await boot($, on, world)
  await $.command.run({ command: 'crew', args: '' } as never)
  const ui = await $.ui.mount({ ...PANE, props: { ...PANE.props, bodyColumns: 100 }, surface: 'terminal' })
  await clock.advance(9 * 60_000)
  expect(world.checks).toHaveLength(1)
  expect(await ui.find({ type: 'Text', text: /^5h .*72%/, in: 'stage' })).toBeDefined()
  await clock.advance(2 * 60_000)
  expect(world.checks).toHaveLength(2)
  await ui.unmount()
})

const fleetSays = (world: World, rows: unknown[]) => {
  world.out = { ...world.out, stdout: JSON.stringify(rows) }
}
const crewCommand = ($: Engine, args = '') => $.command.run({ command: 'crew', args } as never)

test('one sound when an agent starts to need a person, none on opening or while it waits', async ($, on) => {
  const world: World = { ...fresh(), sounds: 0 }
  const clock = await boot($, on, world)
  await crewCommand($)
  await clock.advance(9000)
  expect(world.sounds).toBe(0)
  fleetSays(world, ROWS.map(r => ({ ...r, state: 'waiting' })))
  await clock.advance(9000)
  expect(world.sounds).toBe(1)
  fleetSays(world, [{ ...ROWS[0], state: 'error' }, ROWS[1]])
  await clock.advance(9000)
  expect(world.sounds).toBe(2)
})

test('what changed while the panel was closed makes no sound when it opens', async ($, on) => {
  const world: World = { ...fresh(), sounds: 0 }
  const clock = await boot($, on, world)
  await crewCommand($)
  await crewCommand($)
  fleetSays(world, ROWS.map(r => ({ ...r, state: 'waiting' })))
  await crewCommand($)
  await clock.advance(9000)
  expect(world.sounds).toBe(0)
})

test('/crew sound turns it off and keeps that; on plays it once', async ($, on) => {
  const world: World = { ...fresh(), sounds: 0 }
  const clock = await boot($, on, world)
  await crewCommand($)
  expect(await crewCommand($, 'sound')).toMatchObject({ text: 'Sound off.' })
  await $.session.start({ source: 'clear', cwd: '/', surface: 'terminal', isInteractive: true } as never)
  await clock.advance(3000)
  fleetSays(world, ROWS.map(r => ({ ...r, state: 'waiting' })))
  await clock.advance(3000)
  expect(world.sounds).toBe(0)
  expect(world.panes).toEqual(['fleet-crew'])
  await crewCommand($, 'sound on')
  await clock.advance(1)
  expect(world.sounds).toBe(1)
})

test('sound turned off in another session shows here at the next poll', async ($, on) => {
  const world: World = fresh()
  world.store = {}
  const clock = await boot($, on, world)
  await crewCommand($)
  world.store = { sound: false }
  await clock.advance(3000)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: '♪ off', in: 'stage' })).toBeDefined()
  await ui.unmount()
})

test('off WSL it asks for a notification instead', async ($, on) => {
  const world: World = { ...fresh(), sounds: 0, env: { WSL_DISTRO_NAME: '' } }
  const sent: string[] = []
  on('ui.notify', (_$, e) => {
    sent.push(e.text)
    return { value: { isSent: true, channel: 'terminal_bell' } } as never
  })
  const clock = await boot($, on, world)
  await crewCommand($)
  await clock.advance(3000)
  fleetSays(world, ROWS.map(r => ({ ...r, state: 'waiting' })))
  await clock.advance(3000)
  expect(sent).toHaveLength(1)
  expect(world.sounds).toBe(0)
})

test('the switch in the panel turns the sound off by click or key', async ($, on) => {
  const world: World = { ...fresh(), sounds: 0 }
  await boot($, on, world)
  await crewCommand($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const label = async () => (await ui.find({ type: 'Text', text: /^♪/, in: 'stage' }))?.text
  expect(await label()).toBe('♪ on')
  await ui.pointer({ type: 'down', x: 58, y: 0, button: 'left' })
  expect(await label()).toBe('♪ off')
  await ui.key({ key: 's' })
  expect(await label()).toBe('♪ on')
  await ui.unmount()
})

test('a click opens an agent, enter jumps to it by name alone, back returns', async ($, on) => {
  const world = fresh()
  await boot($, on, world)
  await crewCommand($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const scope = { in: 'stage' }
  await ui.pointer({ type: 'down', x: 12, y: 7, button: 'left' })
  expect(await ui.find({ type: 'Text', text: 'Make the bike ride endless', ...scope })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /the-letter-station-worktrees/, ...scope })).toBeDefined()
  // The other one still needs a person, so it stays in sight.
  expect(await ui.find({ type: 'Text', text: /https-serve/, ...scope })).toBeDefined()
  await ui.key({ key: 'return' })
  expect(world.jumps).toEqual([['/d/scripts/fleet.sh', 'attach', 'bike-endless']])
  await ui.key({ key: 'left' })
  expect(await ui.find({ type: 'Text', text: /the-letter-station-worktrees/, ...scope })).toBeUndefined()
  await ui.unmount()
})

test('arrows pick, enter opens, and an agent that leaves closes by itself', async ($, on) => {
  const world = fresh()
  const clock = await boot($, on, world)
  await crewCommand($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const isOpened = async () => (await ui.find({ type: 'Text', text: /‹ back/, in: 'stage' })) !== undefined
  await ui.key({ key: 'return' })
  expect(await isOpened()).toBe(false)
  await ui.key({ key: 'down' })
  await ui.key({ key: 'down' })
  await ui.key({ key: 'return' })
  expect(await isOpened()).toBe(true)
  fleetSays(world, [ROWS[1]])
  await clock.advance(3000)
  expect(await isOpened()).toBe(false)
  await ui.key({ key: 'down' })
  expect(await isOpened()).toBe(false)
  fleetSays(world, ROWS)
  await clock.advance(3000)
  expect(await isOpened()).toBe(false)
  await ui.unmount()
})

const refused: [string, unknown][] = [
  ['an agent not in the crew', { jump: 'nobody' }],
  ['not an id', { jump: { name: 'bike-endless' } }],
  ['a name that reads as an option', { jump: `--help\n${ROWS[0]?.cwd}` }],
  ['no object', 'jump'],
]
for (const [name, data] of refused) {
  test(`a jump is refused: ${name}`, async ($, on) => {
    const world = fresh()
    fleetSays(world, [...ROWS, { ...ROWS[0], name: '--help' }])
    await boot($, on, world)
    await crewCommand($)
    const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
    await ui.post(data as never)
    expect(world.jumps).toBeUndefined()
    await ui.unmount()
  })
}

const toasts: [string, Partial<World>, RegExp][] = [
  ['outside tmux it says what to run', { env: { TMUX: '' } }, /run: fleet attach bike-endless/],
  ['a jump that fails says why', { jumpFails: 'fleet: error: the agent is no longer running' }, /no longer running/],
]
for (const [name, over, text] of toasts) {
  test(name, async ($, on) => {
    const said: unknown[] = []
    on('ui.toast', (_$, e) => {
      said.push(e.text)
      return { value: undefined } as never
    })
    const world: World = { ...fresh(), ...over }
    await boot($, on, world)
    await crewCommand($)
    const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
    await ui.post({ jump: `bike-endless\n${ROWS[0]?.cwd}` })
    expect(String(said[0])).toMatch(text)
    await ui.unmount()
  })
}

const full = { done: 2, total: 2, note: '' }
const CLEARABLE = [
  { ...ROWS[0], name: 'done-one', state: 'idle', steps: full },
  { ...ROWS[0], name: 'idle-one', state: 'idle', steps: null },
  { ...ROWS[0], name: 'exited-one', state: 'exited' },
  { ...ROWS[0], name: 'gone-one', state: 'gone', steps: full },
  { ...ROWS[0], name: 'cut-off', state: 'gone' },
  { ...ROWS[0], name: 'midway', state: 'idle' },
  { ...ROWS[0], name: 'busy-one', state: 'working', steps: full },
  { ...ROWS[0], name: 'asking', state: 'waiting', steps: full },
  { ...ROWS[0], name: 'broken', state: 'error', steps: full },
  { ...ROWS[0], name: 'later', state: 'scheduled', steps: null },
  { ...ROWS[0], name: 'my-chat', state: 'idle', steps: null, managed: false },
  { ...ROWS[0], name: '--force', state: 'idle', steps: null },
  { ...ROWS[0], name: 'x'.repeat(61), state: 'exited' },
]
const ALL_LEAVERS = ['done-one', 'exited-one', 'gone-one', 'idle-one']

const endings: [string, { reason: string; env?: Record<string, string>; stuck?: string; wakes?: string }, string[]][] = [
  ['/clear removes only finished, idle and gone fleet agents', { reason: 'clear' }, ALL_LEAVERS],
  ['one failed removal does not stop the rest', { reason: 'clear', stuck: 'done-one' }, ALL_LEAVERS],
  ['an agent that starts work again during the tidy stays', { reason: 'clear', wakes: 'idle-one' }, ALL_LEAVERS.filter(n => n !== 'idle-one')],
  ['/clear inside a fleet agent removes nobody', { reason: 'clear', env: { FLEET_AGENT: 'done-one' } }, []],
  ['quitting removes nobody', { reason: 'prompt_input_exit' }, []],
]
async function end($: Engine, on: On, reason: string, more: Partial<World>): Promise<{ world: World; toasts: string[]; removed: string[] }> {
  const world: World = { ...fresh(), ...more, out: { stdout: JSON.stringify(CLEARABLE), exitCode: 0, stderr: '' } }
  const toasts: string[] = []
  on('ui.toast', (_$, e) => {
    toasts.push(e.text)
    return { value: undefined } as never
  })
  on('session.end', (_$, e) => ({ sessionId: e.sessionId }) as never)
  const clock = await boot($, on, world)
  await $.session.end({ reason, sessionId: 's', resume: {} } as never)
  await clock.advance(100)
  return { world, toasts, removed: world.runs.filter(r => r[1] === 'rm').map(r => r.slice(2).join(' ')).sort() }
}
for (const [name, { reason, ...more }, expected] of endings) {
  test(name, async ($, on) => {
    const { removed, toasts } = await end($, on, reason, more)
    expect(removed).toEqual(expected)
    expect(toasts.some(t => t.includes('fleet rm failed: done-one'))).toBe(more.stuck !== undefined)
  })
}

test('tidyOnClear off leaves the crew alone', { options: { tidyOnClear: false } }, async ($, on) => {
  expect((await end($, on, 'clear', {})).removed).toEqual([])
})

test('/clear refreshes an open panel', async ($, on) => {
  const { world } = await end($, on, 'clear', { panes: ['fleet-crew'] })
  expect(world.runs.at(-1)).toEqual(['/d/scripts/fleet.sh', 'ls', '--json'])
})
