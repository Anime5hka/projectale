export type Question = {
  file: string
  question: string
  options: string[]
  correct: number
  explanation: string
  quote: string
  concept?: string // what general knowledge it tests; sent back with the answer
  area?: string
  review?: boolean // asked again after a miss
}

export type Card =
  | { status: 'consent' }
  | { status: 'missing' }
  | { status: 'hint' } // the last session here can be analyzed
  | { status: 'failed'; message: string } // the person has to act: log in, wait for limits
  | { status: 'loading' }
  | { status: 'asked'; question: Question; guessing?: boolean; returned?: boolean } // guessing: the person marked a guess; returned: closed unanswered once and asked again
  | { status: 'answered'; question: Question; picked: number | null; guessing?: boolean; back?: boolean } // back: it comes back later

declare module 'claude-code' {
  interface PluginState {
    projectale: { card: Card | null }
  }
}
