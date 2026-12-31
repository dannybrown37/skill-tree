export type Mood = 'busy' | 'tapping' | 'napping' | 'celebrating' | 'dizzy' | 'gone' | 'booting'

export type Steps = { done: number; total: number; note: string }

/** `brief` is the first of `message`, for one row. The times are ready to draw, '' when not known. */
export type Member = {
  id: string
  name: string
  repo: string
  cwd: string
  isManaged: boolean
  /** A session with no window of its own: neither fleet's nor a tab the person opened. */
  isBackground: boolean
  character: string
  state: string
  mood: Mood
  brief: string
  message: string
  steps: Steps | null
  elapsed: string
  left: string
  since: string
}

export type Crew = {
  members: Member[]
  error: string
}

export type UsageWindow = { label: string; percent: number; reset: string }

export type Forecast = { text: string; short: string; isTight: boolean }

/** Ready to draw: `reset` and `asOf` are local-time words, '' when there is nothing to say. */
export type Usage = { windows: UsageWindow[]; asOf: string; forecast: Forecast | null }

/** What `/usage` last said, and when. */
export type UsageCheck = { limits: { kind: string; percentUsed: number; resetsAt?: string }[]; at: number }

declare module 'claude-code' {
  interface PluginState {
    'fleet-crew': {
      crew: Shaped<Crew>
      usage: Shaped<Usage>
      usageReadAt: Shaped<number | null>
      usageCheck: Shaped<UsageCheck | null>
      sound: Shaped<boolean>
    }
  }
}
