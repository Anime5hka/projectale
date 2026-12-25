export type Question = {
  file: string
  question: string
  options: string[]
  correct: number
  explanation: string
  quote: string
  concept?: string // what general knowledge it tests; sent back with the answer
  area?: string
  technology?: string // of the project, e.g. React
  difficulty?: 'easy' | 'medium' | 'hard'
  hint?: string // a leading question shown after a miss, before a second try
  simple?: string // the explanation in everyday words
  review?: boolean // asked again after a miss
  memory?: object // what the scheduler knows about a repeated question; sent back with the answer
}

export type Card =
  | { status: 'consent' }
  | { status: 'missing' }
  | { status: 'hint' } // the last session here can be analyzed
  | { status: 'failed'; message: string } // the person has to act: log in, wait for limits
  | { status: 'loading' }
  | { status: 'asked'; question: Question; guessing?: boolean; returned?: boolean; tried?: number | null; back?: boolean } // guessing: the person marked a guess; returned: closed unanswered once and asked again; tried: the missed first try (null: "don't know"), the hint is on show
  | { status: 'answered'; question: Question; picked: number | null; guessing?: boolean; back?: boolean; second?: boolean; simpler?: boolean } // back: it comes back later; second: the second try; simpler: the simpler words are open

// The review of past sessions offered once after /projectale on, so the dashboard has findings on day one.
export type FirstDay =
  | { status: 'offer'; count: number } // count: past sessions here not reviewed yet
  | { status: 'running'; count: number }
  | { status: 'done'; text: string; failed?: boolean }

declare module 'claude-code' {
  interface PluginState {
    projectale: { card: Card | null; firstDay: FirstDay | null }
  }
}
