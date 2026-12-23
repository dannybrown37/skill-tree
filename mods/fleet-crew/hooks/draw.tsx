import type { ClientElements } from 'claude-code'

import {
  GAP,
  MINI_W,
  SPRITE_W,
  STATE_GLYPH,
  USAGE_ROWS,
  colorFor,
  compactColumns,
  foldedLine,
  frameFor,
  layoutFor,
  miniFrameFor,
  moreLabel,
  quipFor,
  stepBar,
  tally,
  usageFits,
  usageLine,
} from './crew'
import type { Cell, CompactColumns, Layout, Room } from './crew'
import type { Crew, Member, Mood, Usage } from '../types'

export const FRAME_MS = 400
// Quips turn over every ~20 s, not every frame: readable, not jittery.
const QUIP_TICKS = 50
const WAITING = '#e5c07b'
const ERROR = '#e06c75'
const CALM = '#98c379'
const STATE_COLOR: Partial<Record<Mood, string>> = { tapping: WAITING, dizzy: ERROR, busy: CALM, celebrating: CALM }

type Els = Pick<ClientElements, 'Box' | 'Text'>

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

const packedRow = ({ Box, Text }: Els, cells: readonly Cell[], y: number, tick: number, more: string) => (
  <Box key={`packed:${y}`} flexDirection="row" gap={GAP} height={1}>
    {cells.map(({ member: m, text }, x) => (
      <Text key={String(x)} wrap="truncate-end">
        <Text color={STATE_COLOR[m.mood]} dimColor={tick % 2 === 1}>
          {text.slice(0, 1)}
        </Text>
        <Text bold color={m.mood === 'tapping' ? WAITING : colorFor(m.character)}>
          {text.slice(1)}
        </Text>
      </Text>
    ))}
    {more ? <Text dimColor>{more}</Text> : null}
  </Box>
)

const rowsOf = (els: Els, layout: Layout, tick: number, cols: number) => {
  const { Text } = els
  if (layout.view === 'full') return layout.shown.map((m, i) => spriteRow(els, m, i, tick, cols))
  if (layout.view === 'packed') {
    const { lines, hidden } = layout
    return lines.map((cells, y) => packedRow(els, cells, y, tick, hidden > 0 && y === lines.length - 1 ? moreLabel(hidden) : ''))
  }
  const width = compactColumns(layout.shown, cols)
  return [
    ...layout.shown.map((m, i) => compactRow(els, m, i, tick, width)),
    layout.folded.length > 0 ? (
      <Text key="folded" wrap="truncate-end" dimColor>
        {foldedLine(layout.folded, cols)}
      </Text>
    ) : null,
  ]
}

const usageColor = (percent: number): string => (percent >= 90 ? ERROR : percent >= 75 ? WAITING : CALM)

const usageRow = ({ Text }: Els, usage: Usage, cols: number) => (
  <Text wrap="truncate-end">
    {usageLine(usage, cols).map(({ text, percent }, i) => (
      <Text key={String(i)} color={percent === null ? undefined : usageColor(percent)} dimColor={percent === null}>
        {text}
      </Text>
    ))}
  </Text>
)

export const crewTree = (els: Els, crew: Crew, usage: Usage, tick: number, room: Room) => {
  const { Box, Text } = els
  const { cols } = room
  const hasUsage = usage.windows.length > 0 && usageFits(crew.members, room)
  const layout = layoutFor(crew.members, hasUsage ? { cols, rows: room.rows - USAGE_ROWS } : room)
  const hasHeader = layout.view !== 'packed' || layout.hasHeader
  return (
    <Box flexDirection="column">
      {hasUsage ? usageRow(els, usage, cols) : null}
      {crew.members.length === 0 ? (
        <Text bold>no crew aboard</Text>
      ) : hasHeader ? (
        <Text wrap="truncate-end">
          {tally(crew.members).map((t, i) => (
            <Text key={t.mood} color={STATE_COLOR[t.mood]} dimColor={isFaded(t.mood)}>
              {i > 0 ? ' · ' : ''}
              {t.count} {t.word}
            </Text>
          ))}
        </Text>
      ) : null}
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
      {rowsOf(els, layout, tick, cols)}
    </Box>
  )
}
