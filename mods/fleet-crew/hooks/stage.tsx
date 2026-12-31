import type { ClientSurface } from 'claude-code'

import { FRAME_MS, crewTree, detailTree } from './draw'
import { agentTargets, detailOf, frameOf, hitAt, soundTarget, stepTo } from './crew'
import type { Action, Room, Target } from './crew'
import type { Crew, Usage } from '../types'

type State = { tick: number; picked: string | null; isOpen: boolean }
type Props = { crew: Crew; usage: Usage; room: Room; isSoundOn: boolean }

const START: State = { tick: 0, picked: null, isOpen: false }
const STEP: Record<string, number> = { up: -1, k: -1, down: 1, j: 1 }
const BACK = ['left', 'backspace', 'q']

// Frames advance on the surface's own clock, so animation costs no hook
// round-trips; reduced motion or an unfocused window holds the frame.
export default function Stage({ crew, usage, room, isSoundOn }: Props, surface: ClientSurface<State>) {
  const set = (next: Partial<State>): void => surface.setState({ ...(surface.state ?? START), ...next })
  if (surface.state === undefined) {
    surface.every(FRAME_MS, () => {
      if (surface.isMotionReduced || !surface.isWindowFocused) return
      set({ tick: (surface.state?.tick ?? 0) + 1 })
    })
    surface.setState(START)
  }
  const { tick, picked, isOpen } = surface.state ?? START
  const { members } = crew
  const member = members.find(m => m.id === picked)
  // One that has left the crew closes, and stays closed if it comes back.
  if (isOpen && !member) set({ isOpen: false })
  const opened = isOpen ? member : undefined

  const frame = frameOf(crew, usage, room)
  const agents = agentTargets(frame, room.cols)
  const drawn = agents.flatMap(t => (t.action.kind === 'open' ? [t.action.id] : []))
  const switchAt = soundTarget(members, frame, room.cols, isSoundOn)
  const targets: readonly Target[] = opened ? detailOf(members, opened, room).targets : switchAt ? [switchAt, ...agents] : agents

  const act = (action: Action | null): void => {
    if (action?.kind === 'open') set({ picked: action.id, isOpen: true })
    if (action?.kind === 'back') set({ isOpen: false })
    if (action?.kind === 'jump' && opened) surface.post({ jump: opened.id })
    if (action?.kind === 'sound') surface.post({ sound: !isSoundOn })
  }
  surface.onPointer(e => {
    if (e.type === 'down' && e.button === 'left') act(hitAt(targets, e.x, e.y))
  })
  surface.onKey(({ key, ctrl, meta }) => {
    if (ctrl || meta) return
    const by = STEP[key]
    // Opened, the keys reach the agents a short panel folds away, too.
    if (by !== undefined) set({ picked: stepTo(opened ? members.map(m => m.id) : drawn, picked, by) })
    else if (key === 'return') act(opened ? { kind: 'jump' } : member ? { kind: 'open', id: member.id } : null)
    else if (BACK.includes(key)) act({ kind: 'back' })
    else if (key === 's') act({ kind: 'sound' })
  })

  const now = surface.isMotionReduced ? 0 : tick
  if (opened) return detailTree(surface.elements, crew, opened, now, room)
  return crewTree(surface.elements, crew, usage, now, room, picked, isSoundOn)
}
