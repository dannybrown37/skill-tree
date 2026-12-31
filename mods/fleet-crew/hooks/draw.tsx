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
  timeText,
  usageFits,
  usageLine,
} from './crew'
import type { Cell, CompactColumns, Layout, Room } from './crew'
import type { Crew, Member, Mood, Steps, Usage } from '../types'

export const FRAME_MS = 400
// Quips turn over every ~20 s, not every frame: readable, not jittery.
const QUIP_TICKS = 50
// Theme keys: each theme has its own shade that reads on its background.
const WAITING = 'warning'
const ERROR = 'error'
const CALM = 'success'
const TRACK = 'subtle'
const STATE_COLOR: Partial<Record<Mood, string>> = { tapping: WAITING, dizzy: ERROR, busy: CALM, celebrating: CALM }
const SPRITE_BAR = 16

type Els = Pick<ClientElements, 'Box' | 'Text'>

const isFaded = (mood: Mood): boolean => mood === 'gone' || mood === 'napping'
const needsDanny = (mood: Mood): boolean => mood === 'tapping' || mood === 'dizzy'

const nameText = ({ Text }: Els, m: Member) => (
  <Text wrap="truncate-end" bold color={colorFor(m.name)} dimColor={isFaded(m.mood)}>
    {m.name}
  </Text>
)

// Inverse as well as coloured, so the ones that need a person stand out without colour.
const stateText = ({ Text }: Els, m: Member, text: string) => (
  <Text bold={needsDanny(m.mood)} inverse={needsDanny(m.mood)} color={STATE_COLOR[m.mood]} dimColor={isFaded(m.mood)}>
    {needsDanny(m.mood) ? ` ${text} ` : text}
  </Text>
)

const barText = ({ Text }: Els, m: Member, steps: Steps, width: number) => (
  <Text color={colorFor(m.name)} backgroundColor={TRACK}>
    {stepBar(steps, width)}
  </Text>
)

/** What it does now; without a step note, its brief. */
const nowText = ({ Text }: Els, m: Member) => (
  <Text wrap="truncate-end" dimColor={isFaded(m.mood)}>
    {m.steps?.note || m.brief || ' '}
  </Text>
)

const stepsText = (m: Member, { done, total }: Steps): string => `${done}/${total}${m.left ? ` · ${m.left}` : ''}`

const titleRow = (els: Els, m: Member) => {
  const { Box, Text } = els
  return (
    <Box flexDirection="row" gap={GAP} height={1}>
      <Box flexGrow={1} flexShrink={1}>
        <Text wrap="truncate-end">
          {nameText(els, m)}
          <Text dimColor>{m.repo ? `  ${m.repo}` : ''}</Text>
        </Text>
      </Box>
      <Box flexShrink={0}>
        <Text dimColor>{m.elapsed}</Text>
      </Box>
      <Box flexShrink={0}>{stateText(els, m, STATE_GLYPH[m.mood])}</Box>
    </Box>
  )
}

const spriteRow = (els: Els, m: Member, i: number, tick: number, cols: number) => {
  const { Box, Text } = els
  const quip = quipFor(m.character, m.mood, m.name, Math.floor(tick / QUIP_TICKS))
  const barW = Math.max(4, Math.min(SPRITE_BAR, cols - SPRITE_W - 24))
  return (
    // include=all can list two sessions under one name.
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} marginTop={GAP}>
      <Box flexDirection="column" width={SPRITE_W} flexShrink={0}>
        {frameFor(m.character, m.mood, tick).map((line, y) => (
          <Text key={String(y)} color={colorFor(m.name)} dimColor={isFaded(m.mood)}>
            {line}
          </Text>
        ))}
      </Box>
      <Box flexDirection="column" flexGrow={1} flexShrink={1}>
        {titleRow(els, m)}
        {nowText(els, m)}
        <Text wrap="truncate-end">
          {m.steps ? barText(els, m, m.steps, barW) : null}
          <Text dimColor>
            {m.steps ? ` ${stepsText(m, m.steps)} · ` : ''}
            <Text italic>{quip}</Text>
          </Text>
        </Text>
      </Box>
    </Box>
  )
}

/** Two rows: the bar sits under the small character, and the text gets the rest. */
const duoRow = (els: Els, m: Member, i: number, tick: number, gap: number) => {
  const { Box, Text } = els
  return (
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} marginTop={gap}>
      <Box flexDirection="column" width={MINI_W} flexShrink={0}>
        <Text color={colorFor(m.name)} dimColor={isFaded(m.mood)}>
          {miniFrameFor(m.character, m.mood, tick)}
        </Text>
        {m.steps ? barText(els, m, m.steps, MINI_W) : null}
      </Box>
      <Box flexDirection="column" flexGrow={1} flexShrink={1}>
        {titleRow(els, m)}
        <Box flexDirection="row" gap={GAP} height={1}>
          <Box flexGrow={1} flexShrink={1}>
            {nowText(els, m)}
          </Box>
          <Box flexShrink={0}>
            <Text dimColor>{m.steps ? stepsText(m, m.steps) : ''}</Text>
          </Box>
        </Box>
      </Box>
    </Box>
  )
}

const compactRow = (els: Els, m: Member, i: number, tick: number, width: CompactColumns) => {
  const { Box, Text } = els
  const state = STATE_GLYPH[m.mood]
  return (
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} height={1}>
      <Box width={MINI_W} flexShrink={0}>
        <Text color={colorFor(m.name)} dimColor={isFaded(m.mood)}>
          {miniFrameFor(m.character, m.mood, tick)}
        </Text>
      </Box>
      <Box width={width.nameW} flexShrink={0}>
        {nameText(els, m)}
      </Box>
      <Box width={width.stateW} flexShrink={0}>
        <Text bold={needsDanny(m.mood)} inverse={needsDanny(m.mood)} color={STATE_COLOR[m.mood]} dimColor={isFaded(m.mood)}>
          {width.hasWord ? state : state.slice(0, 1)}
        </Text>
      </Box>
      {m.steps ? (
        <Box flexShrink={0}>
          <Text>
            {width.barW ? barText(els, m, m.steps, width.barW) : null}
            <Text dimColor>
              {width.barW ? ' ' : ''}
              {`${m.steps.done}/${m.steps.total}`.padEnd(width.countW)}
            </Text>
          </Text>
        </Box>
      ) : null}
      <Box flexGrow={1} flexShrink={1}>
        {nowText(els, m)}
      </Box>
      {width.timeW ? (
        <Box flexShrink={0}>
          <Text dimColor>{timeText(m).padStart(width.timeW)}</Text>
        </Box>
      ) : null}
    </Box>
  )
}

const packedRow = ({ Box, Text }: Els, cells: readonly Cell[], y: number, tick: number, more: string) => (
  <Box key={`packed:${y}`} flexDirection="row" gap={GAP} height={1}>
    {cells.map(({ member: m, text }, x) => (
      <Text key={String(x)} wrap="truncate-end">
        <Text bold={needsDanny(m.mood)} inverse={needsDanny(m.mood)} color={STATE_COLOR[m.mood]} dimColor={!needsDanny(m.mood) && tick % 2 === 1}>
          {text.slice(0, 1)}
        </Text>
        <Text bold color={colorFor(m.name)}>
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
  if (layout.view === 'duo') return layout.shown.map((m, i) => duoRow(els, m, i, tick, layout.gap))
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
    {usageLine(usage, cols).map(({ text, percent, isBar, isTight }, i) => (
      <Text
        key={String(i)}
        color={isTight ? WAITING : percent === null ? undefined : usageColor(percent)}
        backgroundColor={isBar ? TRACK : undefined}
        dimColor={percent === null && !isTight}
      >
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
