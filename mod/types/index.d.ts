export type Question = {
  file: string
  question: string
  options: string[]
  correct: number
  explanation: string
  quote: string
  review?: boolean // asked again after a miss
}

export type Card =
  | { status: 'consent' }
  | { status: 'missing' }
  | { status: 'loading' }
  | { status: 'asked'; question: Question }
  | { status: 'answered'; question: Question; picked: number | null }

declare module 'claude-code' {
  interface PluginState {
    'projectale-quiz': { card: Card | null }
  }
}
