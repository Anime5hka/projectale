import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Card, Question } from '../types'

const card = atom({ plugin: 'projectale', key: 'card' } as const, null)
const PAUSE = 20 * 60 * 1000 // between two questions: each one uses the person's Claude limits

// The plugin ships the program: its Python code is in this plugin's folder, the same version as
// these hooks, so nothing else has to be installed but Python. The code folder goes first on the
// import path and the empty entry (the current folder) is dropped, so no other files named
// projectale can run in place of ours. Python older than 3.10 says so in words TOO_OLD knows.
const OWN = 'import os, sys; sys.version_info < (3, 10) and sys.exit("Python was not found: Projectale needs 3.10 or newer");' +
  ' sys.path[:] = [os.environ["PROJECTALE_CODE"]] + [p for p in sys.path if p];' +
  ' from projectale.__main__ import main; main()'
// "py -3" is the Windows launcher; a program installed with pipx brings its own Python.
const PYTHONS = [['python'], ['python3'], ['py', '-3']]

type Launch = { argv: string[]; env?: Record<string, string> }
const launches = ($: EngineInterface): Launch[] => [
  ...PYTHONS.map(python => ({ argv: [...python, '-c', OWN], env: { PROJECTALE_CODE: $.plugin.root } })),
  { argv: ['projectale'] },
]

// No Python, or one too old. On Windows "python" may be only the alias that offers the Microsoft
// Store: it says "Python was not found". An old program from pipx does not know newer commands.
const TOO_OLD = /No module named|invalid choice|unrecognized arguments|Python was not found/
const NOT_INSTALLED = 'Projectale needs Python 3.10 or newer: https://www.python.org/downloads/\n' +
  'Install it (on Windows, tick "Add python.exe to PATH"), then restart Claude Code.'

class NotInstalled extends Error {}
// The program says the person has to act (log in, wait for limits): worth a line above the prompt.
class NeedsAction extends Error {}
const NEEDS_ACTION = 3
// Nothing to ask about yet (the AI has edited no code here): no model was called, so the next
// prompt may try again without waiting out the pause.
const NO_MATERIAL = 4
class NoMaterial extends Error {}

// The question comes in the person's language; the words around it follow it.
const LABELS = {
  en: {
    again: 'Again: ', unknown: "Don't know", close: 'Close', right: 'Right.', wrong: 'Not quite, and that is fine. It is: ', from: 'From ',
    guess: 'Not sure, guessing', guessing: '✓ Guessing', luckyGuess: 'Right, though a guess. It comes back in 3 days to make it stick.',
  },
  ru: {
    again: 'Повтор: ', unknown: 'Не знаю', close: 'Закрыть', right: 'Верно.', wrong: 'Не совсем, и это нормально. Правильно: ', from: 'Из ',
    guess: 'Не уверен, угадываю', guessing: '✓ Угадываю', luckyGuess: 'Верно, хоть и наугад. Вопрос вернётся через 3 дня, чтобы закрепить.',
  },
}
const labelsFor = (question: Question) => (/[а-яё]/i.test(question.question) ? LABELS.ru : LABELS.en)

// Never start programs from the project folder: it may hold its own python.exe.
async function homeFolder($: EngineInterface) {
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
  if (!home) throw new NotInstalled('no home folder to start from')
  return home
}

// Longer than the program waits for the model (300 s in projectale/llm.py), so its own message comes back.
async function projectale($: EngineInterface, args: string[], stdin?: string, timeoutMs = 6 * 60 * 1000) {
  const home = await homeFolder($)
  for (const launch of launches($)) {
    const started = await $.clock.now()
    try {
      const ran = await $.process.run([...launch.argv, ...args], { cwd: home, stdin, timeoutMs, env: launch.env })
      // A missing or old program: try the next way to start it.
      if (!TOO_OLD.test(ran.stderr)) return ran
    } catch {
      // It started and ran out of time: starting it another way would only run it again.
      if ((await $.clock.now()) - started >= timeoutMs * 0.9) {
        throw new Error(`the program did not finish within ${Math.round(timeoutMs / 60_000)} minutes`)
      }
      // This command does not exist on this computer.
    }
  }
  throw new NotInstalled('no Python 3.10 or newer was found')
}

async function fetchQuestion($: EngineInterface) {
  try {
    const ran = await projectale($, ['ask', '--project', await $.session.cwd()])
    if (ran.exitCode === NEEDS_ACTION) throw new NeedsAction(ran.stderr.trim().split(/\r?\n/)[0])
    if (ran.exitCode === NO_MATERIAL) throw new NoMaterial(ran.stderr.trim().split(/\r?\n/)[0])
    if (ran.exitCode !== 0) throw new Error(ran.stderr.trim().split(/\r?\n/).pop())
    const question: Question = JSON.parse(ran.stdout)
    // Only in place of its own "loading": /projectale off meanwhile cleared it.
    await update($, card, (current): Card | null => (current?.status === 'loading' ? { status: 'asked', question } : current))
  } catch (error) {
    // No question is not worth interrupting the person; a missing program or a step for them is.
    $.ui.log(`projectale: no question (${error instanceof Error ? error.message : error})`)
    if (error instanceof NoMaterial) await $.store.delete(`asked:${await $.session.cwd()}`)
    await update($, card, (current): Card | null => {
      if (current?.status !== 'loading') return current
      if (error instanceof NotInstalled) return { status: 'missing' }
      if (error instanceof NeedsAction) return { status: 'failed', message: error.message }
      return null
    })
  }
}

// A right guess is not counted as known, so it comes back. "Don't know" needs no such mark.
async function answer($: EngineInterface, question: Question, picked: number | null, guessing = false) {
  await update($, card, (): Card => ({ status: 'answered', question, picked, guessing }))
  const sure = picked === null ? {} : { sure: !guessing }
  await projectale($, ['ask', '--project', await $.session.cwd(), '--save'], JSON.stringify({ ...question, picked, ...sure }))
}

// Each question uses the person's Claude limits, so at most one per PAUSE in a project.
async function startQuestion($: EngineInterface) {
  const key = `asked:${await $.session.cwd()}`
  const now = await $.clock.now()
  if (now - Number((await $.store.get(key)) ?? 0) < PAUSE) return
  await $.store.set(key, now)
  await update($, card, (): Card => ({ status: 'loading' }))
  // Not awaited: the person's prompt must not wait for the question.
  $.clock.after(1, () => fetchQuestion($))
}

// Only a typed command allows a project. A digit would not do: someone starting a message
// with "1." would agree to sending code without meaning to.
async function setAllowed($: EngineInterface, isAllowed: boolean) {
  await $.store.set(`allow:${await $.session.cwd()}`, isAllowed)
  await update($, card, () => null)
  if (isAllowed) await startQuestion($)
}

// The person asked for it, so it may use their limits. Up to ten minutes: the most a program may run.
async function analyzeLatest($: EngineInterface) {
  const cwd = await $.session.cwd()
  await update($, card, current => (current?.status === 'hint' ? null : current))
  try {
    // /projectale on is the person's consent, as for questions; without it the program asks in a terminal.
    const allow = (await $.store.get(`allow:${cwd}`)) === true ? ['--allow'] : []
    const ran = await projectale($, ['analyze', '--project', cwd, ...allow], undefined, 10 * 60 * 1000)
    if (ran.exitCode === 0) await $.store.delete(`worked:${cwd}`) // the hint has done its job
    return (ran.stdout + '\n' + ran.stderr).replace(/\r\n/g, '\n').trim() || 'Projectale: no output.'
  } catch (error) {
    if (error instanceof NotInstalled) return NOT_INSTALLED
    return `Projectale: ${error instanceof Error ? error.message : error}`
  }
}

// The dashboard is a local web server: it runs while this session is open.
let dashboardUrl: string | undefined

async function openDashboard($: EngineInterface) {
  if (dashboardUrl) return `The Projectale dashboard is running: ${dashboardUrl}`
  const argv = ['dashboard', '--project', await $.session.cwd()]
  let home: string
  try {
    home = await homeFolder($)
  } catch {
    return NOT_INSTALLED
  }
  for (const launch of launches($)) {
    let output = ''
    try {
      const pieces = $.process.spawn({ argv: [...launch.argv, ...argv], cwd: home, env: launch.env })[Symbol.asyncIterator]()
      for (let piece = await pieces.next(); !piece.done; piece = await pieces.next()) {
        output += piece.value.text
        // Only a port followed by something else is whole: the output comes in pieces of any size.
        const url = output.match(/http:\/\/127\.0\.0\.1:\d+(?=\D)/)?.[0]
        if (!url) continue
        dashboardUrl = url
        // Keep reading, so the server lives on; it stops with the session.
        void (async () => {
          try {
            while (!(await pieces.next()).done);
          } catch {
            // the session or the module ended it
          }
          dashboardUrl = undefined
        })()
        return `The Projectale dashboard is running: ${url}\nIt stops when this Claude Code session ends.`
      }
    } catch {
      continue // this command does not exist on this computer
    }
    if (!TOO_OLD.test(output)) return `Projectale: ${output.trim().split(/\r?\n/).pop() || 'the dashboard stopped.'}`
  }
  return NOT_INSTALLED
}

const USAGE = 'Type /projectale to open the dashboard, or /projectale on, off or analyze.'

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'projectale',
      description: 'Projectale: open the dashboard; on or off for questions; analyze the latest session',
      argumentHint: '[on | off | analyze]',
    })
    // Since the last session here there was work to look at: say so once, never analyze by itself.
    const cwd = await $.session.cwd()
    const worked = await $.store.get(`worked:${cwd}`)
    const id = await $.session.id()
    if (typeof worked === 'string' && worked !== id && (await $.store.get(`allow:${cwd}`)) === true) {
      await $.store.delete(`worked:${cwd}`) // only work in this session offers it again
      await update($, card, (): Card => ({ status: 'hint' }))
    }
    return next(e)
  })

  on('command.run', { command: 'projectale' }, async ($, e) => {
    const word = e.args.trim()
    if (word === 'analyze') return { text: await analyzeLatest($), isTextDisplayOnly: true }
    // Alone, the command opens the one place to look at everything.
    if (word === '' || word === 'dashboard') return { text: await openDashboard($) }
    if (word !== 'on' && word !== 'off') return { text: USAGE }
    await setAllowed($, word === 'on')
    return {
      text: word === 'on'
        ? 'Questions are on for this project. Parts of its code are sent to Anthropic.'
        : 'Questions are off for this project.',
    }
  })

  on('prompt.submit', async ($, e, next) => {
    const result = await next(e)
    if (e.command) return result

    const current = await read($, card)
    // An unanswered question stays. A finished card has been read by now. "loading" is left to
    // the fetch; if that died (a reload), the next question after the pause replaces it.
    if (current?.status === 'asked') return result
    if (current && current.status !== 'loading') await update($, card, () => null)

    const cwd = await $.session.cwd()
    const isAllowed = await $.store.get(`allow:${cwd}`)
    if (isAllowed === true) {
      await $.store.set(`worked:${cwd}`, await $.session.id())
      await startQuestion($)
    }
    else if (isAllowed === undefined) await update($, card, (): Card => ({ status: 'consent' }))

    return result
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const current = await read($, card)
    if (e.props.hasSurvey || current === null) return next(e)

    const { Box, Button, Text } = $.ui.resolve(e)
    const close = () => update($, card, () => null)

    if (current.status === 'consent') {
      return (
        <Box flexDirection="column">
          <Text bold>Projectale: ask questions about your code while Claude works?</Text>
          <Text dimColor>Parts of this project's code are sent to Anthropic and use your limits.</Text>
          <Text>Type /projectale on to allow, or /projectale off to stop asking.</Text>
        </Box>
      )
    }

    if (current.status === 'hint') {
      return (
        <Box flexDirection="column">
          <Text>Projectale: your last session here can be analyzed. Type /projectale analyze (it uses your limits).</Text>
          <Button key="close" plain hotkey="0" label="Close" onPress={close} />
        </Box>
      )
    }

    if (current.status === 'missing') {
      return (
        <Box flexDirection="column">
          <Text color="warning">Projectale needs Python 3.10 or newer.</Text>
          <Text dimColor>https://www.python.org/downloads/ (then restart Claude Code)</Text>
          <Button key="close" plain hotkey="0" label="Close" onPress={close} />
        </Box>
      )
    }

    if (current.status === 'failed') {
      return (
        <Box flexDirection="column">
          <Text color="warning">Projectale: {current.message}</Text>
          <Button key="close" plain hotkey="0" label={/[а-яё]/i.test(current.message) ? LABELS.ru.close : LABELS.en.close}
            onPress={close} />
        </Box>
      )
    }

    if (current.status === 'loading') {
      return e.props.isWorking ? <Text dimColor>projectale is preparing a question…</Text> : next(e)
    }

    const { question } = current
    const label = labelsFor(question)
    if (current.status === 'asked') {
      const guessing = current.guessing === true
      const toggle = () => update($, card, now => (now?.status === 'asked' ? { ...now, guessing: !guessing } : now))
      return (
        <Box flexDirection="column">
          <Text bold>{question.review ? label.again : ''}{question.question}</Text>
          {question.options.map((option, index) => (
            <Button key={`option${index}`} plain hotkey={String(index + 1)} label={option}
              onPress={() => answer($, question, index, guessing)} />
          ))}
          <Box>
            <Button key="unknown" plain hotkey="4" label={label.unknown} onPress={() => answer($, question, null)} />
            <Text>   </Text>
            <Text>   </Text>
            <Button key="guess" plain hotkey="5" label={guessing ? label.guessing : label.guess} onPress={toggle} />
            <Text>   </Text>
            <Button key="close" plain hotkey="0" label={label.close} onPress={close} />
          </Box>
        </Box>
      )
    }

    const right = current.picked === question.correct
    return (
      <Box flexDirection="column">
        <Text color={right ? 'success' : 'warning'}>
          {right ? (current.guessing ? label.luckyGuess : label.right) : label.wrong + question.options[question.correct]}
        </Text>
        <Text>{question.explanation}</Text>
        {!right && question.quote !== '' && (
          <Box flexDirection="column" marginTop={1}>
            <Text dimColor>{label.from}{question.file}</Text>
            {question.quote.split('\n').map(line => (
              <Text color="suggestion" wrap="truncate">  {line}</Text>
            ))}
          </Box>
        )}
        <Button key="close" plain hotkey="0" label={label.close} onPress={close} />
      </Box>
    )
  })
}
