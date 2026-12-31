import type { SessionRateLimit } from 'claude-code'

import { DAY_MS, FRESH_MS, WEEKDAYS, clockTime, forecastOf, needsPerson } from './pace'
import type { Crew, Member, Mood, Steps, Usage } from '../types'

export const SPRITE_W = 8
export const SPRITE_H = 3
export const MINI_W = 7
const DUO_H = 2
const BODY_W = 6
const MAX_MEMBERS = 40
const MAX_BRIEF = 120
const MAX_NOTE = 80
const MAX_MESSAGE = 1500
const MAX_TOTAL = 999

type Pose = readonly [string, string, string]

// One line each. busy and party fill MINI_W; the others leave the last column
// to the mood's mark (MINI_MARK).
type Mini = {
  rest: string
  busy: readonly string[]
  nap: string
  party: readonly string[]
  dizzy: string
}

type Character = {
  id: string
  rest: Pose
  busy: readonly Pose[]
  tap: readonly Pose[]
  nap: Pose
  party: readonly Pose[]
  dizzy: Pose
  busyQuips: readonly string[]
  mini: Mini
}

// Bodies are BODY_W wide; the two columns right of them are the aura, where
// the ? bubble, z's and sparkles float.
export const CHARACTERS: Record<string, Character> = {
  tarn: {
    id: 'tarn',
    rest: [' ,,,, ', '<(°°)>', '~~~~~~'],
    busy: [
      [' ,,,, ', '<(°o)>', '~^~~^~'],
      [' ,,,, ', '>(o°)<', '^~~^~~'],
      [' ,,,, ', '<(°o)>', '~~^~~^'],
    ],
    tap: [
      [' ,,,, ', '<(°°)>', '~~~~~/'],
      [' ,,,, ', '<(°°)>', '~~~~~_'],
    ],
    nap: ['      ', ',(--),', '~~~~~~'],
    party: [
      ['<(^^)>', "  ''  ", '~~..~~'],
      [' ,,,, ', '<(^^)>', '~~~~~~'],
    ],
    dizzy: [' ,,,, ', '<(@@)>', '~~~~~~'],
    busyQuips: ['making ripples', 'diving deep', 'stirring the lake', 'fishing for bugs', 'blowing bubbles'],
    mini: {
      rest: '<(°°)>',
      busy: ['<(°o)>~', '>(o°)<^', '<(°o)>-'],
      nap: ',(--),',
      party: ['<(^^)>*', '~(^^)~ '],
      dizzy: '<(@@)>',
    },
  },
  biker: {
    id: 'biker',
    rest: ['  o   ', ' <|\\  ', '(o)(o)'],
    busy: [
      ['  o   ', ' <|\\  ', '(-)(-)'],
      ['  o   ', ' <|<  ', '(\\)(\\)'],
      ['  o   ', ' <|\\  ', '(|)(|)'],
      ['  o   ', ' <|<  ', '(/)(/)'],
    ],
    tap: [
      [' o    ', '/|\\   ', '/ \\(o)'],
      [' o    ', '/|\\   ', '/ |(o)'],
    ],
    nap: ['      ', ' _o\\  ', '(o)(o)'],
    party: [
      [' \\o/  ', '  |\\  ', '(o)(o)'],
      ['  o   ', ' /|\\  ', '(o)(o)'],
    ],
    dizzy: ['  @   ', ' <|\\  ', '(o)(o)'],
    busyQuips: ['pedaling hard', 'wheels a-spinnin’', 'ringing the bell', 'no hands on the spokes', 'kickstand up!'],
    mini: {
      rest: '(o)(o)',
      busy: ['(-)o(-)', '(\\)o(\\)', '(|)o(|)', '(/)o(/)'],
      nap: '(_)(_)',
      party: ['(o)\\o/ ', '(o)/o\\ '],
      dizzy: '(@)(@)',
    },
  },
  robot: {
    id: 'robot',
    rest: ['[o_o] ', '/[=]\\ ', ' d b  '],
    busy: [
      ['[o_o] ', '/[=]-o', ' d b  '],
      ['[0_0]*', '/[=]-O', ' d b  '],
      ['[o_o] ', '/[=]-+', ' d b  '],
    ],
    tap: [
      ['[o_o] ', '/[=]\\ ', ' d b  '],
      ['[o_o] ', '/[=]\\ ', ' d  b '],
    ],
    nap: ['[-_-] ', '/[=]\\ ', ' d b  '],
    party: [
      ['[^_^] ', '\\[=]/ ', ' d b  '],
      ['[^o^] ', '-[=]- ', ' d b  '],
    ],
    dizzy: ['[@_@] ', '/[=]\\ ', ' d b  '],
    busyQuips: ['tightening bolts', 'beep boop, refactoring', 'oiling the gears', 'rewiring the dotfiles', 'calibrating'],
    mini: {
      rest: '[o_o]',
      busy: ['[o_o]-o', '[0_0]-O', '[o_o]-+'],
      nap: '[-_-]',
      party: ['\\[^_^]/', '-[^o^]-'],
      dizzy: '[@_@]',
    },
  },
  wizard: {
    id: 'wizard',
    rest: ['  /\\  ', ' (oo) ', ' /##\\ '],
    busy: [
      ['  /\\ *', ' (oo)/', ' /##\\ '],
      ['  /\\+ ', ' (oo)/', ' /##\\ '],
      ['  /\\ .', ' (oo)/', ' /##\\ '],
    ],
    tap: [
      ['  /\\  ', ' (oo) ', ' /##\\ '],
      ['  /\\  ', ' (oo) ', ' /##| '],
    ],
    nap: ['  /\\  ', ' (--) ', ' /##\\ '],
    party: [
      ['  /\\  ', '\\(^^)/', ' /##\\ '],
      [' */\\* ', ' (^^) ', ' /##\\ '],
    ],
    dizzy: ['  /\\  ', ' (@@) ', ' /##\\ '],
    busyQuips: ['brewing a spell', 'consulting the tome', 'growing new branches', 'waving the wand', 'reading the runes'],
    mini: {
      rest: '^(oo)',
      busy: ['^(oo)/*', '^(oo)/+', '^(oo)/.'],
      nap: '^(--)',
      party: ['\\(^^)/*', '*(^^)* '],
      dizzy: '^(@@)',
    },
  },
  climber: {
    id: 'climber',
    rest: ['  |o  ', '  |\\  ', '  |/\\ '],
    busy: [
      ['  |o/ ', '  |\\  ', '  |/\\ '],
      ['  |\\o ', '  |/  ', '  |\\  '],
    ],
    tap: [
      ['  |o  ', '  |\\  ', '  |/\\ '],
      ['  |o  ', '  |\\  ', '  |/_ '],
    ],
    nap: ['  |   ', '  |(-)', '  |\\_/'],
    party: [
      ['  |\\o/', '  | | ', '  |/ \\'],
      ['  |>o ', '  | |\\', '  |/ \\'],
    ],
    dizzy: ['  |@  ', '  |\\  ', '  |/\\ '],
    busyQuips: ['on belay', 'chalking up', 'reaching for the next hold', 'clipping in', 'scaling the wall'],
    mini: {
      rest: '  |o',
      busy: ['  |o/  ', '  |\\o  '],
      nap: '  |(-)',
      party: ['  |\\o/ ', '  |>o  '],
      dizzy: '  |@',
    },
  },
  crab: {
    id: 'crab',
    rest: ['(\\  /)', '(o..o)', "/ '' \\"],
    busy: [
      ['(\\  /)', '(o..o)', "/ '' \\"],
      ['(|  |)', '(o..o)', "\\ '' /"],
    ],
    tap: [
      ['(\\  /)', '(o..o)', "/ '' \\"],
      ['(\\  /)', '(o..o)', "/ '' |"],
    ],
    nap: ['(\\  /)', '(-..-)', "/ '' \\"],
    party: [
      ['\\/  \\/', '(^..^)', "/ '' \\"],
      ['(\\  /)', '(^..^)', " /''\\ "],
    ],
    dizzy: ['(\\  /)', '(@..@)', "/ '' \\"],
    busyQuips: ['scuttling through code', 'pinching bugs', 'making sideways progress', 'digging in the sand', 'clacking away'],
    mini: {
      rest: '(o..o)',
      busy: ['(o..o)/', '\\(o..o)'],
      nap: '(-..-)',
      party: ['(^..^)/', '\\(^..^)'],
      dizzy: '(@..@)',
    },
  },
}

const REPO_CHARACTER: Record<string, string> = {
  tarn: 'tarn',
  'the-letter-station': 'biker',
  dotfiles: 'robot',
  'skill-tree': 'wizard',
  'git-a-grip': 'climber',
}

const AURA: Record<Mood, readonly Pose[]> = {
  busy: [['  ', '  ', '  ']],
  tapping: [
    ['? ', '  ', '  '],
    [' ?', '  ', '  '],
  ],
  napping: [
    ['  ', 'z ', '  '],
    [' Z', 'z ', '  '],
    ['Z ', ' z', '  '],
  ],
  celebrating: [
    ['* ', '  ', ' *'],
    [' *', '* ', '  '],
  ],
  dizzy: [
    ['@ ', '  ', '  '],
    [' @', '  ', '  '],
  ],
  gone: [['  ', '  ', '  ']],
  booting: [
    ['  ', '  ', '. '],
    ['  ', '  ', '..'],
  ],
}

const MINI_MARK: Record<Exclude<Mood, 'busy' | 'celebrating'>, readonly string[]> = {
  tapping: ['?', ' '],
  napping: ['z', ' ', 'Z'],
  dizzy: ['@', ' '],
  gone: [' '],
  booting: ['.', ' '],
}

const QUIPS: Record<Exclude<Mood, 'busy'>, readonly string[]> = {
  tapping: ['psst… you there?','needs your eyes', 'tap tap tap…', 'your move, captain', 'waiting on you', 'got a question!'],
  napping: ['napping', 'dreaming of green CI', 'zzz…', 'resting its eyes', 'on a coffee break'],
  celebrating: ['ta-da!', 'victory lap!', 'all steps done!', 'nailed it', 'ready for review'],
  dizzy: ['something broke…', 'seeing stars', 'ouch, an error'],
  gone: ['gone home', 'signed off'],
  booting: ['waking up…', 'stretching…', 'lacing its boots'],
}

// Most urgent first: a short panel shows only the top of the list.
const MOOD_WORD: readonly (readonly [Mood, string])[] = [
  ['tapping', 'needs you'],
  ['dizzy', 'error'],
  ['busy', 'working'],
  ['booting', 'starting'],
  ['celebrating', 'done'],
  ['napping', 'idle'],
  ['gone', 'gone'],
]
export const STATE_GLYPH: Record<Mood, string> = {
  busy: '⚙ working',
  tapping: '? needs you',
  napping: '· idle',
  celebrating: '✓ done',
  dizzy: '✗ error',
  gone: '– gone',
  booting: '… starting',
}
const URGENCY = MOOD_WORD.map(([mood]) => mood)

export const characterFor = (repo: string): Character =>
  CHARACTERS[Object.hasOwn(REPO_CHARACTER, repo) ? (REPO_CHARACTER[repo] ?? 'crab') : 'crab'] ?? (CHARACTERS.crab as Character)

const characterById = (id: string): Character => (Object.hasOwn(CHARACTERS, id) ? CHARACTERS[id] : undefined) ?? (CHARACTERS.crab as Character)

export const repoFromCwd = (cwd: string): string => {
  const path = cwd.replace(/\/+$/, '')
  const worktree = /\/([^/]+)-worktrees\/[^/]+/.exec(path)
  if (worktree) return worktree[1] ?? ''
  // A session can sit in a subfolder of a plain clone: the repo is the clone.
  const project = /\/projects\/([^/]+)/.exec(path)
  if (project) return project[1] ?? ''
  return path.slice(path.lastIndexOf('/') + 1)
}

export const moodFor = (state: string, steps: Steps | null): Mood => {
  if (state === 'working') return 'busy'
  if (state === 'waiting') return 'tapping'
  if (state === 'idle') return steps && steps.done >= steps.total ? 'celebrating' : 'napping'
  // `failed`: a scheduled agent that did not start.
  if (state === 'error' || state === 'failed') return 'dizzy'
  if (state === 'exited' || state === 'gone') return 'gone'
  return 'booting'
}

const pick = <T>(list: readonly T[], tick: number): T => list[((tick % list.length) + list.length) % list.length] as T

const bodyFrames = (c: Character, mood: Mood): readonly Pose[] => {
  if (mood === 'busy') return c.busy
  if (mood === 'tapping') return c.tap
  if (mood === 'celebrating') return c.party
  if (mood === 'dizzy') return [c.dizzy]
  if (mood === 'napping' || mood === 'gone') return [c.nap]
  return [c.rest]
}

export const frameFor = (characterId: string, mood: Mood, tick: number): string[] => {
  const body = pick(bodyFrames(characterById(characterId), mood), tick)
  const aura = pick(AURA[mood], tick)
  return body.map((line, i) => line.padEnd(BODY_W).slice(0, BODY_W) + (aura[i] ?? '  '))
}

export const miniFrameFor = (characterId: string, mood: Mood, tick: number): string => {
  const { mini } = characterById(characterId)
  if (mood === 'busy') return pick(mini.busy, tick)
  if (mood === 'celebrating') return pick(mini.party, tick)
  const body = mood === 'dizzy' ? mini.dizzy : mood === 'napping' || mood === 'gone' ? mini.nap : mini.rest
  return body.padEnd(MINI_W - 1) + pick(MINI_MARK[mood], tick)
}

type Outsider = { frame: string[]; mark: string; about: string }

// Windows, never characters, so they can't pass for an agent fleet started.
const TAB: Outsider = { frame: ['╭─────╮ ', '│ tab │ ', '╰─────╯ '], mark: '[tab]', about: 'a tab you opened' }
const BACKGROUND: Outsider = { frame: ['╭─────╮ ', '│ bg  │ ', '╰─────╯ '], mark: '[bg]', about: 'a background session' }

const outsiderOf = (m: Member): Outsider | null => (m.isManaged ? null : m.isBackground ? BACKGROUND : TAB)

export const aboutOutsider = (m: Member): string | null => outsiderOf(m)?.about ?? null

export const spriteFor = (m: Member, tick: number): string[] => outsiderOf(m)?.frame ?? frameFor(m.character, m.mood, tick)

export const miniSpriteFor = (m: Member, tick: number): string => outsiderOf(m)?.mark.padEnd(MINI_W) ?? miniFrameFor(m.character, m.mood, tick)

const markedName = (m: Member): string => [outsiderOf(m)?.mark, m.name].filter(Boolean).join(' ')

const hash = (s: string): number => {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619)
  return h >>> 0
}

export const quipFor = (characterId: string, mood: Mood, name: string, slot: number): string => {
  const list = mood === 'busy' ? characterById(characterId).busyQuips : QUIPS[mood]
  return pick(list, hash(`${name}:${mood}`) + slot)
}

// Mid-tones, so one set reads on dark and light, and none looks like a state colour (amber, red, green).
// Inside tmux Claude Code rounds them to the 256-colour cube, so each is picked to hold there too.
export const AGENT_COLORS = ['#4678d6', '#147f96', '#a04ce1', '#cd4ca0', '#787840', '#4c7896'] as const

export const colorFor = (name: string): string => pick(AGENT_COLORS, hash(name))

const EIGHTHS = ['', '▏', '▎', '▍', '▌', '▋', '▊', '▉'] as const

/** Spaces are the empty part: draw it on a track colour. Only 0 looks empty and only all of it looks full. */
export const stepBar = ({ done, total }: Steps, width: number): string => {
  const cells = width * 8
  const near = Math.round((cells * done) / total)
  const filled = done <= 0 ? 0 : done >= total ? cells : Math.max(1, Math.min(cells - 1, near))
  return ('█'.repeat(Math.floor(filled / 8)) + (EIGHTHS[filled % 8] ?? '')).slice(0, width).padEnd(width)
}

// Text refuses control characters; fleet passes through whatever a brief held.
const clean = (s: string, max: number): string => {
  const line = s.replace(/[\u0000-\u001f\u007f-\u009f]+/g, ' ').replace(/\s+/g, ' ').trim()
  const chars = Array.from(line)
  return chars.length > max ? `${chars.slice(0, max - 1).join('')}…` : line
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

export const parseSteps = (raw: unknown): Steps | null => {
  if (!isRecord(raw)) return null
  const { done, total, note } = raw
  if (!Number.isInteger(done) || !Number.isInteger(total) || (total as number) < 1) return null
  const t = Math.min(MAX_TOTAL, total as number)
  return {
    done: Math.min(t, Math.max(0, done as number)),
    total: t,
    note: typeof note === 'string' ? clean(note, MAX_NOTE) : '',
  }
}

export type Include = 'managed' | 'all'

const memberOf = (row: unknown): Member | null => {
  if (!isRecord(row) || typeof row.name !== 'string' || typeof row.state !== 'string') return null
  const cwd = typeof row.cwd === 'string' ? row.cwd : ''
  const repo = repoFromCwd(cwd)
  const steps = parseSteps(row.steps)
  const message = typeof row.message === 'string' ? row.message : ''
  return {
    // include=all can list two sessions under one name.
    id: `${row.name}\n${cwd}`,
    name: clean(row.name, 60),
    repo: clean(repo, 60),
    cwd: clean(cwd, 300),
    isManaged: row.managed === true,
    isBackground: row.managed !== true && row.where === 'background',
    character: characterFor(repo).id,
    state: clean(row.state, 20),
    mood: moodFor(row.state, steps),
    brief: clean(message, MAX_BRIEF),
    message: clean(message, MAX_MESSAGE),
    steps,
    elapsed: '',
    left: '',
    since: '',
  }
}

/** Whoever needs the person, then fleet's agents, then the other sessions. */
const groupOf = (m: Member): number => (needsPerson(m.mood) ? 0 : m.isManaged ? 1 : 2)

export const parseFleet = (stdout: string, include: Include): Crew => {
  let rows: unknown
  try {
    rows = JSON.parse(stdout)
  } catch {
    return { members: [], error: 'fleet ls --json did not print JSON' }
  }
  if (!Array.isArray(rows)) return { members: [], error: 'fleet ls --json did not print a list' }
  const members = rows
    .filter(row => include === 'all' || (isRecord(row) && row.managed === true))
    .map(memberOf)
    .filter((m): m is Member => m !== null)
    .sort((a, b) => groupOf(a) - groupOf(b) || URGENCY.indexOf(a.mood) - URGENCY.indexOf(b.mood))
    .slice(0, MAX_MEMBERS)
  return { members, error: '' }
}

export type Tally = { mood: Mood; word: string; count: number }

/** How many agents are in each state, then the person's tabs and the background sessions. "working" is there for any agents, so an idle crew says so. */
export const tally = (members: readonly Member[]): Tally[] => {
  const agents = members.filter(m => m.isManaged)
  const background = members.filter(m => m.isBackground).length
  const tabs = members.length - agents.length - background
  return [
    ...MOOD_WORD.map(([mood, word]) => ({ mood, word, count: agents.filter(m => m.mood === mood).length })).filter(
      t => t.count > 0 || (t.mood === 'busy' && agents.length > 0),
    ),
    ...(tabs > 0 ? [{ mood: 'napping' as const, word: tabs === 1 ? 'tab' : 'tabs', count: tabs }] : []),
    ...(background > 0 ? [{ mood: 'napping' as const, word: 'background', count: background }] : []),
  ]
}

const HEADER_ROWS = 1
const FOLD_ROWS = 1
export const USAGE_ROWS = 1
export const GAP = 1

export type Room = { cols: number; rows: number }

export type Cell = { member: Member; text: string }

export type Layout =
  | { view: 'full'; shown: readonly Member[] }
  | { view: 'duo'; shown: readonly Member[]; lead: number; gap: number }
  | { view: 'compact'; shown: readonly Member[]; folded: readonly Member[] }
  | { view: 'packed'; lines: readonly (readonly Cell[])[]; hasHeader: boolean; hidden: number }

const RESTING: readonly Mood[] = ['celebrating', 'napping', 'gone']

/** Full sprites if all fit, else two rows each, else one. Short of that the done fold, then all who rest; the active never scroll away. */
export const layoutFor = (members: readonly Member[], room: Room): Layout => {
  const { rows } = room
  // The blank row under the header and between sprites: one per agent.
  if (HEADER_ROWS + members.length * (SPRITE_H + GAP) <= rows) return { view: 'full', shown: members }
  // The blank rows between agents go first, then the one under the header.
  for (const { lead, gap } of [{ lead: GAP, gap: GAP }, { lead: GAP, gap: 0 }, { lead: 0, gap: 0 }]) {
    if (HEADER_ROWS + lead + members.length * (DUO_H + gap) - gap <= rows) return { view: 'duo', shown: members, lead, gap }
  }
  const active = members.filter(m => !RESTING.includes(m.mood))
  if (HEADER_ROWS + members.length <= rows) return { view: 'compact', shown: members, folded: [] }

  const done = members.filter(m => m.mood === 'celebrating')
  for (const folded of [done, members.filter(m => RESTING.includes(m.mood))]) {
    if (folded.length > 1 && HEADER_ROWS + members.length - folded.length + FOLD_ROWS <= rows) {
      return { view: 'compact', shown: members.filter(m => !folded.includes(m)), folded }
    }
  }
  if (active.length === 0) return { view: 'compact', shown: members, folded: [] }
  // The header still counts the resting.
  if (HEADER_ROWS + active.length <= rows) return { view: 'compact', shown: active, folded: [] }
  return packActive(active, room)
}

/** Usage gives its row up when the agents need it to keep their header. */
export const usageFits = (members: readonly Member[], { cols, rows }: Room): boolean => {
  if (rows <= HEADER_ROWS + USAGE_ROWS) return false
  const layout = layoutFor(members, { cols, rows: rows - USAGE_ROWS })
  return layout.view !== 'packed' || layout.hasHeader
}

export type Frame = { layout: Layout; hasUsage: boolean; hasHeader: boolean; top: number }

/** What the panel draws in this room; `top` is the first agent row. */
export const frameOf = ({ members }: Crew, usage: Usage, room: Room): Frame => {
  const hasUsage = usage.windows.length > 0 && usageFits(members, room)
  const layout = layoutFor(members, hasUsage ? { ...room, rows: room.rows - USAGE_ROWS } : room)
  const hasHeader = members.length > 0 && (layout.view !== 'packed' || layout.hasHeader)
  return { layout, hasUsage, hasHeader, top: (hasUsage ? USAGE_ROWS : 0) + (hasHeader ? HEADER_ROWS : 0) }
}

export type Action = { kind: 'open'; id: string } | { kind: 'back' } | { kind: 'jump' } | { kind: 'sound' }
/** A part of the panel a click lands on, in cells. */
export type Target = { x: number; y: number; w: number; h: number; action: Action }

const cellTargets = (cells: readonly Cell[], y: number): Target[] => {
  let x = 0
  return cells.map(({ member, text }) => {
    const target = { x, y, w: text.length, h: 1, action: { kind: 'open' as const, id: member.id } }
    x += text.length + GAP
    return target
  })
}

/** Where each agent is drawn, in drawing order. The folded line opens the first agent in it. */
export const agentTargets = ({ layout, top }: Frame, cols: number): Target[] => {
  if (layout.view === 'packed') return layout.lines.flatMap((cells, i) => cellTargets(cells, top + i))
  const { h, lead, gap } =
    layout.view === 'full' ? { h: SPRITE_H, lead: GAP, gap: GAP } : layout.view === 'duo' ? { ...layout, h: DUO_H } : { h: 1, lead: 0, gap: 0 }
  const rows = [...layout.shown, ...(layout.view === 'compact' ? layout.folded.slice(0, 1) : [])]
  return rows.map((m, i) => ({ x: 0, y: top + lead + i * (h + gap), w: cols, h, action: { kind: 'open', id: m.id } }))
}

export const SOUND_LABEL = { on: '♪ on', off: '♪ off' } as const

export const soundLabel = (isOn: boolean): string => SOUND_LABEL[isOn ? 'on' : 'off']

export const soundTarget = (members: readonly Member[], frame: Frame, cols: number, isOn: boolean): Target | null => {
  const counts = tally(members).map(t => `${t.count} ${t.word}`).join(' · ')
  const w = soundLabel(isOn).length
  if (!frame.hasHeader || counts.length + GAP + w > cols) return null
  return { x: cols - w, y: frame.top - HEADER_ROWS, w, h: 1, action: { kind: 'sound' } }
}

export const hitAt = (targets: readonly Target[], x: number, y: number): Action | null =>
  targets.find(t => x >= t.x && x < t.x + t.w && y >= t.y && y < t.y + t.h)?.action ?? null

/** The agent `by` places on, stopping at the ends; the first when none is picked. */
export const stepTo = (ids: readonly string[], from: string | null, by: number): string | null => {
  const at = from === null ? -1 : ids.indexOf(from)
  if (at < 0) return ids[0] ?? null
  return ids[Math.max(0, Math.min(ids.length - 1, at + by))] ?? null
}

export const BACK_LABEL = '‹ back'
export const JUMP_LABEL = '⏎ jump to it'

/** fleet reads a leading dash as an option, and a cleaned or cut name is not the agent's own. */
export const isFleetSafe = ({ id, name, isManaged }: Member): boolean => isManaged && /^[\w.][\w./-]*$/.test(name) && id.startsWith(`${name}\n`)

const isMidway = ({ steps }: Member): boolean => steps !== null && steps.done < steps.total

/**
 * Who `/clear` sends home. Partway through its steps, an idle agent may be waiting on a background
 * job, and a gone one was cut off (a tmux or WSL restart), so both stay.
 */
export const leavers = (members: readonly Member[]): string[] =>
  members
    .filter(isFleetSafe)
    .filter(m => m.state === 'exited' || (['gone', 'napping', 'celebrating'].includes(m.mood) && !isMidway(m)))
    .map(m => m.name)

export type Detail = { others: readonly (readonly Cell[])[]; hidden: number; targets: readonly Target[] }

export const ACTION_GAP = 2

/** One agent opened: the others that need a person stay above it, in as many rows as they take. */
export const detailOf = (members: readonly Member[], open: Member, room: Room): Detail => {
  const calling = members.filter(m => m.id !== open.id && needsPerson(m.mood))
  const strip = calling.length > 0 ? packActive(calling, room) : null
  const others = strip?.view === 'packed' ? strip.lines : []
  const y = others.length
  const targets: Target[] = [...others.flatMap(cellTargets), { x: 0, y, w: BACK_LABEL.length, h: 1, action: { kind: 'back' } }]
  if (isFleetSafe(open)) targets.push({ x: BACK_LABEL.length + ACTION_GAP, y, w: JUMP_LABEL.length, h: 1, action: { kind: 'jump' } })
  return { others, hidden: strip?.view === 'packed' ? strip.hidden : 0, targets }
}

export const moreLabel = (hidden: number): string => `+${hidden} more`

const cellText = (m: Member, hasSteps: boolean): string =>
  `${STATE_GLYPH[m.mood].slice(0, GLYPH_W)} ${markedName(m)}${hasSteps && m.steps ? ` ${m.steps.done}/${m.steps.total}` : ''}`

const lineWidth = (line: readonly Cell[]): number => line.reduce((w, c) => w + c.text.length + GAP, -GAP)

const pack = (active: readonly Member[], cols: number, hasSteps: boolean): Cell[][] => {
  const lines: Cell[][] = []
  for (const member of active) {
    const cell = { member, text: clean(cellText(member, hasSteps), Math.max(1, cols)) }
    const last = lines.at(-1)
    if (last && lineWidth([...last, cell]) <= cols) last.push(cell)
    else lines.push([cell])
  }
  return lines
}

/** Several agents to a row. Step counts give way first, then the header; what still cannot fit is counted. */
const packActive = (active: readonly Member[], { cols, rows }: Room): Layout => {
  for (const { hasSteps, hasHeader } of [
    { hasSteps: true, hasHeader: true },
    { hasSteps: false, hasHeader: true },
    { hasSteps: false, hasHeader: false },
  ]) {
    const lines = pack(active, cols, hasSteps)
    if (lines.length + (hasHeader ? HEADER_ROWS : 0) <= rows) return { view: 'packed', lines, hasHeader, hidden: 0 }
  }
  const lines = pack(active, cols, false).slice(0, Math.max(1, rows))
  const last = lines.at(-1) ?? []
  const hiddenNow = (): number => active.length - lines.flat().length
  const spare = (): number => cols - GAP - moreLabel(hiddenNow()).length
  while (last.length > 1 && lineWidth(last) > spare()) last.pop()
  const [only] = last
  if (only && lineWidth(last) > spare()) last[0] = { ...only, text: clean(only.text, Math.max(1, spare())) }
  return { view: 'packed', lines, hasHeader: false, hidden: hiddenNow() }
}

/** Every name whole, or none: a cut list hides who is missing. */
export const foldedLine = (folded: readonly Member[], cols: number): string => {
  const counts = tally(folded)
    .filter(t => t.count > 0)
    .map(t => `${t.count} ${t.word}`)
    .join(' · ')
  const named = [counts, ...folded.map(markedName)].join(' ')
  return named.length <= cols ? named : counts
}

const MIN_REPO = 6

/** The name comes first: a narrow card gives up the repo, the time, then the state's word but not its sign. */
export const titleFit = ({ name, repo, elapsed, mood }: Member, width: number): { hasTime: boolean; hasWord: boolean; hasRepo: boolean } => {
  const left = width - name.length - GAP - STATE_GLYPH[mood].length - (needsPerson(mood) ? 2 : 0)
  const hasTime = elapsed !== '' && left >= elapsed.length + GAP
  return { hasTime, hasWord: left >= 0, hasRepo: repo !== '' && (hasTime || elapsed === '') && left - (hasTime ? elapsed.length + GAP : 0) >= Math.min(repo.length + 2, MIN_REPO) }
}

const GLYPH_W = 1
const STATE_W = 11
const MIN_BAR = 4
const WIDE_BAR = 8
const MIN_NOTE = 12

export const timeText = ({ elapsed, left }: Member): string => [elapsed, left].filter(Boolean).join(' · ')

export type CompactColumns = { nameW: number; stateW: number; hasWord: boolean; barW: number; countW: number; timeW: number }

/** Names come first: a narrow pane gives up the times, then the note, then the state word, then the bar. */
export const compactColumns = (members: readonly Member[], cols: number): CompactColumns => {
  const longest = Math.max(1, ...members.map(m => m.name.length))
  const nameW = Math.max(1, Math.min(longest, cols - MINI_W - GAP - GAP - GLYPH_W))
  const left = cols - MINI_W - GAP - nameW
  const countW = Math.max(0, ...members.map(m => (m.steps ? `${m.steps.done}/${m.steps.total}`.length : 0)))
  const progress = (bar: number): number => GAP + bar + GAP + countW
  const hasWord = left >= GAP + STATE_W + progress(MIN_BAR)
  const stateW = hasWord ? STATE_W : GLYPH_W
  const spare = left - GAP - stateW
  const barW = spare >= progress(WIDE_BAR) + GAP + MIN_NOTE ? WIDE_BAR : spare >= progress(MIN_BAR) ? MIN_BAR : 0
  const noteW = spare - (countW ? progress(barW) : 0) - GAP
  const longestTime = Math.max(0, ...members.map(m => timeText(m).length))
  const timeW = longestTime > 0 && noteW - GAP - longestTime >= MIN_NOTE ? longestTime : 0
  return { nameW, stateW, hasWord, barW, countW, timeW }
}

const WINDOWS = [
  ['five_hour', '5h'],
  ['seven_day', 'week'],
] as const
const resetWord = (at: number, now: number): string => {
  if (Number.isNaN(at)) return ''
  return at - now < DAY_MS ? clockTime(at) : (WEEKDAYS[new Date(at).getDay()] ?? '')
}

/** `readAt`: when this session last heard from the API; null when unknown. */
export const usageOf = (limits: readonly SessionRateLimit[], readAt: number | null, now: number): Usage => {
  const windows = WINDOWS.flatMap(([kind, label]) => {
    const limit = limits.find(l => l.kind === kind)
    if (!limit) return []
    const at = Date.parse(limit.resetsAt ?? '')
    // It has reset since the reading, so the old percentage is wrong.
    if (at <= now) return []
    return [{ label, percent: Math.floor(limit.percentUsed), reset: resetWord(at, now) }]
  })
  const isStale = windows.length > 0 && readAt !== null && now - readAt >= FRESH_MS
  return { windows, asOf: isStale ? clockTime(readAt) : '', forecast: forecastOf(limits, readAt, now) }
}

const REPORT_LINES = [
  ['five_hour', /^Current session: ([\d.]+)% used(.*)$/m],
  ['seven_day', /^Current week \(all models\): ([\d.]+)% used(.*)$/m],
] as const
const RESET = /resets ([A-Z][a-z]{2}) (\d{1,2}), (\d{1,2})(?::(\d{2}))?(am|pm)/
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// `/usage` prints local time and no year, so a reset in January read in December is next year's.
const resetTime = (text: string, now: number): string | undefined => {
  const [, monthName = '', day, hour, minute = '0', half] = RESET.exec(text) ?? []
  const month = MONTHS.indexOf(monthName)
  if (month < 0) return undefined
  const today = new Date(now)
  const year = today.getFullYear() + (month < today.getMonth() ? 1 : 0)
  return new Date(year, month, Number(day), (Number(hour) % 12) + (half === 'pm' ? 12 : 0), Number(minute)).toISOString()
}

/** The limits in what `claude -p /usage` prints; empty when it has none. */
export const parseUsageReport = (report: string, now: number): SessionRateLimit[] =>
  REPORT_LINES.flatMap(([kind, line]) => {
    const found = line.exec(report)
    if (!found) return []
    const resetsAt = resetTime(found[2] ?? '', now)
    return [{ kind, percentUsed: Number(found[1]), ...(resetsAt && { resetsAt }) }]
  })

export type UsagePart = { text: string; percent: number | null; isBar?: true; isTight?: boolean }

type UsageStyle = { bar: number; word: string; forecast: 'text' | 'short' | null }
const USAGE_STYLES: readonly UsageStyle[] = [
  { bar: 10, word: 'resets ', forecast: 'text' },
  { bar: 6, word: 'resets ', forecast: 'text' },
  { bar: 6, word: '', forecast: 'text' },
  { bar: 4, word: '', forecast: 'text' },
  { bar: 6, word: '', forecast: 'short' },
  { bar: 4, word: '', forecast: 'short' },
  { bar: 0, word: '', forecast: 'short' },
  { bar: 0, word: '', forecast: null },
]
const USAGE_GAP = '   '

const usageParts = ({ windows, asOf, forecast }: Usage, style: UsageStyle): UsagePart[] => [
  ...windows.flatMap(({ label, percent, reset }, i) => [
    { text: `${i > 0 ? USAGE_GAP : ''}${label} `, percent: null },
    { text: stepBar({ done: Math.min(100, percent), total: 100, note: '' }, style.bar), percent, isBar: true as const },
    { text: `${style.bar ? ' ' : ''}${percent}%`, percent },
    { text: reset ? ` · ${style.word}${reset}` : '', percent: null },
  ]),
  { text: asOf ? `${USAGE_GAP}as of ${asOf}` : '', percent: null },
  { text: forecast && style.forecast ? `${USAGE_GAP}${forecast[style.forecast]}` : '', percent: null, isTight: forecast?.isTight === true },
]

/** The widest style that fits: the bars shrink, then the words go, then the bars, then the forecast. */
export const usageLine = (usage: Usage, cols: number): UsagePart[] => {
  const styles = USAGE_STYLES.map(style => usageParts(usage, style).filter(part => part.text))
  return styles.find(parts => parts.reduce((w, part) => w + part.text.length, 0) <= cols) ?? styles.at(-1) ?? []
}

// `fleet` is a shell alias, not on PATH, and $.process.run has no shell.
export const fleetScript = (option: string, env: { home: string; dotfiles: string }): string => {
  const configured = option.trim().replace(/^~(?=\/)/, env.home)
  return configured || (env.dotfiles ? `${env.dotfiles}/scripts/fleet.sh` : `${env.home}/projects/dotfiles/scripts/fleet.sh`)
}
