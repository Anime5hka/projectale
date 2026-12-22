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
// The program speaks the plugin's language, so one screen is never half English, half Russian.
const launches = ($: EngineInterface, lang: Lang): Launch[] => [
  ...PYTHONS.map(python => ({ argv: [...python, '-c', OWN], env: { PROJECTALE_CODE: $.plugin.root, PROJECTALE_LANG: lang } })),
  { argv: ['projectale'], env: { PROJECTALE_LANG: lang } },
]

// No Python, or one too old. On Windows "python" may be only the alias that offers the Microsoft
// Store: it says "Python was not found". An old program from pipx does not know newer commands.
const TOO_OLD = /No module named|invalid choice|unrecognized arguments|Python was not found/

// The words of the plugin itself, in the language the person writes in (see langOf).
type Lang = 'en' | 'ru'
const TEXTS = {
  en: {
    notInstalled: 'Projectale needs Python 3.10 or newer: https://www.python.org/downloads/\n' +
      'Install it (on Windows, tick "Add python.exe to PATH"), then restart Claude Code.',
    missing: 'Projectale needs Python 3.10 or newer.', missingWhere: 'https://www.python.org/downloads/ (then restart Claude Code)',
    consent: 'Projectale: ask questions about your code while Claude works?',
    consentCost: "Claude reads parts of this project's code for them, which uses your limits. Nothing is sent to us.",
    consentHow: 'Type /projectale on to allow, or /projectale off to stop asking.',
    hint: 'Projectale: your last session here can be reviewed. Type /projectale analyze (it uses your limits).',
    on: 'Questions are on for this project. They use your Claude limits.',
    off: 'Questions are off for this project.',
    usage: 'Type /projectale to open the dashboard, or /projectale on, off, plan on, plan off or analyze.',
    planOn: 'From now on in this project, Claude first writes how it understood you, then works. For a big task it waits for your yes.',
    planOff: 'Claude no longer writes how it understood you in this project.',
    running: 'The Projectale dashboard is running: ', stops: 'It stops when this Claude Code session ends.',
    stopped: 'the dashboard stopped.', noOutput: 'Projectale: no output.', loading: 'Projectale is preparing a question…',
    close: 'Close', later: 'Not now', noQuestion: 'no question', notSaved: 'answer not saved',
  },
  ru: {
    notInstalled: 'Projectale нужен Python 3.10 или новее: https://www.python.org/downloads/\n' +
      'Установи его (на Windows отметь «Add python.exe to PATH») и перезапусти Claude Code.',
    missing: 'Projectale нужен Python 3.10 или новее.', missingWhere: 'https://www.python.org/downloads/ (потом перезапусти Claude Code)',
    consent: 'Projectale: задавать вопросы по твоему коду, пока Claude работает?',
    consentCost: 'Для них Claude читает части кода этого проекта, это тратит твои лимиты. Нам ничего не отправляется.',
    consentHow: 'Напиши /projectale on, чтобы разрешить, или /projectale off, чтобы больше не спрашивать.',
    hint: 'Projectale: прошлую сессию здесь можно разобрать. Напиши /projectale analyze (тратит лимиты).',
    on: 'Вопросы для этого проекта включены. Они тратят твои лимиты Claude.',
    off: 'Вопросы для этого проекта выключены.',
    usage: 'Напиши /projectale, чтобы открыть дашборд, или /projectale on, off, plan on, plan off или analyze.',
    planOn: 'Теперь в этом проекте Claude сначала пишет, как он тебя понял, и только потом работает. Большую задачу он начинает только после твоего «да».',
    planOff: 'Claude больше не пишет в этом проекте, как он тебя понял.',
    running: 'Дашборд Projectale работает: ', stops: 'Он остановится, когда закончится эта сессия Claude Code.',
    stopped: 'дашборд остановился.', noOutput: 'Projectale: программа ничего не вывела.', loading: 'Projectale готовит вопрос…',
    close: 'Закрыть', later: 'Не сейчас', noQuestion: 'вопроса нет', notSaved: 'ответ не сохранён',
  },
}

// The language of the person's latest prompt with letters; before any, the one Projectale is set to.
async function langOf($: EngineInterface): Promise<Lang> {
  // A language the person set wins; then the one they write in; then the system's.
  const chosen = await $.env.get('PROJECTALE_LANG')
  if (chosen === 'en' || chosen === 'ru') return chosen
  const saved = await $.store.get('lang')
  if (saved === 'en' || saved === 'ru') return saved
  return /^ru/i.test((await $.env.get('LANG')) ?? '') ? 'ru' : 'en'
}

class NotInstalled extends Error {}
// The program says the person has to act (log in, wait for limits): worth a line above the prompt.
class NeedsAction extends Error {}
const NEEDS_ACTION = 3
// Nothing to ask about yet (the AI has edited no code here): no model was called, so the next
// prompt may try again without waiting out the pause.
const NO_MATERIAL = 4
class NoMaterial extends Error {}

// "How I understood you": seen before the work starts, so a gap in the prompt shows while it is
// cheap to fix. Claude writes it in its own reply, so it is that Claude's understanding, not another
// model's guess, and costs no extra call. Only the person's own messages with a task in them.
const PLAN_FROM: readonly string[] = ['composer', 'bridge']
const PLAN_NOTE = `Projectale "how I understood you" is on: the person wants to see how you understood their message before you work on it.
If this message asks you to do or change something, your very first output is this block, written before any tool call, file read or command, in the language of the message, without emoji:
**How I understood it:** the goal in one sentence, in your own words.
**I will:** the steps and the files, one to three short lines.
**I'm assuming:** what the message does not say and you would decide yourself (scope, formats, behaviour, what stays untouched), or "nothing, it is all said".
**I'll check:** how you will know it works: a test, a command, running the app.
In Russian the labels are: **Понял так:**, **Сделаю:**, **Предполагаю:**, **Проверю:**, and you speak to the person informally, as «ты».
If the work is large (several files or steps) or an assumption could change the result, stop after the block, ask whether that is right, and change nothing until the person answers. Otherwise go on with the work right after the block.
Leave the block out when the message only answers you, confirms or says to continue, or is a question that needs no work.`
const isTask = (text: string) => !text.trim().startsWith('/') && text.trim().split(/\s+/).length >= 3

// The question comes in the person's language; the words around it follow it.
const LABELS = {
  en: {
    again: 'Again: ', unknown: "Don't know", close: 'Close', right: 'Right.', wrong: 'Not quite, and that is fine. It is: ', from: 'From ',
    guess: 'Not sure, guessing', guessing: '✓ Guessing', luckyGuess: 'Right, though a guess.', comesBack: ' It comes back in 3 days to make it stick.',
  },
  ru: {
    again: 'Повтор: ', unknown: 'Не знаю', close: 'Закрыть', right: 'Верно.', wrong: 'Не совсем, и это нормально. Правильно: ', from: 'Из ',
    guess: 'Не уверен, угадываю', guessing: '✓ Угадываю', luckyGuess: 'Верно, хоть и наугад.', comesBack: ' Вопрос вернётся через 3 дня, чтобы закрепить.',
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
  for (const launch of launches($, await langOf($))) {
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

// The last line the program printed about a failure: Python ends a traceback with the error itself.
const failure = (ran: { exitCode: number; stderr: string }) =>
  ran.stderr.trim().split(/\r?\n/).pop() || `exit code ${ran.exitCode}`

// A question closed with 0 before it was answered comes back once, in place of a new one, so no
// limits are spent on another. It is kept per project with a digest of its file, and dropped when its
// code has changed, by the rules of projectale/review.py for questions asked again.
type Closed = { question: Question; digest: string }
const ARCHITECTURE = 'Project architecture' // projectale/exercises.py: the concept of questions on the project itself

// FNV-1a: only tells whether the file changed since the question was closed.
function digest(code: string) {
  let hash = 0x811c9dc5
  for (let i = 0; i < code.length; i++) hash = Math.imul(hash ^ code.charCodeAt(i), 0x01000193)
  return (hash >>> 0).toString(16)
}

// As find_quote in projectale/exercises.py: the quoted lines as they stand in the code, or "".
function findQuote(quote: string, code: string) {
  const wanted = quote.trim().split(/\r?\n/).map(line => line.trim()).slice(0, 4)
  if (!wanted.some(Boolean)) return ''
  const lines = code.split(/\r?\n/)
  for (let start = 0; start + wanted.length <= lines.length; start++) {
    const found = lines.slice(start, start + wanted.length)
    if (!found.every((line, i) => line.trim() === wanted[i])) continue
    const indent = Math.min(...found.filter(line => line.trim()).map(line => line.length - line.trimStart().length))
    return found.map(line => line.slice(indent)).join('\n')
  }
  return ''
}

async function readCode($: EngineInterface, file: string): Promise<string | null> {
  try {
    return String(await $.fs.read(`${await $.session.cwd()}/${file}`))
  } catch {
    return null // the file is gone
  }
}

async function keepClosed($: EngineInterface, question: Question) {
  const code = await readCode($, question.file)
  const closed: Closed = { question, digest: code === null ? '' : digest(code) }
  await $.store.set(`closed:${await $.session.cwd()}`, closed)
}

// The question closed unanswered here, taken once, if its answer still holds (next_due in review.py).
async function takeClosed($: EngineInterface): Promise<Question | null> {
  const key = `closed:${await $.session.cwd()}`
  const closed = (await $.store.get(key)) as Closed | undefined
  if (!closed?.question) return null
  await $.store.delete(key)
  const { question } = closed
  const code = await readCode($, question.file)
  // General knowledge stays true when the code changes; only the quote must still be there to be shown.
  if (question.concept && question.concept !== ARCHITECTURE) {
    return { ...question, quote: code === null ? '' : findQuote(question.quote, code) }
  }
  const holds = code !== null && (question.quote ? findQuote(question.quote, code) !== '' : digest(code) === closed.digest)
  return holds ? question : null
}

async function fetchQuestion($: EngineInterface) {
  try {
    const back = await takeClosed($)
    if (back) {
      await update($, card, (current): Card | null =>
        (current?.status === 'loading' ? { status: 'asked', question: back, returned: true } : current))
      return
    }
    const ran = await projectale($, ['ask', '--project', await $.session.cwd()])
    if (ran.exitCode === NEEDS_ACTION) throw new NeedsAction(ran.stderr.trim().split(/\r?\n/)[0])
    if (ran.exitCode === NO_MATERIAL) throw new NoMaterial(ran.stderr.trim().split(/\r?\n/)[0])
    if (ran.exitCode !== 0) throw new Error(failure(ran))
    const question: Question = JSON.parse(ran.stdout)
    // Only in place of its own "loading": /projectale off meanwhile cleared it.
    await update($, card, (current): Card | null => (current?.status === 'loading' ? { status: 'asked', question } : current))
  } catch (error) {
    // No question is not worth interrupting the person; a missing program or a step for them is.
    $.ui.log(`${TEXTS[await langOf($)].noQuestion} (${error instanceof Error ? error.message : error})`)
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
  // Whether it comes back: a question about a file that is gone does not.
  let back = false
  try {
    const ran = await projectale($, ['ask', '--project', await $.session.cwd(), '--save'], JSON.stringify({ ...question, picked, ...sure }))
    if (ran.exitCode !== 0) throw new Error(failure(ran))
    back = JSON.parse(ran.stdout).back === true
  } catch (error) {
    // Python gone or too slow: the answer still shows, only "comes back" is left out.
    // An older program prints nothing, which lands here too.
    if (!(error instanceof SyntaxError)) $.ui.log(`${TEXTS[await langOf($)].notSaved} (${error instanceof Error ? error.message : String(error)})`)
  }
  await update($, card, current => (current?.status === 'answered' && current.question.question === question.question ? { ...current, back } : current))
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
    return (ran.stdout + '\n' + ran.stderr).replace(/\r\n/g, '\n').trim() || TEXTS[await langOf($)].noOutput
  } catch (error) {
    if (error instanceof NotInstalled) return TEXTS[await langOf($)].notInstalled
    return `Projectale: ${error instanceof Error ? error.message : error}`
  }
}

// The dashboard is a local web server: it runs while this session is open.
let dashboardUrl: string | undefined

async function openDashboard($: EngineInterface) {
  const words = TEXTS[await langOf($)]
  if (dashboardUrl) return words.running + dashboardUrl
  const argv = ['dashboard', '--project', await $.session.cwd()]
  let home: string
  try {
    home = await homeFolder($)
  } catch {
    return words.notInstalled
  }
  for (const launch of launches($, await langOf($))) {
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
        return `${words.running}${url}\n${words.stops}`
      }
    } catch {
      continue // this command does not exist on this computer
    }
    if (!TOO_OLD.test(output)) return `Projectale: ${output.trim().split(/\r?\n/).pop() || words.stopped}`
  }
  return words.notInstalled
}


export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'projectale',
      description: 'Projectale: open the dashboard; on or off for questions; plan on or off; analyze the latest session',
      argumentHint: '[on | off | plan on | plan off | analyze]',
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
    const word = e.args.trim().toLowerCase().split(/\s+/).join(' ')
    if (word === 'analyze') return { text: await analyzeLatest($), isTextDisplayOnly: true }
    // Alone, the command opens the one place to look at everything.
    if (word === '' || word === 'dashboard') return { text: await openDashboard($) }
    const words = TEXTS[await langOf($)]
    if (word === 'plan on' || word === 'plan off') {
      await $.store.set(`plan:${await $.session.cwd()}`, word === 'plan on')
      return { text: word === 'plan on' ? words.planOn : words.planOff }
    }
    if (word !== 'on' && word !== 'off') return { text: words.usage }
    await setAllowed($, word === 'on')
    return { text: word === 'on' ? words.on : words.off }
  })

  on('prompt.submit', async ($, e, next) => {
    const plan = !e.command && PLAN_FROM.includes(e.origin.kind) && isTask(e.text)
      && (await $.store.get(`plan:${await $.session.cwd()}`)) === true
    const result = await next(plan ? { ...e, context: [...(e.context ?? []), PLAN_NOTE] } : e)
    if (e.command) return result
    // The plugin speaks the language the person writes in. Any Russian is enough; English needs a
    // sentence of the person's own, not "ok" or a pasted error, which a Russian speaker sends too.
    const latin = e.text.match(/\b[a-z]{2,}\b/gi) ?? []
    if (/[а-яё]/i.test(e.text)) await $.store.set('lang', 'ru')
    else if (latin.length >= 5 && !e.text.trim().includes('\n')) await $.store.set('lang', 'en')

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
    // Not chosen yet: ask, unless the person closed the question in this session.
    else if (isAllowed === undefined && (await $.store.get(`later:${cwd}`)) !== (await $.session.id())) {
      await update($, card, (): Card => ({ status: 'consent' }))
    }

    return result
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const current = await read($, card)
    if (e.props.hasSurvey || current === null) return next(e)
    const words = TEXTS[await langOf($)]

    const { Box, Button, Text } = $.ui.resolve(e)
    const close = () => update($, card, () => null)

    if (current.status === 'consent') {
      return (
        <Box flexDirection="column">
          <Text bold>{words.consent}</Text>
          <Text dimColor>{words.consentCost}</Text>
          <Text>{words.consentHow}</Text>
          <Button key="close" plain hotkey="0" label={words.later} onPress={async () => {
            await $.store.set(`later:${await $.session.cwd()}`, await $.session.id())
            await close()
          }} />
        </Box>
      )
    }

    if (current.status === 'hint') {
      return (
        <Box flexDirection="column">
          <Text>{words.hint}</Text>
          <Button key="close" plain hotkey="0" label={words.close} onPress={close} />
        </Box>
      )
    }

    if (current.status === 'missing') {
      return (
        <Box flexDirection="column">
          <Text color="warning">{words.missing}</Text>
          <Text dimColor>{words.missingWhere}</Text>
          <Button key="close" plain hotkey="0" label={words.close} onPress={close} />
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
      return e.props.isWorking ? <Text dimColor>{words.loading}</Text> : next(e)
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
            <Button key="close" plain hotkey="0" label={label.close} onPress={async () => {
              await close()
              // Unanswered: it comes back once, at the next question. Closed again, it is dropped.
              if (!current.returned) await keepClosed($, question)
            }} />
          </Box>
        </Box>
      )
    }

    const right = current.picked === question.correct
    return (
      <Box flexDirection="column">
        <Text color={right ? 'success' : 'warning'}>
          {right ? (current.guessing ? label.luckyGuess + (current.back ? label.comesBack : '') : label.right)
            : label.wrong + question.options[question.correct]}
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
