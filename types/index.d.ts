export type Question = {
  file: string
  place?: string // the file to show with it; empty where the question is not about any file
  question: string
  options: string[]
  correct: number
  explanation: string
  quote: string
  concept?: string // what general knowledge it tests; sent back with the answer
  area?: string
  technology?: string // of the project, e.g. React
  difficulty?: 'easy' | 'medium' | 'hard'
  hint?: string // a leading question, shown before the answer if the person asks for it
  simple?: string // the explanation in everyday words
  made?: string // which version of the file a question on the project is about; sent back with the answer
  read?: { name?: string; url?: string } // where to read about it; empty if no source has it
  review?: boolean // asked again
  known?: boolean // and why: false after a miss or a hint, true to check it is remembered
  memory?: object // what the scheduler knows about a repeated question; sent back with the answer
}

// The person thinks the question is wrong: Claude is checking it, what came out, or why it could not.
export type Doubt =
  | { status: 'checking' }
  | { status: 'checked'; bad: boolean; why: string }
  | { status: 'failed'; message: string }

export type Card =
  | { status: 'consent' }
  | { status: 'missing' }
  | { status: 'hint' } // the last session here can be analyzed
  | { status: 'failed'; message: string } // the person has to act: log in, wait for limits
  | { status: 'loading' }
  | { status: 'asked'; question: Question; hinted?: boolean; hidden?: boolean; returned?: boolean; answers?: boolean } // hinted: the hint was opened; hidden: and then hidden again; returned: closed unanswered once and asked again; answers: in a low window, the answers are shown in place of the question
  | { status: 'answered'; question: Question; picked: number; hinted?: boolean; back?: boolean; level?: '' | 'easy' | 'medium' | 'hard'; changed?: boolean; simpler?: boolean; saved?: boolean; doubt?: Doubt } // changed: Claude has rewritten the code it is about; level: the new one in its technology, if it went up; back: it comes back later; simpler: the simpler words are open; saved: the answer is stored, so a wrong question can be taken back

// The review of past sessions offered once after /projectale on, so the dashboard has findings on day one.
export type FirstDay =
  | { status: 'offer'; count: number } // count: past sessions here not reviewed yet
  | { status: 'running'; count: number }
  | { status: 'done'; text: string; failed?: boolean }

declare module 'claude-code' {
  interface PluginState {
    projectale: { card: Card | null; firstDay: FirstDay | null; stray: boolean; asks: boolean } // stray: a lone digit stands in the prompt line, so the keys of the question do nothing; asks: Claude Code is about to ask for permission
  }
}
