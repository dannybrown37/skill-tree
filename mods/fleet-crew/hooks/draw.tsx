import type { ClientElements } from 'claude-code'

import {
  ACTION_GAP,
  BACK_LABEL,
  GAP,
  JUMP_LABEL,
  MINI_W,
  SPRITE_W,
  STATE_GLYPH,
  aboutOutsider,
  isFleetSafe,
  colorFor,
  compactColumns,
  detailOf,
  foldedLine,
  frameOf,
  miniSpriteFor,
  moreLabel,
  quipFor,
  soundLabel,
  soundTarget,
  spriteFor,
  stepBar,
  tally,
  timeText,
  titleFit,
  usageLine,
} from './crew'
import type { Cell, CompactColumns, Layout, Room } from './crew'
import { needsPerson } from './pace'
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

const agentColor = (m: Member): string | undefined => (m.isManaged ? colorFor(m.name) : undefined)

const nameText = ({ Text }: Els, m: Member, picked: string | null) => (
  <Text wrap="truncate-end" bold inverse={m.id === picked} color={agentColor(m)} dimColor={isFaded(m.mood)}>
    {m.name}
  </Text>
)

// Inverse as well as coloured, so those that need a person stand out without colour.
const stateText = ({ Text }: Els, m: Member, text: string) => (
  <Text bold={needsPerson(m.mood)} inverse={needsPerson(m.mood)} color={STATE_COLOR[m.mood]} dimColor={isFaded(m.mood)}>
    {text}
  </Text>
)

const barText = ({ Text }: Els, m: Member, steps: Steps, width: number) => (
  <Text color={agentColor(m)} backgroundColor={TRACK}>
    {stepBar(steps, width)}
  </Text>
)

const nowText = ({ Text }: Els, m: Member) => (
  <Text wrap="truncate-end" dimColor={isFaded(m.mood)}>
    {m.steps?.note || m.brief || ' '}
  </Text>
)

const stepsText = (m: Member, { done, total }: Steps): string => `${done}/${total}${m.left ? ` · ${m.left}` : ''}`

const titleRow = (els: Els, m: Member, width: number, picked: string | null) => {
  const { Box, Text } = els
  const { hasTime, hasWord, hasRepo } = titleFit(m, width)
  return (
    <Box flexDirection="row" gap={GAP} height={1}>
      <Box flexGrow={1} flexShrink={1}>
        <Text wrap="truncate-end">
          {nameText(els, m, picked)}
          <Text dimColor>{hasRepo ? `  ${m.repo}` : ''}</Text>
        </Text>
      </Box>
      {hasTime ? (
        <Box flexShrink={0}>
          <Text dimColor>{m.elapsed}</Text>
        </Box>
      ) : null}
      <Box flexShrink={0}>{stateText(els, m, hasWord ? (needsPerson(m.mood) ? ` ${STATE_GLYPH[m.mood]} ` : STATE_GLYPH[m.mood]) : STATE_GLYPH[m.mood].slice(0, 1))}</Box>
    </Box>
  )
}

const spriteRow = (els: Els, m: Member, i: number, tick: number, cols: number, picked: string | null) => {
  const { Box, Text } = els
  const quip = aboutOutsider(m) ?? quipFor(m.character, m.mood, m.name, Math.floor(tick / QUIP_TICKS))
  const barW = Math.max(4, Math.min(SPRITE_BAR, cols - SPRITE_W - 24))
  return (
    // include=all can list two sessions under one name.
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} marginTop={GAP}>
      <Box flexDirection="column" width={SPRITE_W} flexShrink={0}>
        {spriteFor(m, tick).map((line, y) => (
          <Text key={String(y)} color={agentColor(m)} dimColor={isFaded(m.mood)}>
            {line}
          </Text>
        ))}
      </Box>
      <Box flexDirection="column" flexGrow={1} flexShrink={1}>
        {titleRow(els, m, cols - SPRITE_W - GAP, picked)}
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
const duoRow = (els: Els, m: Member, i: number, tick: number, gap: number, cols: number, picked: string | null) => {
  const { Box, Text } = els
  return (
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} marginTop={gap}>
      <Box flexDirection="column" width={MINI_W} flexShrink={0}>
        <Text color={agentColor(m)} dimColor={isFaded(m.mood)}>
          {miniSpriteFor(m, tick)}
        </Text>
        {m.steps ? barText(els, m, m.steps, MINI_W) : null}
      </Box>
      <Box flexDirection="column" flexGrow={1} flexShrink={1}>
        {titleRow(els, m, cols - MINI_W - GAP, picked)}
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

const compactRow = (els: Els, m: Member, i: number, tick: number, width: CompactColumns, picked: string | null) => {
  const { Box, Text } = els
  const state = STATE_GLYPH[m.mood]
  return (
    <Box key={`${i}:${m.name}`} flexDirection="row" gap={GAP} height={1}>
      <Box width={MINI_W} flexShrink={0}>
        <Text color={agentColor(m)} dimColor={isFaded(m.mood)}>
          {miniSpriteFor(m, tick)}
        </Text>
      </Box>
      <Box width={width.nameW} flexShrink={0}>
        {nameText(els, m, picked)}
      </Box>
      <Box width={width.stateW} flexShrink={0}>
        {stateText(els, m, width.hasWord ? state : state.slice(0, 1))}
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

const packedRow = ({ Box, Text }: Els, cells: readonly Cell[], y: number, tick: number, more: string, picked: string | null) => (
  <Box key={`packed:${y}`} flexDirection="row" gap={GAP} height={1}>
    {cells.map(({ member: m, text }, x) => (
      <Text key={String(x)} wrap="truncate-end">
        <Text bold={needsPerson(m.mood)} inverse={needsPerson(m.mood)} color={STATE_COLOR[m.mood]} dimColor={!needsPerson(m.mood) && tick % 2 === 1}>
          {text.slice(0, 1)}
        </Text>
        <Text> </Text>
        <Text bold inverse={m.id === picked} color={agentColor(m)}>
          {text.slice(2)}
        </Text>
      </Text>
    ))}
    {more ? <Text dimColor>{more}</Text> : null}
  </Box>
)

const rowsOf = (els: Els, layout: Layout, tick: number, cols: number, picked: string | null) => {
  const { Text } = els
  if (layout.view === 'full') return layout.shown.map((m, i) => spriteRow(els, m, i, tick, cols, picked))
  if (layout.view === 'duo') return layout.shown.map((m, i) => duoRow(els, m, i, tick, i === 0 ? layout.lead : layout.gap, cols, picked))
  if (layout.view === 'packed') {
    const { lines, hidden } = layout
    return lines.map((cells, y) => packedRow(els, cells, y, tick, hidden > 0 && y === lines.length - 1 ? moreLabel(hidden) : '', picked))
  }
  const width = compactColumns(layout.shown, cols)
  return [
    ...layout.shown.map((m, i) => compactRow(els, m, i, tick, width, picked)),
    layout.folded.length > 0 ? (
      <Text key="folded" wrap="truncate-end" dimColor inverse={layout.folded[0]?.id === picked}>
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

const FACT_W = 7
// Actions, a gap and the card, then at least a few facts.
const CARD_ROWS = 10

const factRow = ({ Box, Text }: Els, label: string, text: string) =>
  text ? (
    <Box key={label} flexDirection="row" gap={GAP}>
      <Box width={FACT_W} flexShrink={0}>
        <Text dimColor>{label}</Text>
      </Box>
      <Box flexGrow={1} flexShrink={1}>
        <Text wrap="wrap">{text}</Text>
      </Box>
    </Box>
  ) : null

/** One agent in full. The others that need a person stay on top. */
export const detailTree = (els: Els, crew: Crew, m: Member, tick: number, { cols, rows }: Room) => {
  const { Box, Text } = els
  const { others, hidden } = detailOf(crew.members, m, { cols, rows })
  const { steps } = m
  return (
    <Box flexDirection="column">
      {others.map((cells, y) => packedRow(els, cells, y, 0, hidden > 0 && y === others.length - 1 ? moreLabel(hidden) : '', null))}
      <Text wrap="truncate-end">
        <Text>{BACK_LABEL}</Text>
        <Text>{' '.repeat(ACTION_GAP)}</Text>
        {isFleetSafe(m) ? <Text bold>{JUMP_LABEL}</Text> : <Text dimColor>{aboutOutsider(m) ?? "fleet can't open this one"}</Text>}
        <Text dimColor>{'  ↑↓ next'}</Text>
      </Text>
      {rows >= CARD_ROWS ? spriteRow(els, m, 0, tick, cols, null) : titleRow(els, m, cols, null)}
      <Box flexDirection="column" marginTop={rows >= CARD_ROWS ? GAP : 0}>
        {factRow(els, 'Steps', steps ? `${steps.done} of ${steps.total} done${steps.note ? `, now: ${steps.note}` : ''}` : '')}
        {factRow(els, 'Time', [m.since, m.elapsed && `${m.elapsed} so far`, m.left].filter(Boolean).join(' · '))}
        {factRow(els, 'Repo', m.repo)}
        {factRow(els, 'Folder', m.cwd)}
        {/* fleet may put what the agent asked where its brief was, and does not say which it is. */}
        {factRow(els, needsPerson(m.mood) ? 'Message' : 'Brief', m.message)}
      </Box>
    </Box>
  )
}

/** `isSoundOn`: null where the drawing takes no clicks. */
export const crewTree = (els: Els, crew: Crew, usage: Usage, tick: number, room: Room, picked: string | null, isSoundOn: boolean | null) => {
  const { Box, Text } = els
  const { cols } = room
  const frame = frameOf(crew, usage, room)
  const hasSwitch = isSoundOn !== null && soundTarget(crew.members, frame, cols, isSoundOn) !== null
  return (
    <Box flexDirection="column">
      {frame.hasUsage ? usageRow(els, usage, cols) : null}
      {crew.members.length === 0 ? <Text bold>no crew aboard</Text> : null}
      {frame.hasHeader ? (
        <Box flexDirection="row" height={1} width={cols}>
          <Box flexGrow={1} flexShrink={1}>
            <Text wrap="truncate-end">
              {tally(crew.members).map((t, i) => (
                <Text key={t.word} color={STATE_COLOR[t.mood]} dimColor={isFaded(t.mood)}>
                  {i > 0 ? ' · ' : ''}
                  {t.count} {t.word}
                </Text>
              ))}
            </Text>
          </Box>
          {hasSwitch ? (
            <Box flexShrink={0}>
              <Text dimColor>{soundLabel(isSoundOn)}</Text>
            </Box>
          ) : null}
        </Box>
      ) : null}
      {crew.error ? (
        <Text color="error" wrap="truncate-end">
          can't reach fleet: {crew.error}
        </Text>
      ) : null}
      {crew.members.length === 0 && !crew.error ? (
        <Box marginTop={1}>
          <Text dimColor>Launch one: fleet new NAME -p "task"</Text>
        </Box>
      ) : null}
      {rowsOf(els, frame.layout, tick, cols, picked)}
    </Box>
  )
}
