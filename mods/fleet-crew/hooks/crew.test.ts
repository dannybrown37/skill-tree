import { describe, expect, test } from 'claude-code/testing'

import {
  AGENT_COLORS,
  aboutOutsider,
  CHARACTERS,
  MINI_W,
  SPRITE_H,
  SPRITE_W,
  characterFor,
  colorFor,
  compactColumns,
  agentTargets,
  isFleetSafe,
  detailOf,
  fleetScript,
  foldedLine,
  frameFor,
  frameOf,
  hitAt,
  layoutFor,
  miniFrameFor,
  miniSpriteFor,
  moreLabel,
  moodFor,
  parseFleet,
  spriteFor,
  parseSteps,
  quipFor,
  repoFromCwd,
  stepBar,
  stepTo,
  titleFit,
  soundTarget,
  tally,
  usageFits,
  usageLine,
  parseUsageReport,
  usageOf,
} from './crew'
import type { Layout } from './crew'
import type { Member, Mood, Usage } from '../types'

describe('repoFromCwd', () => {
  const cases: [string, string][] = [
    ['/home/danny/projects/tarn-worktrees/mobile-polish', 'tarn'],
    ['/home/danny/projects/the-letter-station-worktrees/bike-endless/', 'the-letter-station'],
    ['/home/danny/projects/skill-tree-worktrees/fleet-crew', 'skill-tree'],
    ['/home/danny/projects/dotfiles', 'dotfiles'],
    ['/home/danny/projects/git-a-grip/', 'git-a-grip'],
    ['/srv/x-worktrees/y/deeper/still', 'x'],
    ['/home/danny/projects/dotfiles/scripts/fleet', 'dotfiles'],
    ['/home/danny/projects/tarn/docs', 'tarn'],
    ['', ''],
    ['/', ''],
  ]
  for (const [cwd, repo] of cases) {
    test(`${JSON.stringify(cwd)} -> ${JSON.stringify(repo)}`, () => {
      expect(repoFromCwd(cwd)).toBe(repo)
    })
  }
})

describe('characterFor', () => {
  const cases: [string, string][] = [
    ['tarn', 'tarn'],
    ['the-letter-station', 'biker'],
    ['dotfiles', 'robot'],
    ['skill-tree', 'wizard'],
    ['git-a-grip', 'climber'],
    ['homestead-hq', 'crab'],
    ['', 'crab'],
    ['__proto__', 'crab'],
    ['constructor', 'crab'],
  ]
  for (const [repo, id] of cases) {
    test(`${repo || '(none)'} is the ${id}`, () => {
      expect(characterFor(repo).id).toBe(id)
    })
  }
})

describe('moodFor', () => {
  const cases: [string, ReturnType<typeof parseSteps>, Mood][] = [
    ['working', null, 'busy'],
    ['waiting', null, 'tapping'],
    ['idle', null, 'napping'],
    ['idle', { done: 2, total: 5, note: '' }, 'napping'],
    ['idle', { done: 5, total: 5, note: '' }, 'celebrating'],
    ['working', { done: 5, total: 5, note: '' }, 'busy'],
    ['error', null, 'dizzy'],
    ['failed', null, 'dizzy'],
    ['exited', null, 'gone'],
    ['gone', null, 'gone'],
    ['unknown', null, 'booting'],
    ['dancing', null, 'booting'],
  ]
  for (const [state, steps, mood] of cases) {
    test(`${state}${steps ? ` ${steps.done}/${steps.total}` : ''} -> ${mood}`, () => {
      expect(moodFor(state, steps)).toBe(mood)
    })
  }
})

describe('parseSteps', () => {
  const cases: [unknown, ReturnType<typeof parseSteps>][] = [
    [{ done: 2, total: 5, note: 'tests' }, { done: 2, total: 5, note: 'tests' }],
    [{ done: 0, total: 3 }, { done: 0, total: 3, note: '' }],
    [{ done: 9, total: 4, note: 'x' }, { done: 4, total: 4, note: 'x' }],
    [{ done: -2, total: 4 }, { done: 0, total: 4, note: '' }],
    [{ done: 1, total: 2, note: 'n'.repeat(200) }, { done: 1, total: 2, note: `${'n'.repeat(79)}…` }],
    [{ done: 1, total: 0 }, null],
    [{ done: '1', total: 3 }, null],
    [{ done: 1.5, total: 3 }, null],
    [{ done: 1, total: 1e9 }, { done: 1, total: 999, note: '' }],
    [null, null],
    [undefined, null],
    ['2/5', null],
    [[2, 5], null],
  ]
  for (const [raw, steps] of cases) {
    test(`${JSON.stringify(raw) ?? 'undefined'}`, () => {
      expect(parseSteps(raw)).toEqual(steps)
    })
  }
})

describe('stepBar', () => {
  const cases: [number, number, number, string][] = [
    [0, 4, 8, '        '],
    [2, 4, 8, '████    '],
    [4, 4, 8, '████████'],
    [1, 3, 6, '██    '],
    [1, 3, 8, '██▋     '],
    [3, 7, 8, '███▍    '],
    [1, 999, 8, '▏       '],
    [998, 999, 8, '███████▉'],
    [1, 3, 0, ''],
  ]
  for (const [done, total, width, bar] of cases) {
    test(`${done}/${total} at ${width}`, () => {
      expect(stepBar({ done, total, note: '' }, width)).toBe(bar)
    })
  }
})

describe('colorFor', () => {
  const luminance = (hex: string): number => {
    const [r = 0, g = 0, b = 0] = [1, 3, 5].map(i => {
      const v = Number.parseInt(hex.slice(i, i + 2), 16) / 255
      return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const contrast = (a: string, b: string): number => {
    const [hi = 0, lo = 0] = [luminance(a), luminance(b)].sort((x, y) => y - x)
    return (hi + 0.05) / (lo + 0.05)
  }

  // What a 256-colour terminal shows in its place.
  const inCube = (hex: string): string =>
    `#${[1, 3, 5].map(i => [0, 95, 135, 175, 215, 255][Math.round(Number.parseInt(hex.slice(i, i + 2), 16) / 51)]?.toString(16).padStart(2, '0')).join('')}`

  test('a name keeps its colour', () => {
    expect(colorFor('map-tiles')).toBe(colorFor('map-tiles'))
  })

  test('256 colours keep them apart', () => {
    expect(new Set(AGENT_COLORS.map(inCube)).size).toBe(AGENT_COLORS.length)
  })

  test('names spread over the whole palette', () => {
    const used = new Set(Array.from({ length: 200 }, (_, i) => colorFor(`agent-${i}`)))
    expect([...used].sort()).toEqual([...AGENT_COLORS].sort())
  })

  // Claude Code's own panel backgrounds.
  for (const [theme, background] of [['dark', '#262626'], ['light', '#eeeeee']] as const) {
    test(`every colour reads on the ${theme} panel`, () => {
      for (const color of AGENT_COLORS) {
        expect(contrast(color, background)).toBeGreaterThan(3)
        expect(contrast(inCube(color), background)).toBeGreaterThan(2.9)
      }
    })
  }
})

describe('parseFleet', () => {
  const row = {
    name: 'bike-endless',
    kind: 'claude',
    state: 'working',
    managed: true,
    where: 'fleet',
    cwd: '/home/danny/projects/the-letter-station-worktrees/bike-endless',
    message: 'Make the bike ride endless',
    steps: { done: 1, total: 4, note: 'track gen' },
  }

  test('a fleet row becomes a crew member with repo, character, mood and steps', () => {
    expect(parseFleet(JSON.stringify([row]), 'managed')).toEqual({
      members: [
        {
          id: `bike-endless\n${row.cwd}`,
          name: 'bike-endless',
          repo: 'the-letter-station',
          cwd: row.cwd,
          isManaged: true,
          isBackground: false,
          character: 'biker',
          state: 'working',
          mood: 'busy',
          brief: 'Make the bike ride endless',
          message: 'Make the bike ride endless',
          steps: { done: 1, total: 4, note: 'track gen' },
          elapsed: '',
          left: '',
          since: '',
        },
      ],
      error: '',
    })
  })

  test('managed keeps fleet-started agents only; all keeps every session', () => {
    const stray = { ...row, name: 'tarn', managed: false, cwd: '/home/danny/projects/tarn' }
    const out = JSON.stringify([row, stray])
    expect(parseFleet(out, 'managed').members.map(m => m.name)).toEqual(['bike-endless'])
    expect(parseFleet(out, 'all').members.map(m => m.name)).toEqual(['bike-endless', 'tarn'])
  })

  test('a row without steps falls back to state alone', () => {
    const { steps: _steps, ...bare } = row
    expect(parseFleet(JSON.stringify([bare]), 'all').members[0]?.steps).toBeNull()
  })

  test('the brief is one line, clipped', () => {
    const long = { ...row, message: `first line\nsecond ${'x'.repeat(300)}` }
    const brief = parseFleet(JSON.stringify([long]), 'all').members[0]?.brief ?? ''
    expect(brief.includes('\n')).toBe(false)
    expect(brief.length).toBeLessThanOrEqual(120)
  })

  const broken: [string, string][] = [
    ['not json', 'fleet ls --json did not print JSON'],
    ['{"name": "x"}', 'fleet ls --json did not print a list'],
  ]
  for (const [out, error] of broken) {
    test(`broken output ${JSON.stringify(out)} is an error, not a throw`, () => {
      expect(parseFleet(out, 'all')).toEqual({ members: [], error })
    })
  }

  test('junk rows are skipped, the rest kept', () => {
    const out = JSON.stringify([null, 3, { state: 'idle' }, { ...row, name: 42 }, row])
    expect(parseFleet(out, 'all').members.map(m => m.name)).toEqual(['bike-endless'])
  })

  test('at most 40 members', () => {
    const many = Array.from({ length: 100 }, (_, i) => ({ ...row, name: `a${i}` }))
    expect(parseFleet(JSON.stringify(many), 'all').members).toHaveLength(40)
  })
})

describe('sprites', () => {
  const moods: Mood[] = ['busy', 'tapping', 'napping', 'celebrating', 'dizzy', 'gone', 'booting']
  for (const c of Object.values(CHARACTERS)) {
    for (const mood of moods) {
      test(`${c.id} ${mood}: every frame is ${SPRITE_W}x${SPRITE_H}`, () => {
        for (let tick = 0; tick < 12; tick++) {
          const lines = frameFor(c.id, mood, tick)
          expect(lines).toHaveLength(SPRITE_H)
          for (const line of lines) expect([...line]).toHaveLength(SPRITE_W)
        }
      })
    }
  }

  const animated: Mood[] = ['busy', 'tapping', 'celebrating']
  for (const mood of animated) {
    test(`${mood} moves between ticks`, () => {
      for (const c of Object.values(CHARACTERS)) {
        expect(frameFor(c.id, mood, 0)).not.toEqual(frameFor(c.id, mood, 1))
      }
    })
  }

  test('tapping always shows the ? bubble somewhere in its loop', () => {
    for (const c of Object.values(CHARACTERS)) {
      expect(frameFor(c.id, 'tapping', 0).join('')).toContain('?')
    }
  })

  test('an unknown character draws as the crab', () => {
    expect(frameFor('nobody', 'busy', 0)).toEqual(frameFor('crab', 'busy', 0))
  })
})

describe('quips', () => {
  test('a quip is stable for the same agent, mood and slot', () => {
    expect(quipFor('crab', 'busy', 'a', 0)).toBe(quipFor('crab', 'busy', 'a', 0))
  })

  test('working quips speak in the character’s voice', () => {
    const quips = new Set(Array.from({ length: 40 }, (_, i) => quipFor('biker', 'busy', `n${i}`, 0)))
    expect([...quips].some(q => /pedal|wheel|bell|kickstand|spokes/i.test(q))).toBe(true)
  })

  test('waiting quips are short and name nobody', () => {
    const quips = new Set(Array.from({ length: 40 }, (_, i) => quipFor('crab', 'tapping', `n${i}`, 0)))
    expect([...quips].every(q => q.length > 0 && q.length <= 34)).toBe(true)
    expect([...quips].some(q => /danny/i.test(q))).toBe(false)
  })

  test('a long brief is cut on a code point, never mid-emoji', () => {
    const row = { name: 'a', state: 'idle', managed: true, cwd: '/p/x', message: `${'x'.repeat(118)}🦀🦀🦀` }
    const brief = parseFleet(JSON.stringify([row]), 'all').members[0]?.brief ?? ''
    expect(brief).toBe(`${'x'.repeat(118)}🦀…`)
  })
})

describe('fleetScript', () => {
  const cases: [string, { home: string; dotfiles: string }, string][] = [
    ['', { home: '/h', dotfiles: '/d' }, '/d/scripts/fleet.sh'],
    ['', { home: '/h', dotfiles: '' }, '/h/projects/dotfiles/scripts/fleet.sh'],
    ['~/bin/fleet', { home: '/h', dotfiles: '/d' }, '/h/bin/fleet'],
    ['  /opt/fleet  ', { home: '/h', dotfiles: '/d' }, '/opt/fleet'],
  ]
  for (const [option, env, script] of cases) {
    test(`${JSON.stringify(option)} -> ${script}`, () => {
      expect(fleetScript(option, env)).toBe(script)
    })
  }
})

test('control characters in fleet output never reach a Text', () => {
  const row = { name: 'a\u001b[31mb', state: 'idle', managed: true, cwd: '/p/x', message: 'hi\u0007\tthere', steps: { done: 0, total: 2, note: 'n\u0000o' } }
  const [m] = parseFleet(JSON.stringify([row]), 'all').members
  expect(m?.name).toBe('a [31mb')
  expect(m?.brief).toBe('hi there')
  expect(m?.steps?.note).toBe('n o')
})

const member = (name: string, mood: Mood, steps: Member['steps'] = null): Member => ({
  id: name,
  name,
  repo: '',
  cwd: '',
  isManaged: true,
  isBackground: false,
  character: 'crab',
  state: '',
  mood,
  brief: '',
  message: '',
  steps,
  elapsed: '',
  left: '',
  since: '',
})
const crewOf = (moods: Partial<Record<Mood, number>>): Member[] =>
  Object.entries(moods).flatMap(([mood, n]) => Array.from({ length: n }, (_, i) => member(`${mood}-${i}`, mood as Mood)))

describe('tally', () => {
  const cases: [string, Member[], [string, number][]][] = [
    ['counts each state, most urgent first', crewOf({ tapping: 1, busy: 4, celebrating: 9, napping: 2 }), [['needs you', 1], ['working', 4], ['done', 9], ['idle', 2]]],
    ['says so when nobody works', crewOf({ napping: 1 }), [['working', 0], ['idle', 1]]],
    ['an empty crew has no counts', [], []],
  ]
  for (const [name, members, counts] of cases) {
    test(name, () => {
      expect(tally(members).map(t => [t.word, t.count])).toEqual(counts)
    })
  }
})

const WIDE = 200
const shapeOf = (layout: Layout) => {
  if (layout.view === 'packed') return { view: layout.view, rows: layout.lines.length + (layout.hasHeader ? 1 : 0), hidden: layout.hidden }
  if (layout.view === 'duo') return { view: layout.view, shown: layout.shown.length, lead: layout.lead, gap: layout.gap }
  return { view: layout.view, shown: layout.shown.length, folded: layout.view === 'compact' ? layout.folded.length : 0 }
}

describe('layoutFor', () => {
  const crowd = { busy: 5, celebrating: 8, napping: 2 }
  const cases: [string, Partial<Record<Mood, number>>, number, ReturnType<typeof shapeOf>][] = [
    ['full sprites when they fit exactly', { busy: 3 }, 13, { view: 'full', shown: 3, folded: 0 }],
    ['two rows and a gap, one row short of full', { busy: 3 }, 12, { view: 'duo', shown: 3, lead: 1, gap: 1 }],
    ['the gap goes next', { busy: 3 }, 9, { view: 'duo', shown: 3, lead: 1, gap: 0 }],
    ['two rows each when they fit exactly', { busy: 3 }, 7, { view: 'duo', shown: 3, lead: 0, gap: 0 }],
    ['a row each one short of that', { busy: 3 }, 6, { view: 'compact', shown: 3, folded: 0 }],
    ['12 agents in a tall dock keep two rows and a gap', { busy: 12 }, 37, { view: 'duo', shown: 12, lead: 1, gap: 1 }],
    ['15 agents in a 30-row dock: a row each', crowd, 30, { view: 'compact', shown: 15, folded: 0 }],
    ['a row each when they fit exactly', crowd, 16, { view: 'compact', shown: 15, folded: 0 }],
    ['done folds one row short of that', crowd, 15, { view: 'compact', shown: 7, folded: 8 }],
    ['done alone folds while idle still fits', crowd, 9, { view: 'compact', shown: 7, folded: 8 }],
    ['idle folds with done one row short of that', crowd, 8, { view: 'compact', shown: 5, folded: 10 }],
    ['the fold goes before any working agent does', crowd, 6, { view: 'compact', shown: 5, folded: 0 }],
    ['working agents share rows one short of that', crowd, 5, { view: 'packed', rows: 2, hidden: 0 }],
    ['a lone done agent folds too, when a working one needs its row', { busy: 9, celebrating: 1 }, 10, { view: 'compact', shown: 9, folded: 0 }],
    ['nobody working: the done fold first', { celebrating: 8, napping: 2 }, 4, { view: 'compact', shown: 2, folded: 8 }],
    ['nobody working: then everyone', { celebrating: 8, napping: 2 }, 3, { view: 'compact', shown: 0, folded: 10 }],
    ['nobody working and no row to fold into: the panel scrolls', { napping: 9 }, 1, { view: 'compact', shown: 9, folded: 0 }],
    ['an empty crew', {}, 10, { view: 'full', shown: 0, folded: 0 }],
  ]
  for (const [name, moods, rows, want] of cases) {
    test(name, () => {
      expect(shapeOf(layoutFor(crewOf(moods), { cols: WIDE, rows }))).toEqual(want)
    })
  }

  test('no active agent is ever scrolled away: each is drawn or counted, at any size', () => {
    const crew = crewOf({ tapping: 1, busy: 9, celebrating: 4, napping: 2 })
    for (let rows = 1; rows <= 20; rows++) {
      for (let cols = 12; cols <= 120; cols += 4) {
        const layout = layoutFor(crew, { cols, rows })
        const drawn = layout.view === 'packed' ? layout.lines.flat().map(c => c.member) : layout.shown
        const active = drawn.filter(m => m.mood === 'busy' || m.mood === 'tapping').length
        expect(active + (layout.view === 'packed' ? layout.hidden : 0)).toBe(10)
        if (layout.view === 'packed') {
          expect(layout.lines.length + (layout.hasHeader ? 1 : 0)).toBeLessThanOrEqual(rows)
          const drawnLines = layout.lines.map(l => l.map(c => c.text).join(' '))
          if (layout.hidden > 0) drawnLines.push(`${drawnLines.pop()} ${moreLabel(layout.hidden)}`)
          for (const line of drawnLines) expect(line.length).toBeLessThanOrEqual(cols)
        } else {
          expect(1 + active).toBeLessThanOrEqual(rows)
        }
      }
    }
  })
})

describe('packed rows', () => {
  const step = { done: 2, total: 6, note: 'x' }
  // The crew from the bug report: 11 agents, a pane kept at 3 rows.
  const reported = [
    ...['cov-ccgarden-idiom', 'cov-tarn', 'dash-buttons', 'tarn-next', 'crew-clarity', 'tarn-lh100', 'fleet-attach'].map(n => member(n, 'busy', step)),
    ...['a', 'b', 'c'].map(n => member(n, 'celebrating')),
    member('d', 'napping'),
  ]
  const textOf = (cols: number, rows: number) => {
    const layout = layoutFor(reported, { cols, rows })
    if (layout.view !== 'packed') throw new Error(`expected packed, got ${layout.view}`)
    return { header: layout.hasHeader, hidden: layout.hidden, lines: layout.lines.map(l => l.map(c => c.text).join(' ')) }
  }
  const cases: [string, number, number, ReturnType<typeof textOf>][] = [
    [
      'all 7 working agents show in 3 rows, steps and all',
      71,
      3,
      {
        header: true,
        hidden: 0,
        lines: [
          '⚙ cov-ccgarden-idiom 2/6 ⚙ cov-tarn 2/6 ⚙ dash-buttons 2/6',
          '⚙ tarn-next 2/6 ⚙ crew-clarity 2/6 ⚙ tarn-lh100 2/6 ⚙ fleet-attach 2/6',
        ],
      },
    ],
    [
      'narrower: the step counts go first',
      60,
      3,
      { header: true, hidden: 0, lines: ['⚙ cov-ccgarden-idiom ⚙ cov-tarn ⚙ dash-buttons ⚙ tarn-next', '⚙ crew-clarity ⚙ tarn-lh100 ⚙ fleet-attach'] },
    ],
    [
      'then the header',
      44,
      3,
      { header: false, hidden: 0, lines: ['⚙ cov-ccgarden-idiom ⚙ cov-tarn', '⚙ dash-buttons ⚙ tarn-next ⚙ crew-clarity', '⚙ tarn-lh100 ⚙ fleet-attach'] },
    ],
    ['and what still cannot fit is counted', 40, 1, { header: false, hidden: 5, lines: ['⚙ cov-ccgarden-idiom ⚙ cov-tarn'] }],
  ]
  for (const [name, cols, rows, want] of cases) {
    test(name, () => {
      expect(textOf(cols, rows)).toEqual(want)
    })
  }
})

describe('foldedLine', () => {
  const done = [member('cov-tarn', 'celebrating'), member('mermaid13', 'celebrating')]
  const mixed = [...done, member('trio', 'napping')]
  const cases: [string, Member[], number, string][] = [
    ['names them when every name fits', done, 25, '2 done cov-tarn mermaid13'],
    ['counts them rather than cut a name', done, 24, '2 done'],
    ['counts done and idle apart', mixed, 20, '2 done · 1 idle'],
  ]
  for (const [name, folded, cols, line] of cases) {
    test(name, () => {
      expect(foldedLine(folded, cols)).toBe(line)
    })
  }
})

describe('compactColumns', () => {
  const crew = [member('reader-drop-favorite', 'busy', { done: 2, total: 12, note: 'x' }), member('tarn', 'napping')]
  const cases: [string, number, ReturnType<typeof compactColumns>][] = [
    ['wide: name, state word, long bar', 80, { nameW: 20, stateW: 11, hasWord: true, barW: 8, countW: 4, timeW: 0 }],
    ['medium: the bar shrinks first', 52, { nameW: 20, stateW: 11, hasWord: true, barW: 4, countW: 4, timeW: 0 }],
    ['narrow: the state is its glyph', 40, { nameW: 20, stateW: 1, hasWord: false, barW: 4, countW: 4, timeW: 0 }],
    ['narrower: just the count', 36, { nameW: 20, stateW: 1, hasWord: false, barW: 0, countW: 4, timeW: 0 }],
    ['a name wider than the pane stops at its edge', 20, { nameW: 10, stateW: 1, hasWord: false, barW: 0, countW: 4, timeW: 0 }],
  ]
  for (const [name, cols, want] of cases) {
    test(name, () => {
      expect(compactColumns(crew, cols)).toEqual(want)
    })
  }

  test('the times show only when the note keeps its room', () => {
    const timed = crew.map(m => ({ ...m, elapsed: '1h 05m', left: '≈ 8m left' }))
    expect(compactColumns(timed, 100).timeW).toBe(18)
    expect(compactColumns(timed, 60).timeW).toBe(0)
  })
})

describe('mini characters', () => {
  const moods: Mood[] = ['busy', 'tapping', 'napping', 'celebrating', 'dizzy', 'gone', 'booting']
  for (const c of Object.values(CHARACTERS)) {
    test(`${c.id}: every mood is one line of ${MINI_W}, and all but gone move`, () => {
      for (const mood of moods) {
        const frames = Array.from({ length: 12 }, (_, tick) => miniFrameFor(c.id, mood, tick))
        for (const frame of frames) expect([...frame]).toHaveLength(MINI_W)
        expect(new Set(frames).size > 1).toBe(mood !== 'gone')
      }
    })
  }

  test('each repo keeps its own character', () => {
    const minis = Object.values(CHARACTERS).map(c => miniFrameFor(c.id, 'busy', 0))
    expect(new Set(minis).size).toBe(minis.length)
  })

  test('the still frame of a waiting agent shows its ?', () => {
    for (const c of Object.values(CHARACTERS)) expect(miniFrameFor(c.id, 'tapping', 0)).toContain('?')
  })
})

test('the crew is sorted: needs you, error, working, starting, done, idle, gone', () => {
  const row = (name: string, state: string, steps: unknown = null) => ({ name, state, managed: true, cwd: '/p/x', message: '', steps })
  const rows = [
    row('gone', 'exited'),
    row('idle-b', 'idle'),
    row('done', 'idle', { done: 2, total: 2 }),
    row('idle-a', 'idle'),
    row('new', 'unknown'),
    row('working', 'working'),
    row('broken', 'error'),
    row('asking', 'waiting'),
  ]
  expect(parseFleet(JSON.stringify(rows), 'all').members.map(x => x.name)).toEqual([
    'asking', 'broken', 'working', 'new', 'done', 'idle-b', 'idle-a', 'gone',
  ])
})

test('a working agent survives the 40-member cap behind idle ones', () => {
  const rows = Array.from({ length: 60 }, (_, i) => ({ name: `a${i}`, state: i === 59 ? 'working' : 'idle', managed: true, cwd: '/p/x' }))
  expect(parseFleet(JSON.stringify(rows), 'all').members[0]?.name).toBe('a59')
})

describe('usageOf', () => {
  const local = (day: number, hour: number, minute = 0, second = 0): Date => new Date(2026, 11, day, hour, minute, second)
  // Tuesday 22 December 2026, 2:30pm wherever the test runs.
  const now = local(22, 14, 30).getTime()
  const limit = (kind: string, percentUsed: number, resets?: Date) => ({ kind, percentUsed, ...(resets && { resetsAt: resets.toISOString() }) })

  const resets: [string, Date, string][] = [
    ['on the hour', local(22, 19), '7pm'],
    ['with minutes', local(22, 19, 5), '7:05pm'],
    ['a second short of the hour rounds to it', local(22, 18, 59, 59), '7pm'],
    ['midnight', local(23, 0), '12am'],
    ['noon tomorrow is under a day away', local(23, 12), '12pm'],
    ['a day or more away is a weekday', local(24, 19), 'Thu'],
  ]
  for (const [name, at, reset] of resets) {
    test(`reset ${name}: ${reset}`, () => {
      expect(usageOf([limit('five_hour', 72, at)], now, now)).toMatchObject({ windows: [{ label: '5h', percent: 72, reset }], asOf: '' })
    })
  }

  test('5h comes first, the week second, other windows are left out', () => {
    const limits = [limit('spend_limit', 10), limit('seven_day', 41.9, local(24, 9)), limit('five_hour', 99.9, local(22, 19))]
    expect(usageOf(limits, now, now).windows).toEqual([
      { label: '5h', percent: 99, reset: '7pm' },
      { label: 'week', percent: 41, reset: 'Thu' },
    ])
  })

  test('no reading is no windows', () => {
    expect(usageOf([], now, now)).toEqual({ windows: [], asOf: '', forecast: null })
  })

  test('no usable reset time keeps the percentage', () => {
    expect(usageOf([limit('five_hour', 5), { kind: 'seven_day', percentUsed: 6, resetsAt: 'soon' }], now, now).windows).toEqual([
      { label: '5h', percent: 5, reset: '' },
      { label: 'week', percent: 6, reset: '' },
    ])
  })

  test('a window that has reset since the reading is dropped: its percentage is wrong now', () => {
    const limits = [limit('five_hour', 72, local(22, 14)), limit('seven_day', 41, local(24, 9))]
    expect(usageOf(limits, now, now).windows.map(w => w.label)).toEqual(['week'])
  })

  const ages: [string, number | null, string][] = [
    ['fresh', local(22, 14, 26).getTime(), ''],
    ['five minutes old', local(22, 14, 25).getTime(), '2:25pm'],
    ['of unknown age', null, ''],
  ]
  for (const [name, readAt, asOf] of ages) {
    test(`a reading ${name}: as of ${JSON.stringify(asOf)}`, () => {
      expect(usageOf([limit('five_hour', 72, local(22, 19))], readAt, now).asOf).toBe(asOf)
    })
  }

  test('nothing to show has no age either', () => {
    expect(usageOf([], local(22, 9).getTime(), now).asOf).toBe('')
  })
})

describe('usageLine', () => {
  const usage: Usage = {
    windows: [
      { label: '5h', percent: 72, reset: '7pm' },
      { label: 'week', percent: 41, reset: 'Thu' },
    ],
    asOf: '',
    forecast: null,
  }
  const lasts = { text: 'lasts until the reset at this pace', short: 'lasts', isTight: false }
  const cases: [string, Usage, number, string][] = [
    ['wide', usage, 80, '5h ███████▎   72% · resets 7pm   week ████▏      41% · resets Thu'],
    ['the bars shrink first', usage, 60, '5h ████▍  72% · resets 7pm   week ██▌    41% · resets Thu'],
    ['then the word', usage, 45, '5h ████▍  72% · 7pm   week ██▌    41% · Thu'],
    ['then more of the bars', usage, 40, '5h ██▉  72% · 7pm   week █▋   41% · Thu'],
    ['then the bars go', usage, 36, '5h 72% · 7pm   week 41% · Thu'],
    ['stale', { ...usage, asOf: '2:25pm' }, 90, '5h ███████▎   72% · resets 7pm   week ████▏      41% · resets Thu   as of 2:25pm'],
    ['no reset time', { ...usage, windows: [{ label: '5h', percent: 100, reset: '' }] }, 80, '5h ██████████ 100%'],
    ['no data', { windows: [], asOf: '', forecast: null }, 80, ''],
    ['a forecast', { ...usage, forecast: lasts }, 110, '5h ███████▎   72% · resets 7pm   week ████▏      41% · resets Thu   lasts until the reset at this pace'],
    ['narrower: a short one', { ...usage, forecast: lasts }, 66, '5h ████▍  72% · 7pm   week ██▌    41% · Thu   lasts'],
    ['narrower still: the forecast outlives the bars', { ...usage, forecast: lasts }, 40, '5h 72% · 7pm   week 41% · Thu   lasts'],
    ['and goes last', { ...usage, forecast: lasts }, 34, '5h 72% · 7pm   week 41% · Thu'],
  ]
  for (const [name, value, cols, want] of cases) {
    test(name, () => {
      expect(usageLine(value, cols).map(part => part.text).join('')).toBe(want)
    })
  }
})

describe('usageFits', () => {
  const busy = (n: number): Member[] => Array.from({ length: n }, (_, i) => member(`agent-${i}`, 'busy'))
  const cases: [string, Member[], number, boolean][] = [
    ['room to spare', busy(2), 30, true],
    ['nobody aboard', [], 10, true],
    ['agents share rows under a header', busy(4), 4, true],
    ['it would cost the header', busy(4), 2, false],
    ['one row', busy(1), 1, false],
  ]
  for (const [name, members, rows, fits] of cases) {
    test(name, () => {
      expect(usageFits(members, { cols: 40, rows })).toBe(fits)
    })
  }
})

describe('parseUsageReport', () => {
  const now = new Date(2026, 11, 31, 20, 0).getTime()
  const at = (...when: [number, number, number, number, number?]): string => new Date(...when).toISOString()
  const cases: [string, string, unknown[]][] = [
    [
      'both windows, and no other week',
      'Warning: sign in again\nCurrent session: 52% used · 1h 4m of 5h · resets Dec 31, 11pm (America/New_York)\nCurrent week (all models): 90% used · day 7 of 7 · resets Jan 1, 2:30am (America/New_York)\nCurrent week (Opus): 7% used',
      [
        { kind: 'five_hour', percentUsed: 52, resetsAt: at(2026, 11, 31, 23) },
        { kind: 'seven_day', percentUsed: 90, resetsAt: at(2027, 0, 1, 2, 30) },
      ],
    ],
    ['a window not started has no reset', 'Current session: 0% used', [{ kind: 'five_hour', percentUsed: 0 }]],
    ['noon and midnight', 'Current session: 1.5% used · resets Dec 31, 12pm\nCurrent week (all models): 2% used · resets Jan 1, 12am', [
      { kind: 'five_hour', percentUsed: 1.5, resetsAt: at(2026, 11, 31, 12) },
      { kind: 'seven_day', percentUsed: 2, resetsAt: at(2027, 0, 1, 0) },
    ]],
    ['a reset it cannot read is left out', 'Current session: 5% used · resets soon', [{ kind: 'five_hour', percentUsed: 5 }]],
    ['no figures', 'You are using an API key.', []],
  ]
  for (const [name, report, limits] of cases) {
    test(name, () => {
      expect(parseUsageReport(report, now)).toEqual(limits as never)
    })
  }
})

describe('clicks', () => {
  const none: Usage = { windows: [], asOf: '', forecast: null }
  const some: Usage = { ...none, windows: [{ label: '5h', percent: 1, reset: '' }] }
  const crew = (moods: Partial<Record<Mood, number>>) => ({ members: crewOf(moods), error: '' })
  const at = (moods: Partial<Record<Mood, number>>, usage: Usage, rows: number, x: number, y: number) =>
    hitAt(agentTargets(frameOf(crew(moods), usage, { cols: 40, rows }), 40), x, y)
  const open = (id: string) => ({ kind: 'open', id })
  const cases: [string, ReturnType<typeof at>, ReturnType<typeof open> | null][] = [
    ['full: the first agent', at({ busy: 2 }, none, 30, 5, 2), open('busy-0')],
    ['full: its last row', at({ busy: 2 }, none, 30, 5, 4), open('busy-0')],
    ['full: the gap', at({ busy: 2 }, none, 30, 5, 5), null],
    ['full: the second', at({ busy: 2 }, none, 30, 5, 6), open('busy-1')],
    ['full: the usage row moves them down', at({ busy: 2 }, some, 30, 5, 2), null],
    ['two rows each', at({ busy: 3 }, none, 7, 0, 4), open('busy-1')],
    ['two rows each, a blank one under the header', at({ busy: 3 }, none, 8, 0, 4), open('busy-1')],
    ['a row each', at({ busy: 3 }, none, 4, 0, 2), open('busy-1')],
    ['the folded line opens its first', at({ busy: 2, celebrating: 4 }, none, 4, 0, 3), open('celebrating-0')],
    ['packed: by column', at({ busy: 9 }, none, 4, 10, 1), open('busy-1')],
    ['packed: between two', at({ busy: 9 }, none, 4, 8, 1), null],
    ['the header', at({ busy: 2 }, none, 30, 0, 0), null],
  ]
  for (const [name, got, want] of cases) test(name, () => expect(got).toEqual(want as never))

  test('the sound switch sits right of the counts, or not at all', () => {
    const { members, error } = crew({ busy: 2 })
    const frame = frameOf({ members, error }, some, { cols: 40, rows: 30 })
    expect(soundTarget(members, frame, 40, true)).toEqual({ x: 36, y: 1, w: 4, h: 1, action: { kind: 'sound' } })
    expect(soundTarget(members, frame, 12, true)).toBeNull()
  })
})

describe('titleFit', () => {
  const caller = { ...member('checkout-flow', 'tapping'), elapsed: '1h 05m', repo: 'paper-shop' }
  const cases: [string, number, ReturnType<typeof titleFit>][] = [
    ['all of it', 40, { hasTime: true, hasWord: true, hasRepo: true }],
    ['the repo goes first', 39, { hasTime: true, hasWord: true, hasRepo: false }],
    ['then the time', 33, { hasTime: false, hasWord: true, hasRepo: false }],
    ['the word stays while it fits', 27, { hasTime: false, hasWord: true, hasRepo: false }],
    ['then only its sign', 26, { hasTime: false, hasWord: false, hasRepo: false }],
  ]
  for (const [name, width, want] of cases) test(name, () => expect(titleFit(caller, width)).toEqual(want))
})

describe('stepTo', () => {
  const ids = ['a', 'b', 'c']
  const cases: [string | null, number, string | null][] = [
    [null, 1, 'a'],
    [null, -1, 'a'],
    ['a', 1, 'b'],
    ['c', 1, 'c'],
    ['a', -1, 'a'],
    ['left the crew', 1, 'a'],
  ]
  for (const [from, by, want] of cases) test(`${from} ${by} -> ${want}`, () => expect(stepTo(ids, from, by)).toBe(want))
  test('nobody aboard', () => expect(stepTo([], null, 1)).toBeNull())
})

describe('isFleetSafe', () => {
  const cases: [string, string, boolean][] = [
    ['map-tiles', 'map-tiles', true],
    ['v1.2_x', 'v1.2_x', true],
    ['--help', '--help', false],
    ['a;rm', 'a;rm', false],
    ['two words', 'two words', false],
    ['cut…', 'cut-long-name', false],
    ['cut', 'cut-long-name', false],
    ['', '', false],
  ]
  for (const [name, raw, want] of cases) {
    test(`${raw || '(none)'} shown as ${name || '(none)'}`, () => expect(isFleetSafe({ ...member(name, 'busy'), id: `${raw}\n/p` })).toBe(want))
  }
})

test('an agent fleet did not start cannot be jumped to', () => expect(isFleetSafe({ ...member('a', 'busy'), id: 'a\n/p', isManaged: false })).toBe(false))

describe('detailOf', () => {
  test('every other agent that needs a person is drawn or counted, at any width', () => {
    const crew = crewOf({ tapping: 3, dizzy: 2, busy: 4 })
    for (let cols = 10; cols <= 120; cols += 5) {
      const { others, hidden } = detailOf(crew, crew[0] as Member, { cols, rows: 3 })
      expect(others.flat().length + hidden).toBe(4)
      expect(others.length).toBeLessThanOrEqual(3)
    }
  })

  test('each has its name whole where there is room for the rows', () => {
    const crew = crewOf({ tapping: 3, dizzy: 2 })
    const { others, hidden, targets } = detailOf(crew, crew[0] as Member, { cols: 14, rows: 20 })
    expect(hidden).toBe(0)
    expect(others.map(line => line.map(c => c.member.name).join())).toEqual(['tapping-1', 'tapping-2', 'dizzy-0', 'dizzy-1'])
    expect(hitAt(targets, 2, 1)).toEqual({ kind: 'open', id: 'tapping-2' })
    expect(hitAt(targets, 2, 4)).toEqual({ kind: 'back' })
  })

  test('nobody else calls: no strip, and the buttons come first', () => {
    const crew = crewOf({ tapping: 1, busy: 4 })
    const { others, targets } = detailOf(crew, crew[0] as Member, { cols: 60, rows: 20 })
    expect(others).toEqual([])
    expect(hitAt(targets, 2, 0)).toEqual({ kind: 'back' })
  })
})

describe('tabs the person opened', () => {
  const tab = (name: string, mood: Mood): Member => ({ ...member(name, mood), isManaged: false })

  for (const mood of ['busy', 'tapping', 'napping', 'celebrating', 'dizzy', 'gone', 'booting'] as const) {
    test(`${mood}: a window, never a character`, () => {
      expect(miniSpriteFor(tab('tarn', mood), 0)).toBe('[tab]  ')
      expect(spriteFor(tab('tarn', mood), 0)[1]).toBe('│ tab │ ')
      expect(miniSpriteFor(member('tarn', mood), 0)).not.toContain('tab')
    })
  }

  test('they are counted apart from the agents', () => {
    const words = (members: Member[]) => tally(members).map(t => `${t.count} ${t.word}`)
    expect(words([member('a', 'celebrating'), tab('b', 'napping'), tab('c', 'busy')])).toEqual(['0 working', '1 done', '2 tabs'])
    expect(words([tab('b', 'busy')])).toEqual(['1 tab'])
  })

  test('a background session is not a tab', () => {
    const row = { name: 'helper', state: 'working', managed: false, where: 'background', cwd: '/p/x', message: '', steps: null }
    const members = parseFleet(JSON.stringify([row, { ...row, name: 'tarn', where: 'tmux Session:claude' }]), 'all').members
    expect(members.map(m => miniSpriteFor(m, 0).trim())).toEqual(['[bg]', '[tab]'])
    expect(members.map(aboutOutsider)).toEqual(['a background session', 'a tab you opened'])
    expect(tally(members).map(t => `${t.count} ${t.word}`)).toEqual(['1 tab', '1 background'])
  })

  test('they come after every agent, unless one needs the person', () => {
    const row = (name: string, state: string, managed: boolean) => ({ name, state, managed, cwd: '/p/x', message: '', steps: null })
    const rows = [row('t-busy', 'working', false), row('t-ask', 'waiting', false), row('a-gone', 'gone', true), row('a-busy', 'working', true)]
    expect(parseFleet(JSON.stringify(rows), 'all').members.map(m => m.name)).toEqual(['t-ask', 'a-busy', 'a-gone', 't-busy'])
  })

  test('shared rows and the folded line mark them too', () => {
    const layout = layoutFor([member('a', 'busy'), tab('tarn', 'busy'), member('b', 'busy')], { cols: 60, rows: 2 })
    expect(layout.view === 'packed' && layout.lines.flat().map(c => c.text)).toEqual(['⚙ a', '⚙ [tab] tarn', '⚙ b'])
    expect(foldedLine([member('a', 'celebrating'), tab('tarn', 'napping')], 80)).toContain('[tab] tarn')
  })
})
