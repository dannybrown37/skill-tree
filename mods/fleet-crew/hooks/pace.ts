import type { SessionRateLimit } from 'claude-code'

import type { Forecast, Member, Mood } from '../types'

export const MINUTE_MS = 60_000
export const HOUR_MS = 60 * MINUTE_MS
export const DAY_MS = 24 * HOUR_MS

export const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as const

export const clockTime = (ms: number): string => {
  const at = new Date(Math.round(ms / MINUTE_MS) * MINUTE_MS)
  const minutes = at.getMinutes()
  return `${at.getHours() % 12 || 12}${minutes ? `:${String(minutes).padStart(2, '0')}` : ''}${at.getHours() < 12 ? 'am' : 'pm'}`
}

/**
 * What the panel has seen of one agent. `isExact`: `startAt` is a real start, not when the panel first saw it.
 * `stepAt` is when the last step was first seen done: the true end, or later if nobody was looking.
 */
export type Track = { startAt: number; isExact: boolean; done: number | null; stepAt: number; mood: Mood }

export const span = (ms: number): string => {
  const minutes = Math.floor(ms / MINUTE_MS)
  if (minutes < 1) return '<1m'
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ${String(minutes % 60).padStart(2, '0')}m`
  return `${Math.floor(hours / 24)}d ${hours % 24}h`
}

/** An estimate gets no false detail: whole minutes, then steps of five, then of a quarter or a whole hour. */
export const roughSpan = (ms: number): string => {
  const minutes = ms / MINUTE_MS
  const grain = minutes < 20 ? 1 : minutes < 120 ? 5 : minutes < 600 ? 15 : 60
  return span(Math.max(1, Math.round(minutes / grain) * grain) * MINUTE_MS)
}

/** The folder `fleet new` made for the agent; null when it sits in a plain clone. */
export const worktreeOf = (cwd: string): string | null => /^.*?\/[^/]+-worktrees\/[^/]+/.exec(cwd)?.[0] ?? null

/** A new `madeAt` is a new agent: made again under its old name, or a scheduled one that has now begun. */
export const trackNext = (prev: Track | undefined, member: Member, now: number, madeAt: number | null): Track => {
  if (prev && madeAt !== null && madeAt !== prev.startAt) return trackNext(undefined, member, now, madeAt)
  const start = prev ? { startAt: prev.startAt, isExact: prev.isExact, mood: member.mood } : { startAt: madeAt ?? now, isExact: madeAt !== null, mood: member.mood }
  const done = member.steps?.done ?? null
  return { ...start, done, stepAt: prev && done === prev.done ? prev.stepAt : now }
}

export const needsPerson = (mood: Mood): boolean => mood === 'tapping' || mood === 'dizzy'

/** Whether any agent has just come to need a person; one that stays that way is no news. */
export const hasNewCall = (before: ReadonlyMap<string, Track>, members: readonly Member[]): boolean =>
  members.some(m => needsPerson(m.mood) && before.get(m.id)?.mood !== m.mood)

const AT_WORK: readonly Mood[] = ['busy', 'tapping', 'dizzy']

export const elapsedText = (track: Track, mood: Mood, now: number): string => {
  if (!AT_WORK.includes(mood)) return ''
  const ms = Math.max(0, now - track.startAt)
  if (track.isExact) return span(ms)
  return ms < MINUTE_MS ? '' : `${span(ms)}+`
}

const MIN_STEPS = 2
const MAX_LEFT_MS = 8 * HOUR_MS

/** '' unless two steps are done from a known start, and the step in hand is not far over the pace. */
export const leftText = (track: Track, member: Member, now: number): string => {
  const { steps, mood } = member
  if (mood !== 'busy' || !track.isExact || !steps || steps.done < MIN_STEPS || steps.done >= steps.total) return ''
  const pace = (track.stepAt - track.startAt) / steps.done
  const sinceStep = now - track.stepAt
  const left = pace * (steps.total - steps.done) - sinceStep
  if (pace <= 0 || sinceStep > 2 * pace || left <= 0 || left > MAX_LEFT_MS) return ''
  return `≈ ${roughSpan(left)} left`
}

export const withTimes = (member: Member, track: Track, now: number): Member => {
  const day = now - track.startAt < DAY_MS ? '' : `${WEEKDAYS[new Date(track.startAt).getDay()] ?? ''} `
  return {
    ...member,
    elapsed: elapsedText(track, member.mood, now),
    left: leftText(track, member, now),
    since: `${track.isExact ? 'started' : 'first seen'} ${day}${clockTime(track.startAt)}`,
  }
}

const FORECAST_WINDOWS = [
  { kind: 'five_hour', label: '5h', ms: 5 * HOUR_MS },
  { kind: 'seven_day', label: 'week', ms: 7 * DAY_MS },
] as const
// Before a tenth of the window has passed, one busy minute swings the pace.
const MIN_SHARE = 0.1
export const FRESH_MS = 5 * MINUTE_MS

/** Whether the plan's limits last at the average pace since each window began; null when that is not known. */
export const forecastOf = (limits: readonly SessionRateLimit[], readAt: number | null, now: number): Forecast | null => {
  if (readAt === null || now - readAt >= FRESH_MS) return null
  const open = FORECAST_WINDOWS.flatMap(({ kind, label, ms }) => {
    const limit = limits.find(l => l.kind === kind)
    const resetsAt = Date.parse(limit?.resetsAt ?? '')
    if (!limit || resetsAt <= now) return []
    const passed = readAt - (resetsAt - ms)
    // False for a reset time that is missing, too: NaN compares false.
    const isKnown = passed >= ms * MIN_SHARE && passed <= ms
    const fullAt = limit.percentUsed > 0 ? readAt + (passed * (100 - limit.percentUsed)) / limit.percentUsed : Number.POSITIVE_INFINITY
    return [{ label, isKnown, isFull: limit.percentUsed >= 100, fullAt, resetsAt }]
  })
  const full = open.find(w => w.isFull)
  if (full) return { text: `${full.label} is full`, short: `${full.label} full`, isTight: true }
  const known = open.filter(w => w.isKnown)
  const [first] = known.filter(w => w.fullAt < w.resetsAt).sort((a, b) => a.fullAt - b.fullAt)
  if (first) {
    const wait = roughSpan(first.fullAt - now)
    return { text: `${first.label} full in ≈ ${wait}`, short: `${first.label} full ≈ ${wait}`, isTight: true }
  }
  if (known.length === 0) return null
  const who = known.length === open.length ? '' : `${known[0]?.label} `
  return { text: `${who}lasts until the reset at this pace`, short: `${who}lasts`, isTight: false }
}
