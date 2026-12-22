import { describe, expect, test } from 'claude-code/testing'

import {
  CHARACTERS,
  MINI_W,
  SPRITE_H,
  SPRITE_W,
  characterFor,
  compactColumns,
  fleetArgv,
  foldedLine,
  frameFor,
  layoutFor,
  miniFrameFor,
  moreLabel,
  moodFor,
  parseFleet,
  parseSteps,
  quipFor,
  repoFromCwd,
  stepBar,
  tally,
} from './crew'
import type { Layout } from './crew'
import type { Member, Mood } from '../types'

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
    [0, 4, 8, '░░░░░░░░'],
    [2, 4, 8, '████░░░░'],
    [4, 4, 8, '████████'],
    [1, 3, 6, '██░░░░'],
    [1, 3, 0, ''],
  ]
  for (const [done, total, width, bar] of cases) {
    test(`${done}/${total} at ${width}`, () => {
      expect(stepBar({ done, total, note: '' }, width)).toBe(bar)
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
          name: 'bike-endless',
          repo: 'the-letter-station',
          character: 'biker',
          state: 'working',
          mood: 'busy',
          brief: 'Make the bike ride endless',
          steps: { done: 1, total: 4, note: 'track gen' },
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

describe('fleetArgv', () => {
  const cases: [string, { home: string; dotfiles: string }, string][] = [
    ['', { home: '/h', dotfiles: '/d' }, '/d/scripts/fleet.sh'],
    ['', { home: '/h', dotfiles: '' }, '/h/projects/dotfiles/scripts/fleet.sh'],
    ['~/bin/fleet', { home: '/h', dotfiles: '/d' }, '/h/bin/fleet'],
    ['  /opt/fleet  ', { home: '/h', dotfiles: '/d' }, '/opt/fleet'],
  ]
  for (const [option, env, script] of cases) {
    test(`${JSON.stringify(option)} -> ${script}`, () => {
      expect(fleetArgv(option, env)).toEqual([script, 'ls', '--json'])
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
  name,
  repo: '',
  character: 'crab',
  state: '',
  mood,
  brief: '',
  steps,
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
  return { view: layout.view, shown: layout.shown.length, folded: layout.view === 'compact' ? layout.folded.length : 0 }
}

describe('layoutFor', () => {
  const crowd = { busy: 5, celebrating: 8, napping: 2 }
  const cases: [string, Partial<Record<Mood, number>>, number, ReturnType<typeof shapeOf>][] = [
    ['full sprites when they fit exactly', { busy: 3 }, 13, { view: 'full', shown: 3, folded: 0 }],
    ['compact one row short of full', { busy: 3 }, 12, { view: 'compact', shown: 3, folded: 0 }],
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
    ['wide: name, state word, long bar', 80, { nameW: 20, stateW: 11, hasWord: true, barW: 8 }],
    ['medium: the bar shrinks first', 52, { nameW: 20, stateW: 11, hasWord: true, barW: 4 }],
    ['narrow: the state is its glyph', 40, { nameW: 20, stateW: 1, hasWord: false, barW: 4 }],
    ['narrower: just the count', 36, { nameW: 20, stateW: 1, hasWord: false, barW: 0 }],
    ['a name wider than the pane stops at its edge', 20, { nameW: 10, stateW: 1, hasWord: false, barW: 0 }],
  ]
  for (const [name, cols, want] of cases) {
    test(name, () => {
      expect(compactColumns(crew, cols)).toEqual(want)
    })
  }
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
