export type Mood = 'busy' | 'tapping' | 'napping' | 'celebrating' | 'dizzy' | 'gone' | 'booting'

export type Steps = { done: number; total: number; note: string }

export type Member = {
  name: string
  repo: string
  character: string
  state: string
  mood: Mood
  brief: string
  steps: Steps | null
}

export type Crew = {
  members: Member[]
  error: string
}

export type UsageWindow = { label: string; percent: number; reset: string }

/** Ready to draw: `reset` and `asOf` are local-time words, '' when there is nothing to say. */
export type Usage = { windows: UsageWindow[]; asOf: string }

/** What `/usage` last said, and when. */
export type UsageCheck = { limits: { kind: string; percentUsed: number; resetsAt?: string }[]; at: number }

declare module 'claude-code' {
  interface PluginState {
    'fleet-crew': {
      crew: Shaped<Crew>
      usage: Shaped<Usage>
      usageReadAt: Shaped<number | null>
      usageCheck: Shaped<UsageCheck | null>
    }
  }
}
