import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Card, Question } from '../types'

const card = atom({ plugin: 'projectale-quiz', key: 'card' } as const, null)
const PAUSE = 20 * 60 * 1000 // between two questions: each one uses the person's Claude limits

// The program may be on PATH (pipx) or only importable (pip). With -c, drop the project
// folder from the import path, so its files can never run in place of ours.
const RUN_MODULE = 'import sys; sys.path[:] = [p for p in sys.path if p]; from projectale.__main__ import main; main()'
const COMMANDS = [['projectale'], ['python', '-c', RUN_MODULE], ['python3', '-c', RUN_MODULE]]

class NotInstalled extends Error {}
// The program says the person has to act (log in, wait for limits): worth a line above the prompt.
class NeedsAction extends Error {}
const NEEDS_ACTION = 3

// The question comes in the person's language; the words around it follow it.
const LABELS = {
  en: { again: 'Again: ', unknown: "Don't know", close: 'Close', right: 'Right.', wrong: 'Not quite, and that is fine. It is: ', from: 'From ' },
  ru: { again: 'Повтор: ', unknown: 'Не знаю', close: 'Закрыть', right: 'Верно.', wrong: 'Не совсем, и это нормально. Правильно: ', from: 'Из ' },
}
const labelsFor = (question: Question) => (/[а-яё]/i.test(question.question) ? LABELS.ru : LABELS.en)

async function projectale($: EngineInterface, args: string[], stdin?: string) {
  const full = ['ask', '--project', await $.session.cwd(), ...args]
  // Never start programs from the project folder: it may hold its own python.exe.
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
  if (!home) throw new NotInstalled('no home folder to start from')
  for (const command of COMMANDS) {
    try {
      const ran = await $.process.run([...command, ...full], { cwd: home, stdin, timeoutMs: 120_000 })
      // A missing or old program: try the next way to start it.
      if (!/No module named|invalid choice: 'ask'/.test(ran.stderr)) return ran
    } catch {
      // This command does not exist on this computer.
    }
  }
  throw new NotInstalled('the projectale program was not found')
}

async function fetchQuestion($: EngineInterface) {
  try {
    const ran = await projectale($, [])
    if (ran.exitCode === NEEDS_ACTION) throw new NeedsAction(ran.stderr.trim().split('\n')[0])
    if (ran.exitCode !== 0) throw new Error(ran.stderr.trim().split('\n').pop())
    const question: Question = JSON.parse(ran.stdout)
    await update($, card, (): Card => ({ status: 'asked', question }))
  } catch (error) {
    // No question is not worth interrupting the person; a missing program or a step for them is.
    $.ui.log(`projectale: no question (${error instanceof Error ? error.message : error})`)
    await update($, card, (): Card | null => {
      if (error instanceof NotInstalled) return { status: 'missing' }
      if (error instanceof NeedsAction) return { status: 'failed', message: error.message }
      return null
    })
  }
}

async function answer($: EngineInterface, question: Question, picked: number | null) {
  await update($, card, (): Card => ({ status: 'answered', question, picked }))
  await projectale($, ['--save'], JSON.stringify({ ...question, picked }))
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

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'projectale',
      description: 'Questions about your code in this project: on or off',
    })
    return next(e)
  })

  on('command.run', { command: 'projectale' }, async ($, e) => {
    const word = e.args.trim()
    if (word !== 'on' && word !== 'off') return { text: 'Type /projectale on or /projectale off.' }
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

    const isAllowed = await $.store.get(`allow:${await $.session.cwd()}`)
    if (isAllowed === true) await startQuestion($)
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

    if (current.status === 'missing') {
      return (
        <Box flexDirection="column">
          <Text color="warning">Projectale is not installed or is too old.</Text>
          <Text dimColor>pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip</Text>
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
      return (
        <Box flexDirection="column">
          <Text bold>{question.review ? label.again : ''}{question.question}</Text>
          {question.options.map((option, index) => (
            <Button key={`option${index}`} plain hotkey={String(index + 1)} label={option}
              onPress={() => answer($, question, index)} />
          ))}
          <Box>
            <Button key="unknown" plain hotkey="4" label={label.unknown} onPress={() => answer($, question, null)} />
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
          {right ? label.right : label.wrong + question.options[question.correct]}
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
