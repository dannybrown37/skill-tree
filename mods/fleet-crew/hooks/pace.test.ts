import { describe, expect, test } from 'claude-code/testing'

import { DAY_MS, HOUR_MS, MINUTE_MS, elapsedText, forecastOf, hasNewCall, leftText, roughSpan, span, trackNext, withTimes, worktreeOf } from './pace'
import type { Track } from './pace'
import type { Member, Mood } from '../types'

const M = MINUTE_MS
const working = (done: number | null, total = 6, mood: Mood = 'busy'): Member => ({
  id: 'a',
  name: 'a',
  repo: '',
  cwd: '',
  isManaged: true,
  isBackground: false,
  character: 'crab',
  state: '',
  mood,
  brief: '',
  message: '',
  steps: done === null ? null : { done, total, note: '' },
  elapsed: '',
  left: '',
  since: '',
})

describe('span', () => {
  const cases: [number, string][] = [
    [59_999, '<1m'],
    [M, '1m'],
    [59 * M, '59m'],
    [65 * M, '1h 05m'],
    [25 * HOUR_MS, '1d 1h'],
  ]
  for (const [ms, text] of cases) test(text, () => expect(span(ms)).toBe(text))
})

describe('roughSpan', () => {
  const cases: [number, string][] = [
    [1000, '1m'],
    [7.6 * M, '8m'],
    [33 * M, '35m'],
    [124 * M, '2h 00m'],
    [27.4 * HOUR_MS, '1d 3h'],
  ]
  for (const [ms, text] of cases) test(text, () => expect(roughSpan(ms)).toBe(text))
})

describe('worktreeOf', () => {
  const cases: [string, string | null][] = [
    ['/h/projects/tarn-worktrees/map/docs', '/h/projects/tarn-worktrees/map'],
    ['/h/projects/tarn-worktrees/map', '/h/projects/tarn-worktrees/map'],
    ['/h/projects/tarn', null],
    ['', null],
  ]
  for (const [cwd, root] of cases) test(cwd || '(none)', () => expect(worktreeOf(cwd)).toBe(root))
})

describe('trackNext', () => {
  const at = (over: Partial<Track> = {}): Track => ({ startAt: 100, isExact: true, done: 2, stepAt: 0, mood: 'busy', ...over })
  const cases: [string, Track | undefined, number | null, number | null, Track][] = [
    ['a worktree gives a real start', undefined, 2, 100, at({ stepAt: 900 })],
    ['without one it is first seen now', undefined, 2, null, at({ startAt: 900, isExact: false, stepAt: 900 })],
    ['a finished step is timed', at(), 3, null, at({ done: 3, stepAt: 900 })],
    ['no change keeps the time', at({ stepAt: 500 }), 2, null, at({ stepAt: 500 })],
    ['the same worktree keeps the track', at({ stepAt: 500 }), 2, 100, at({ stepAt: 500 })],
    ['a worktree made since is a new agent', at({ stepAt: 500 }), 1, 700, at({ startAt: 700, done: 1, stepAt: 900 })],
    ['a scheduled agent gets its start once it has one', at({ startAt: 50, isExact: false, stepAt: 50 }), null, 700, at({ startAt: 700, done: null, stepAt: 900 })],
    ['a new plan starts over', at({ stepAt: 500 }), 0, null, at({ done: 0, stepAt: 900 })],
  ]
  for (const [name, prev, done, madeAt, want] of cases) {
    test(name, () => expect(trackNext(prev, working(done), 900, madeAt)).toEqual(want))
  }
})

describe('hasNewCall', () => {
  const seen = (mood: Mood): Map<string, Track> => new Map([['a', { startAt: 0, isExact: true, done: null, stepAt: 0, mood }]])
  const cases: [string, Map<string, Track>, Mood, boolean][] = [
    ['working, now waiting', seen('busy'), 'tapping', true],
    ['working, now an error', seen('busy'), 'dizzy', true],
    ['waiting, now an error', seen('tapping'), 'dizzy', true],
    ['still waiting', seen('tapping'), 'tapping', false],
    ['answered', seen('tapping'), 'busy', false],
    ['finished', seen('busy'), 'celebrating', false],
    ['new, and waiting at once', new Map(), 'tapping', true],
  ]
  for (const [name, before, mood, isNew] of cases) test(name, () => expect(hasNewCall(before, [working(null, 6, mood)])).toBe(isNew))
})

describe('elapsedText', () => {
  const track: Track = { startAt: 0, isExact: true, done: null, stepAt: 0, mood: 'busy' }
  const cases: [string, Track, Mood, number, string][] = [
    ['from a real start', track, 'busy', 12 * M, '12m'],
    ['first seen: at least this long', { ...track, isExact: false }, 'busy', 12 * M, '12m+'],
    ['just seen says nothing', { ...track, isExact: false }, 'busy', 30_000, ''],
    ['waiting still counts', track, 'tapping', 12 * M, '12m'],
    ['done is no longer at work', track, 'celebrating', 12 * M, ''],
    ['a clock behind the file is not negative', { ...track, startAt: 5 * M }, 'busy', 0, '<1m'],
  ]
  for (const [name, t, mood, now, text] of cases) test(name, () => expect(elapsedText(t, mood, now)).toBe(text))
})

describe('leftText', () => {
  const track: Track = { startAt: 0, isExact: true, done: 3, stepAt: 30 * M, mood: 'busy' }
  const cases: [string, Track, Member, number, string][] = [
    ['three steps in 30 minutes, three to go', track, working(3), 30 * M, '≈ 30m left'],
    ['the step in hand counts down', track, working(3), 36 * M, '≈ 25m left'],
    ['one step says too little', track, working(1), 30 * M, ''],
    ['all done', track, working(6), 30 * M, ''],
    ['no steps', track, working(null), 30 * M, ''],
    ['the start is not known', { ...track, isExact: false }, working(3), 30 * M, ''],
    ['stuck: over twice the pace on one step', track, working(3), 51 * M, ''],
    ['the last step ran over', track, working(5), 37 * M, ''],
    ['days old: the pace means nothing', { ...track, stepAt: 3 * DAY_MS }, working(3), 3 * DAY_MS, ''],
    ['waiting for a person has no pace', track, working(3, 6, 'tapping'), 30 * M, ''],
  ]
  for (const [name, t, m, now, text] of cases) test(name, () => expect(leftText(t, m, now)).toBe(text))
})

describe('withTimes', () => {
  const now = new Date(2026, 11, 22, 14, 30).getTime()
  const cases: [string, number, boolean, string][] = [
    ['today', new Date(2026, 11, 22, 14, 5).getTime(), true, 'started 2:05pm'],
    ['days ago', new Date(2026, 11, 20, 9).getTime(), true, 'started Sun 9am'],
    ['no worktree', new Date(2026, 11, 22, 14, 5).getTime(), false, 'first seen 2:05pm'],
  ]
  for (const [name, startAt, isExact, since] of cases) {
    test(name, () => expect(withTimes(working(null), { startAt, isExact, done: null, stepAt: 0, mood: 'busy' }, now).since).toBe(since))
  }
})

describe('forecastOf', () => {
  const now = 100 * DAY_MS
  const limit = (kind: string, percentUsed: number, resetsIn?: number) => ({
    kind,
    percentUsed,
    ...(resetsIn !== undefined && { resetsAt: new Date(now + resetsIn).toISOString() }),
  })
  const five = (percent: number, hoursLeft = 2.5) => limit('five_hour', percent, hoursLeft * HOUR_MS)
  const week = (percent: number, daysLeft = 3.5) => limit('seven_day', percent, daysLeft * DAY_MS)
  const cases: [string, ReturnType<typeof limit>[], string | undefined][] = [
    ['both last', [five(40), week(30)], 'lasts until the reset at this pace'],
    ['the 5 hours run out', [five(75), week(30)], '5h full in ≈ 50m'],
    ['the week runs out', [five(40), week(84)], 'week full in ≈ 16h 00m'],
    ['the one that is full first', [five(75), week(84)], '5h full in ≈ 50m'],
    ['just enough', [five(50), week(50)], 'lasts until the reset at this pace'],
    ['nothing used', [five(0), week(0)], 'lasts until the reset at this pace'],
    ['a window just begun is left out', [five(9, 4.8), week(30)], 'week lasts until the reset at this pace'],
    ['nothing but new windows', [five(9, 4.8)], undefined],
    ['no reset time', [limit('five_hour', 40)], undefined],
    ['full needs no pace', [five(100, 4.9), week(30)], '5h is full'],
    ['no limits', [], undefined],
  ]
  for (const [name, limits, text] of cases) test(name, () => expect(forecastOf(limits, now, now)?.text).toBe(text))

  test('old figures give no forecast', () => {
    expect(forecastOf([five(40)], now - 5 * M, now)).toBeNull()
    expect(forecastOf([five(40)], null, now)).toBeNull()
  })
})
