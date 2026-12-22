import type { ClientElements } from 'claude-code'

import {
  GAP,
  MINI_W,
  SPRITE_W,
  colorFor,
  compactColumns,
  foldedLine,
  frameFor,
  layoutFor,
  miniFrameFor,
  quipFor,
  stepBar,
  tally,
} from './crew'
import type { CompactColumns } from './crew'
import type { Crew, Member, Mood } from '../types'

export const FRAME_MS = 400
// Quips turn over every ~20 s, not every frame: readable, not jittery.
const QUIP_TICKS = 50
const WAITING = '#e5c07b'
const STATE_COLOR: Partial<Record<Mood, string>> = { tapping: WAITING, dizzy: '#e06c75', busy: '#98c379', celebrating: '#98c379' }

export type Room = { cols: number; rows: number }

type Els = Pick<ClientElements, 'Box' | 'Text'>

const STATE_GLYPH: Record<Mood, string> = {
  busy: '⚙ working',
  tapping: '? needs you',
  napping: '· idle',
  celebrating: '✓ done',
  dizzy: '✗ error',
  gone: '– gone',
  booting: '… starting',
}

const isFaded = (mood: Mood): boolean => mood === 'gone' || mood === 'napping'

const spriteRow = ({ Box, Text }: Els, m: Member, i: number, tick: number, cols: number) => {
  const sprite = frameFor(m.character, m.mood, tick)
  const color = colorFor(m.character)
  const needsYou = m.mood === 'tapping'
  const isDim = isFaded(m.mood)
  const quip = quipFor(m.character, m.mood, m.name, Math.floor(tick / QUIP_TICKS))
  const barW = Math.max(4, Math.min(16, cols - SPRITE_W - 24))
  return (
    // include=all can list two sessions under one name.
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={1} marginTop={GAP}>
      <Box flexDirection="column" width={SPRITE_W} flexShrink={0}>
        {sprite.map((line, y) => (
          <Text key={String(y)} color={needsYou ? WAITING : color} dimColor={isDim}>
            {line}
          </Text>
        ))}
      </Box>
      <Box flexDirection="column" flexGrow={1}>
        <Text wrap="truncate-end">
          <Text bold color={needsYou ? WAITING : undefined} dimColor={isDim}>
            {m.name}
          </Text>
          <Text color={STATE_COLOR[m.mood]} dimColor={isDim}>
            {' '}
            {STATE_GLYPH[m.mood]}
          </Text>
        </Text>
        <Text wrap="truncate-end" dimColor>
          {m.repo ? `${m.repo} · ` : ''}
          <Text italic>{quip}</Text>
        </Text>
        {m.steps ? (
          <Text wrap="truncate-end">
            <Text color={color}>{stepBar(m.steps, barW)}</Text>
            <Text dimColor>
              {' '}
              {m.steps.done}/{m.steps.total}
              {m.steps.note ? ` ${m.steps.note}` : ''}
            </Text>
          </Text>
        ) : (
          <Text wrap="truncate-end" dimColor>
            {m.brief || ' '}
          </Text>
        )}
      </Box>
    </Box>
  )
}

const compactRow = ({ Box, Text }: Els, m: Member, i: number, tick: number, width: CompactColumns) => {
  const color = colorFor(m.character)
  const needsYou = m.mood === 'tapping'
  const isDim = isFaded(m.mood)
  const state = STATE_GLYPH[m.mood]
  const bar = m.steps && width.barW ? `${stepBar(m.steps, width.barW)} ` : ''
  return (
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} height={1}>
      <Box width={MINI_W} flexShrink={0}>
        <Text color={needsYou ? WAITING : color} dimColor={isDim}>
          {miniFrameFor(m.character, m.mood, tick)}
        </Text>
      </Box>
      <Box width={width.nameW} flexShrink={0}>
        <Text wrap="truncate-end" bold color={needsYou ? WAITING : undefined} dimColor={isDim}>
          {m.name}
        </Text>
      </Box>
      <Box width={width.stateW} flexShrink={0}>
        <Text color={STATE_COLOR[m.mood]} dimColor={isDim}>
          {width.hasWord ? state : state.slice(0, 1)}
        </Text>
      </Box>
      <Box flexGrow={1}>
        {m.steps ? (
          <Text wrap="truncate-end">
            <Text color={color}>{bar}</Text>
            <Text dimColor>
              {m.steps.done}/{m.steps.total}
              {m.steps.note ? ` ${m.steps.note}` : ''}
            </Text>
          </Text>
        ) : (
          <Text wrap="truncate-end" dimColor>
            {m.brief || ' '}
          </Text>
        )}
      </Box>
    </Box>
  )
}

export const crewTree = (els: Els, crew: Crew, tick: number, { cols, rows }: Room) => {
  const { Box, Text } = els
  const { view, shown, folded } = layoutFor(crew.members, rows)
  const width = compactColumns(shown, cols)
  return (
    <Box flexDirection="column">
      {crew.members.length === 0 ? (
        <Text bold>no crew aboard</Text>
      ) : (
        <Text wrap="truncate-end">
          {tally(crew.members).map((t, i) => (
            <Text key={t.mood} color={STATE_COLOR[t.mood]} dimColor={isFaded(t.mood)}>
              {i > 0 ? ' · ' : ''}
              {t.count} {t.word}
            </Text>
          ))}
        </Text>
      )}
      {crew.error ? (
        <Text color="red" wrap="truncate-end">
          can't reach fleet: {crew.error}
        </Text>
      ) : null}
      {crew.members.length === 0 && !crew.error ? (
        <Box marginTop={1}>
          <Text dimColor>Launch one: fleet new NAME -p "task"</Text>
        </Box>
      ) : null}
      {shown.map((m, i) => (view === 'full' ? spriteRow(els, m, i, tick, cols) : compactRow(els, m, i, tick, width)))}
      {folded.length > 0 ? (
        <Text wrap="truncate-end" color={STATE_COLOR.celebrating}>
          {foldedLine(folded, cols)}
        </Text>
      ) : null}
    </Box>
  )
}
