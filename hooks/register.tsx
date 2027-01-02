import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Card, Doubt, FirstDay, Question } from '../types'

const card = atom({ plugin: 'projectale', key: 'card' } as const, null)
const firstDay = atom({ plugin: 'projectale', key: 'firstDay' } as const, null)
const stray = atom({ plugin: 'projectale', key: 'stray' } as const, false)
const asks = atom({ plugin: 'projectale', key: 'asks' } as const, false)
const PAUSE = 10 * 60 * 1000 // between two questions: each one uses the person's Claude limits
const TOPICS_SHOWN = 6 // the latest topics of today in /projectale
const LOG_DELAY = 3000 // Claude Code has written the new file into the session's log by then
let isNoCodeYet = false // the last try found nothing to ask about
let isNoCodeSaid = false
let pastReview = '' // how the review of past sessions ended: its line above the prompt is gone by the next message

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

// The Russian form for a number: 1 сессия, 2 сессии, 5 сессий.
function ruForm(n: number, one: string, few: string, many: string) {
  const last = n % 10
  const lastTwo = n % 100
  if (last === 1 && lastTwo !== 11) return one
  return last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14) ? few : many
}
const enSessions = (n: number) => (n === 1 ? '1 session' : `${n} sessions`)
const ruSessions = (n: number) => `${n} ${ruForm(n, 'сессию', 'сессии', 'сессий')}`

// The words of the plugin itself, in the language the person writes in (see langOf).
type Lang = 'en' | 'ru'
const TEXTS = {
  en: {
    notInstalled: 'Projectale needs Python 3.10 or newer: https://www.python.org/downloads/\n' +
      'Install it (on Windows, tick "Add python.exe to PATH"), then restart Claude Code.',
    missing: 'Projectale needs Python 3.10 or newer.', missingWhere: 'https://www.python.org/downloads/ (then restart Claude Code)',
    consent: 'Projectale: ask questions about your code while Claude works?',
    consentCost: "Claude reads your recent prompts and parts of this project's code for them, which uses your limits. Nothing is sent to us.",
    consentHow: 'Type /projectale on to allow, or /projectale off to stop asking.',
    hint: 'Projectale: your last session here can be reviewed. Type /projectale analyze (it uses your limits).',
    on: (folder: string) => `Questions are on for the folder ${folder}: short ones about the technologies in your code, while Claude works. Five questions take about 5,000 tokens of your Claude limits. They start easy and get harder as you answer right. To choose the level yourself, type /projectale.`,
    off: 'Questions are off for this project.',
    usage: 'Type /projectale to open the dashboard, or /projectale on, off, plan on, plan off or analyze.',
    planOn: 'From now on in this project, Claude first writes how it understood you, then works. If something important is not said, it asks you to add it. For a big task it waits for your yes.',
    planOff: 'Claude no longer writes how it understood you in this project.',
    running: 'The Projectale dashboard is running: ', stops: 'It stops when this Claude Code session ends.',
    stateOn: 'Questions: on', stateOff: 'Questions: off. To turn them on: /projectale on',
    making: ', one is being made', next: ', the next one comes while Claude works on your task',
    wait: (minutes: number) => `, the next one in ${minutes} min or later`,
    today: 'Topics today: ',
    score: (answered: number, right: number, back: number) => `. Answered ${answered}, right ${right}${back ? `. ${back} will come back: wrong, or answered with the hint` : ''}`,
    level: 'Level of questions: ',
    sent: 'What is sent to Claude: https://github.com/Anime5hka/projectale/blob/main/docs/privacy.md',
    pastDone: (n: number, found: number, ideas: number) => `Past sessions reviewed: ${n}, findings: ${found}, ideas: ${ideas}`,
    unread: (n: number) => `Not reviewed yet: ${enSessions(n)}. To review the latest: /projectale analyze`,
    planIsOn: 'Plan before a task: on', planIsOff: 'Plan before a task: off. To turn it on: /projectale plan on',
    stopped: 'the dashboard stopped.', noOutput: 'Projectale: no output.', loading: 'Projectale is preparing a question…',
    close: 'Close', later: 'Not now', noQuestion: 'no question', noCodeYet: 'the first question comes when Claude writes code here', notSaved: 'answer not saved',
    offer: (n: number) => `Projectale: review ${n === 1 ? 'your last session' : `your last ${n} sessions`} here now? The dashboard will show what you could have said or checked better.`,
    offerCost: 'It uses your Claude limits and takes a few minutes. You can keep working meanwhile.',
    offerYes: 'Review now', offerNo: 'No, thanks', asks: 'Claude is about to ask for permission. The digits will answer that.',
    reviewing: (n: number) => `Projectale is reviewing ${n === 1 ? 'your latest session' : `your last ${n} sessions`}…`,
    reviewed: (n: number, found: number, ideas: number) => `Projectale reviewed ${enSessions(n)}: ${[
      ...(found ? [found === 1 ? '1 finding' : `${found} findings`] : []), ...(ideas ? [ideas === 1 ? '1 idea for next time' : `${ideas} ideas for next time`] : []),
    ].join(', ') || 'nothing to fix'}. Type /projectale to see the reports.`,
    reviewedNone: 'Projectale: those sessions were already reviewed. Type /projectale to see the reports.',
  },
  ru: {
    notInstalled: 'Projectale нужен Python 3.10 или новее: https://www.python.org/downloads/\n' +
      'Установи его (на Windows отметь «Add python.exe to PATH») и перезапусти Claude Code.',
    missing: 'Projectale нужен Python 3.10 или новее.', missingWhere: 'https://www.python.org/downloads/ (потом перезапусти Claude Code)',
    consent: 'Projectale: задавать вопросы по твоему коду, пока Claude работает?',
    consentCost: 'Для них Claude читает твои последние запросы и части кода этого проекта, это тратит твои лимиты. Нам ничего не отправляется.',
    consentHow: 'Напиши /projectale on, чтобы разрешить, или /projectale off, чтобы больше не спрашивать.',
    hint: 'Projectale: прошлую сессию здесь можно разобрать. Напиши /projectale analyze (тратит лимиты).',
    on: (folder: string) => `Вопросы включены для папки ${folder}: короткие, о технологиях в твоём коде, пока Claude работает. Пять вопросов тратят около 5 тысяч токенов из твоих лимитов Claude. Сначала они лёгкие, от верных ответов становятся сложнее. Выбрать уровень можно самому: напиши /projectale.`,
    off: 'Вопросы для этого проекта выключены.',
    usage: 'Напиши /projectale, чтобы открыть дашборд, или /projectale on, off, plan on, plan off или analyze.',
    planOn: 'Теперь в этом проекте Claude сначала пишет, как он тебя понял, и только потом работает. Если не сказано что-то важное, он попросит дописать. Большую задачу он начинает только после твоего «да».',
    planOff: 'Claude больше не пишет в этом проекте, как он тебя понял.',
    running: 'Дашборд Projectale работает: ', stops: 'Он остановится, когда закончится эта сессия Claude Code.',
    stateOn: 'Вопросы: включены', stateOff: 'Вопросы: выключены. Включить: /projectale on',
    making: ', один готовится', next: ', следующий появится, пока Claude выполняет задачу',
    wait: (minutes: number) => `, следующий не раньше чем через ${minutes} мин`,
    today: 'Темы за сегодня: ',
    score: (answered: number, right: number, back: number) => `. Отвечено: ${answered}, верно: ${right}${back ? `. Вернётся: ${back}, с ошибкой или с подсказкой` : ''}`,
    level: 'Уровень вопросов: ',
    sent: 'Что отправляется Claude: https://github.com/Anime5hka/projectale/blob/main/docs/privacy.ru.md',
    pastDone: (n: number, found: number, ideas: number) => `Разобрано прошлых сессий: ${n}, замечаний: ${found}, идей: ${ideas}`,
    unread: (n: number) => `Ещё не ${ruForm(n, 'разобрана', 'разобраны', 'разобрано')} ${n} ${ruForm(n, 'сессия', 'сессии', 'сессий')}. Разобрать последнюю: /projectale analyze`,
    planIsOn: 'План перед задачей: включён', planIsOff: 'План перед задачей: выключен. Включить: /projectale plan on',
    stopped: 'дашборд остановился.', noOutput: 'Projectale: программа ничего не вывела.', loading: 'Projectale готовит вопрос…',
    close: 'Закрыть', later: 'Не сейчас', noQuestion: 'вопроса нет', noCodeYet: 'первый вопрос появится, когда Claude напишет здесь код', notSaved: 'ответ не сохранён',
    offer: (n: number) => `Projectale: разобрать ${n === 1 ? 'твою прошлую сессию' : `${n} ${ruForm(n, 'прошлую сессию', 'прошлые сессии', 'прошлых сессий')}`} здесь сейчас? В дашборде будет видно, что можно было лучше сказать или проверить.`,
    offerCost: 'Это тратит твои лимиты Claude и занимает несколько минут. Работать можно дальше.',
    offerYes: 'Разобрать', offerNo: 'Не надо', asks: 'Сейчас Claude спросит разрешение. Цифры будут отвечать ему.',
    reviewing: (n: number) => `Projectale разбирает ${n === 1 ? 'твою последнюю сессию' : `${n} ${ruForm(n, 'прошлую сессию', 'прошлые сессии', 'прошлых сессий')}`}…`,
    reviewed: (n: number, found: number, ideas: number) => `Projectale разобрал ${ruSessions(n)}: ${[
      ...(found ? [`${found} ${ruForm(found, 'замечание', 'замечания', 'замечаний')}`] : []), ...(ideas ? [`${ideas} ${ruForm(ideas, 'идея', 'идеи', 'идей')} на следующий раз`] : []),
    ].join(', ') || 'исправлять нечего'}. Напиши /projectale, чтобы посмотреть отчёты.`,
    reviewedNone: 'Projectale: эти сессии уже разобраны. Напиши /projectale, чтобы посмотреть отчёты.',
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

// Messages nobody typed. They must not clear an answer the person has not read yet, spend limits on
// a question while the person is away, or change the language.
const NOT_THE_PERSON: readonly string[] = ['task-notification', 'scheduled-trigger', 'peer', 'peer-send-message',
  'projects-relay', 'channel', 'coordinator', 'observer', 'observer-activity', 'auto-continuation', 'plugin']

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
First weigh whether the message leaves out something the result depends on: what is wrong or wanted exactly, where, or how to tell that it is done. Count only what you cannot find in the project or earlier in the conversation, and only if a different answer would lead to noticeably different work. A wish such as "faster", "better", "nicer" or "fix it" that names neither what is wrong nor what the result should be always has such a gap. Small choices (names, colours, wording, usual defaults) never count: those you assume.
If the project itself may fill the gap (which button, which file), read it first, only for this and without changing anything. If the gap is still there, write the short block instead and stop:
**How I understood it:** the goal in one sentence.
**Not said:** the one or two most important gaps, each as a short statement of what is unknown and why the result depends on it. Do not suggest answers, options or a rewritten message: the person learns by filling the gap themselves.
Then one line: they can add it, or tell you to go on as you see fit. In Russian the label is **Не сказано:**.
Do this at most once for a task. After the person's next message about it, work with what you have; if they told you to go on, first say in the full block what you assume.
Leave the block out when the message only answers you, confirms or says to continue, or is a question that needs no work.`
// The whole note once per session: it stays in the conversation, and a copy with every task would
// fill it. The later ones are reminded in short; after a compaction the whole note goes again.
const PLAN_REMINDER = `Projectale "how I understood you" is still on, by the rules given earlier in this conversation. If this message asks you to do or change something, first write the block (**How I understood it:**, **I will:**, **I'm assuming:**, **I'll check:**; in Russian **Понял так:**, **Сделаю:**, **Предполагаю:**, **Проверю:**) before any tool call, and stop after it if the work is large or an assumption could change the result. If something the result depends on is missing and the project does not tell, write only **How I understood it:** and **Not said:** (**Не сказано:**) with the gap, suggest no answers, and stop: once per task. No block for an answer, a confirmation or a plain question.`
// Chinese and Japanese are written without spaces, and each sign takes two columns.
const WIDE = /[\u1100-\u115f\u2e80-\ua4cf\uac00-\ud7a3\uf900-\ufaff\uff00-\uff60]/g
const wide = (text: string) => text.match(WIDE)?.length ?? 0
const isTask = (text: string) => !text.trim().startsWith('/') && (text.trim().split(/\s+/).length >= 3 || wide(text) >= 6)

// The question comes in the person's language; the words around it follow it.
const LABELS = {
  en: {
    again: 'Again: ', wasMissed: 'not known last time', wasKnown: 'to check you still remember', wasClosed: 'closed without an answer last time', usedIn: 'used in ', difficulty: { easy: 'easy', medium: 'medium', hard: 'hard' }, close: 'Close', right: 'Right.', technology: {} as Record<string, string>, newLevel: ' New level: ', changed: 'Claude has changed this code since the question was made, so the answer may be out of date.', wrong: 'Not quite. It is: ', picked: 'Your answer: ', from: 'From ',
    comesBack: ' It comes back soon to make it stick.', hint: 'Hint', hideHint: 'Hide the hint', howTo: 'Press the digit of your answer, without Enter.', stray: 'Delete the digit below with Backspace. Enter would send it to Claude.', answers: 'Answers', back: 'Question', rightHint: 'Right, with the hint.', read: 'Read: ', simpler: 'Explain it more simply', hideSimpler: 'Hide the simple words',
    chat: 'Ask in chat', noChat: 'The prompt is busy. Close the open window and press again.',
    doubt: 'Wrong question', doubting: 'Checking the question…', doubtGood: 'The question is right.', doubtBad: 'The question is wrong. Your answer does not count.',
    chatQuestion: 'Projectale question: ', chatFile: 'File: ', chatRight: 'Right answer: ', chatPicked: 'My answer: ', chatWhy: 'Why: ', chatAsk: 'Just explain, do not change any code. My question: ',
  },
  ru: {
    again: 'Повтор: ', wasMissed: 'в прошлый раз не вышло', wasKnown: 'проверка, что помнишь', wasClosed: 'в прошлый раз закрыт без ответа', usedIn: 'используется в ', difficulty: { easy: 'лёгкий', medium: 'средний', hard: 'сложный' }, close: 'Закрыть', right: 'Верно.', technology: { 'System design': 'Системный дизайн', 'Web security': 'Веб-безопасность', 'Vector databases': 'Векторные базы', 'Chrome extensions': 'Расширения Chrome' } as Record<string, string>, newLevel: ' Новый уровень: ', changed: 'Claude изменил этот код после того, как вопрос был составлен, поэтому ответ мог устареть.', wrong: 'Не совсем. Правильно: ', picked: 'Твой ответ: ', from: 'Из ',
    comesBack: ' Вопрос скоро вернётся, чтобы закрепить.', hint: 'Подсказка', hideHint: 'Убрать подсказку', howTo: 'Нажми цифру ответа, без Enter.', stray: 'Сотри цифру внизу клавишей Backspace. Enter отправит её Claude.', answers: 'Ответы', back: 'Вопрос', rightHint: 'Верно, с подсказкой.', read: 'Почитать: ', simpler: 'Объясни проще', hideSimpler: 'Убрать простое объяснение',
    chat: 'Спросить в чате', noChat: 'Строка ввода занята. Закрой открытое окно и нажми ещё раз.',
    doubt: 'Вопрос неверный', doubting: 'Проверяю вопрос…', doubtGood: 'Вопрос верный.', doubtBad: 'Вопрос неверный. Ответ не считается.',
    chatQuestion: 'Вопрос Projectale: ', chatFile: 'Файл: ', chatRight: 'Правильный ответ: ', chatPicked: 'Мой ответ: ', chatWhy: 'Почему: ', chatAsk: 'Только объясни, код не меняй. Мой вопрос: ',
  },
}
// What "Ask in chat" puts into the prompt starts so. projectale/analyzer.py knows it too.
const ABOUT_QUESTION = /^(Projectale question|Вопрос Projectale): /m
const labelsFor = (question: Question) => (/[а-яё]/i.test(question.question) ? LABELS.ru : LABELS.en)

// `code` in a question is shown in its own color, without the marks, as in Claude's own words. A
// JavaScript template (`Hi ${name}`) keeps them: there they are part of the code.
const CODE = /`((?:(?!\$\{)[^`\n])+)`/
const bare = (text: string) => text.replace(new RegExp(CODE, 'g'), '$1')

// How many rows a text takes when it wraps at words.
function rowsOf(text: string, columns: number) {
  let rows = 1
  let used = 0
  for (const word of bare(text).split(/\s+/)) {
    const width = word.length + wide(word)
    if (used > 0 && used + 1 + width > columns) {
      rows += 1
      used = 0
    }
    used += (used > 0 ? 1 : 0) + width
    rows += Math.max(0, Math.ceil(used / columns) - 1) // a word longer than a row
    if (used > columns) used %= columns
  }
  return rows
}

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

// A review that failed says what to do in its first line (friendly in projectale/llm.py), and the
// model's own words after it; a traceback, in its last.
function reason(ran: { exitCode: number; stderr: string }) {
  const lines = ran.stderr.trim().split(/\r?\n/)
  return (lines[0]?.startsWith('Traceback') ? lines.pop() : lines[0]) || `exit code ${ran.exitCode}`
}

// Reviewing a few sessions may take longer than the ten minutes a run may last, so the program is
// started and read to its end, with no time limit; it stops with the session at the latest.
async function projectaleToTheEnd($: EngineInterface, args: string[]) {
  const home = await homeFolder($)
  for (const launch of launches($, await langOf($))) {
    const pieces = $.process.spawn({ argv: [...launch.argv, ...args], cwd: home, env: launch.env })[Symbol.asyncIterator]()
    let piece = await pieces.next().catch(() => null)
    if (piece === null) continue // this command does not exist on this computer
    let stdout = ''
    let stderr = ''
    for (; !piece.done; piece = await pieces.next()) {
      if (piece.value.stream === 'stderr') stderr += piece.value.text
      else stdout += piece.value.text
    }
    // A missing or old program: try the next way to start it.
    if (!TOO_OLD.test(stderr)) return { exitCode: piece.value.code ?? 1, stdout, stderr }
  }
  throw new NotInstalled('no Python 3.10 or newer was found')
}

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

// The project is $.session.root(), where the session started. cwd() moves when Claude runs "cd web",
// and the project would look like another one, not allowed yet. A Git worktree is a folder of its own,
// often a new one for each task, but the same project: what the person chose is kept under the
// repository it was made from (repository in projectale/models.py).
async function repository($: EngineInterface): Promise<string> {
  const root = await $.session.root()
  let link: string
  try {
    link = String(await $.fs.read(`${root}/.git`))
  } catch {
    return root // an ordinary repository, where .git is a folder, or none
  }
  const main = /^gitdir: (.+)[\\/]\.git[\\/]worktrees[\\/][^\\/]+\s*$/.exec(link)?.[1]
  if (!main) return root
  const path = /^([\\/]|[A-Za-z]:)/.test(main) ? [] : root.split(/[\\/]/)
  for (const part of main.split(/[\\/]/)) part === '..' ? path.pop() : path.push(part)
  return path.join(root.includes('\\') ? '\\' : '/')
}

async function readCode($: EngineInterface, file: string): Promise<string | null> {
  try {
    return String(await $.fs.read(`${await $.session.root()}/${file}`))
  } catch {
    return null // the file is gone
  }
}

async function keepClosed($: EngineInterface, question: Question) {
  const code = await readCode($, question.file)
  const closed: Closed = { question, digest: code === null ? '' : digest(code) }
  await $.store.set(`closed:${await repository($)}`, closed)
}

// The question closed unanswered here, taken once, if its answer still holds (next_due in review.py).
async function takeClosed($: EngineInterface): Promise<Question | null> {
  const key = `closed:${await repository($)}`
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

// Claude often writes files with a shell command ("cat > app.py <<EOF", "sed -i", "npm create") instead
// of its own tools. A command that only looks at things starts nothing; one taken for writing by
// mistake costs a look into the log, no limits.
const SHELL: readonly string[] = ['Bash', 'PowerShell']
const NOWHERE = /\d?>+\s*(\/dev\/null|\$null|&\d)/g
const WRITES = /(?<![=-])>|\btee\b|\bsed\b.*\s-i|\b(cp|mv|create|init|new|startproject|clone)\b|\b(Set|Add)-Content\b|\bOut-File\b|\bNew-Item\b|\bwrite\w*\(/i
const writesFiles = (command: string) => WRITES.test(command.replace(NOWHERE, ''))

// The question is about the technology, not about the lines of the file, which only uses it.
function usedIn({ place, file }: Question, words: string) {
  const shown = place ?? file
  return shown && words + shown
}

async function fetchQuestion($: EngineInterface) {
  try {
    const back = await takeClosed($)
    if (back) {
      let isShown = false
      await update($, card, (current): Card | null => {
        isShown = current?.status === 'loading'
        return isShown ? { status: 'asked', question: back, returned: true } : current
      })
      if (!isShown) await keepClosed($, back) // switched off meanwhile: it waits for the next time
      return
    }
    const ran = await projectale($, ['ask', '--project', await $.session.root()])
    if (ran.exitCode === NEEDS_ACTION) throw new NeedsAction(ran.stderr.trim().split(/\r?\n/)[0])
    if (ran.exitCode === NO_MATERIAL) throw new NoMaterial(ran.stderr.trim().split(/\r?\n/)[0])
    if (ran.exitCode !== 0) throw new Error(failure(ran))
    const question: Question = JSON.parse(ran.stdout)
    // Only in place of its own "loading": /projectale off meanwhile cleared it.
    await update($, card, (current): Card | null => (current?.status === 'loading' ? { status: 'asked', question } : current))
  } catch (error) {
    // No question is not worth interrupting the person; a missing program or a step for them is.
    const words = TEXTS[await langOf($)]
    if (!(error instanceof NoMaterial)) $.ui.log(`${words.noQuestion} (${error instanceof Error ? error.message : error})`)
    else {
      if (!isNoCodeSaid) $.ui.log(words.noCodeYet)
      isNoCodeYet = isNoCodeSaid = true
      await $.store.delete(`asked:${await repository($)}`)
    }
    await update($, card, (current): Card | null => {
      if (current?.status !== 'loading') return current
      if (error instanceof NotInstalled) return { status: 'missing' }
      if (error instanceof NeedsAction) return { status: 'failed', message: error.message }
      return null
    })
  }
}

// A right answer after the hint is not counted as known, so it comes back.
async function answer($: EngineInterface, question: Question, picked: number, hinted = false) {
  // Only the first press counts: a second one, before the band is drawn again, finds it answered.
  let isFirst = false
  await update($, card, (current): Card | null => {
    isFirst = current?.status === 'asked' && current.question.question === question.question
    return isFirst ? { status: 'answered', question, picked, hinted } : current
  })
  if (!isFirst) return
  await $.store.set('answered', true)
  // Whether it comes back: a question about a file that is gone does not.
  let back = false
  let level: '' | 'easy' | 'medium' | 'hard' = ''
  let changed = false
  try {
    const ran = await projectale($, ['ask', '--project', await $.session.root(), '--save'], JSON.stringify({ ...question, picked, sure: !hinted }))
    if (ran.exitCode !== 0) throw new Error(failure(ran))
    const said = JSON.parse(ran.stdout)
    back = said.back === true
    level = said.level ?? ''
    changed = said.changed === true
  } catch (error) {
    // Python gone or too slow: the answer still shows, only "comes back" is left out.
    // An older program prints nothing, which lands here too.
    if (!(error instanceof SyntaxError)) $.ui.log(`${TEXTS[await langOf($)].notSaved} (${error instanceof Error ? error.message : String(error)})`)
  }
  await update($, card, current => (current?.status === 'answered' && current.question.question === question.question ? { ...current, back, level, changed, saved: true } : current))
}

// The draft waits for the person's own question: nothing is sent until they press Enter.
// A digit pressed when no button has it (a key hit twice) stays in the prompt line, and from then on
// every key of the question types there too. The question says how to get out of it.
//
// Claude Code puts every digit into the line first and gives it to a button a moment later, so the
// line is looked at again after a while. The buttons stay as they are the whole time: one taken away
// in that moment is never pressed.
const DIGITS = /^\s*\d+\s*$/
const DIGIT_STAYS = 1000
let isWaiting = false
let isSaid: boolean | undefined // the state is written only when this changes: typing calls this on every key
async function say($: EngineInterface, isStray: boolean) {
  if (isStray === isSaid) return
  isSaid = isStray
  await update($, stray, () => isStray)
}
async function noticeDigits($: EngineInterface, text: string) {
  if (!DIGITS.test(text)) return say($, false)
  if (isWaiting) return
  isWaiting = true
  $.clock.after(DIGIT_STAYS, async () => {
    isWaiting = false
    await say($, DIGITS.test((await $.prompt.read()).text))
  })
}

// "Do you want to proceed? 1. Yes": Claude Code asks for permission with the same digits, and it takes a
// digit the moment its window opens. A key meant for the question would approve a command nobody has
// read. So while the person may be about to press one, the question says what is coming, and the window
// waits a second. What was decided is handed on as it came.
const HANDS_OFF = 1000
const FRESH = 60 * 1000 // a question on the screen for longer is not being answered: nothing waits for it
const NO_WINDOW = ['auto', 'dontAsk', 'bypassPermissions']
const ALWAYS_WINDOW = ['AskUserQuestion', 'ExitPlanMode']
let mode = ''
let seen = '' // what the band showed last, and since when
let seenAt = 0
async function warnOfWindow($: EngineInterface, tool: string) {
  if (NO_WINDOW.includes(mode) && !ALWAYS_WINDOW.includes(tool)) return
  if (seen === '' || (await $.clock.now()) - seenAt > FRESH) return
  await update($, asks, () => true)
  // Escape in this second ends the hook where it stands: the line is taken down by a timer.
  $.clock.after(HANDS_OFF, () => update($, asks, () => false))
  await $.clock.sleep(HANDS_OFF)
}

async function askInChat($: EngineInterface, question: Question, picked: number, explanation: string, close: () => Promise<unknown>) {
  const label = labelsFor(question)
  const lines = [
    label.chatQuestion + question.question,
    ...(question.quote === '' ? [] : [label.chatFile + question.file]),
    label.chatRight + question.options[question.correct],
    ...(picked === question.correct ? [] : [label.chatPicked + question.options[picked]]),
    label.chatWhy + explanation,
    '',
    label.chatAsk,
  ]
  const draft = (await $.prompt.read()).text
  const { isFilled } = await $.prompt.fill({ text: (draft.trim() === '' ? '' : '\n\n') + lines.join('\n'), mode: 'append' })
  if (isFilled) await close()
  else $.ui.toast(label.noChat)
}

// Claude checks the question once more. A wrong one is taken out of everything its answer changed.
async function doubt($: EngineInterface, question: Question, picked: number) {
  const set = (doubt: Doubt) => update($, card, current =>
    (current?.status === 'answered' && current.question.question === question.question ? { ...current, doubt } : current))
  await set({ status: 'checking' })
  // Not awaited: the check takes as long as making a question does.
  $.clock.after(1, async () => {
    try {
      const ran = await projectale($, ['ask', '--project', await $.session.root(), '--dispute'], JSON.stringify({ ...question, picked }))
      if (ran.exitCode !== 0) throw new Error(failure(ran))
      const { bad, why } = JSON.parse(ran.stdout) as { bad: boolean; why: string }
      await set({ status: 'checked', bad, why })
    } catch (error) {
      await set({ status: 'failed', message: error instanceof Error ? error.message : String(error) })
    }
  })
}

async function planNote($: EngineInterface) {
  const key = `plannote:${await $.session.root()}`
  const id = await $.session.id()
  if ((await $.store.get(key)) === id) return PLAN_REMINDER
  await $.store.set(key, id)
  return PLAN_NOTE
}

// A time still ahead was written before the computer's clock was set back: it counts as long ago.
async function pauseLeft($: EngineInterface, project: string): Promise<number> {
  const passed = (await $.clock.now()) - Number((await $.store.get(`asked:${project}`)) ?? -Infinity)
  return passed >= 0 && passed < PAUSE ? PAUSE - passed : 0
}

// Each question uses the person's Claude limits, so at most one per PAUSE in a project.
async function startQuestion($: EngineInterface) {
  const project = await repository($)
  if ((await pauseLeft($, project)) > 0) return
  await $.store.set(`asked:${project}`, await $.clock.now())
  await update($, card, (): Card => ({ status: 'loading' }))
  // Not awaited: the person's prompt must not wait for the question.
  $.clock.after(1, () => fetchQuestion($))
}

// Only a typed command allows a project. A digit would not do: someone starting a message
// with "1." would agree to sending code without meaning to.
async function setAllowed($: EngineInterface, isAllowed: boolean) {
  await $.store.set(`allow:${await repository($)}`, isAllowed)
  // Typed again while a question is open or on its way: it stays, and no other is made.
  const current = await read($, card)
  const isBusy = isAllowed && current !== null && ['loading', 'asked', 'answered'].includes(current.status)
  if (!isBusy) await update($, card, () => null)
  await update($, firstDay, now => (now?.status === 'offer' ? null : now))
  if (!isAllowed) return
  if (!isBusy) await startQuestion($)
  // Not awaited: the reply to /projectale on must not wait for the logs to be read.
  $.clock.after(1, () => offerFirstDay($))
}

// /projectale on is the person's consent, as for questions; without it the program asks in a terminal.
async function consent($: EngineInterface) {
  return (await $.store.get(`allow:${await repository($)}`)) === true ? ['--allow'] : []
}

// The first day: past sessions here are reviewed only if the person says yes, so the dashboard has
// findings at once instead of after new sessions. Offered once per project; the session this runs
// in is left out, it is still going on. As many as the dashboard reviews in one go (MAX_NEW).
const FIRST_DAY = 5
const firstDayArgs = async ($: EngineInterface, cwd: string) =>
  ['analyze', '--project', cwd, '--last', String(FIRST_DAY), '--skip', await $.session.id()]

// Counting reads the logs on this computer and sends nothing.
async function offerFirstDay($: EngineInterface) {
  const cwd = await $.session.root()
  if ((await $.store.get(`firstday:${await repository($)}`)) !== undefined) return // said yes or no once
  try {
    const ran = await projectale($, [...(await firstDayArgs($, cwd)), '--count'])
    const count = ran.exitCode === 0 ? Number(ran.stdout.trim()) : 0
    if (!(count > 0) || (await $.store.get(`allow:${await repository($)}`)) !== true) return
    await update($, firstDay, (current): FirstDay | null => current ?? { status: 'offer', count })
  } catch (error) {
    // No Python or an older program: there is simply no offer.
    $.ui.log(`no first-day review (${error instanceof Error ? error.message : error})`)
  }
}

// The person said yes. It runs in the background; the band says how far it is. Only from the offer,
// once: a second press finds it running.
async function startReview($: EngineInterface) {
  let count = 0
  await update($, firstDay, (current): FirstDay | null => {
    if (current?.status !== 'offer') return current
    count = current.count
    return { status: 'running', count }
  })
  if (count === 0) return
  await $.store.set(`firstday:${await repository($)}`, 'yes')
  // Not awaited: the review takes minutes.
  $.clock.after(1, () => reviewPast($))
}

async function reviewPast($: EngineInterface) {
  const cwd = await $.session.root()
  let done: FirstDay
  try {
    const ran = await projectaleToTheEnd($, [...(await firstDayArgs($, cwd)), '--summary', ...(await consent($))])
    if (ran.exitCode !== 0) throw new Error(reason(ran))
    // The program's last line: {"sessions": reviewed, "findings": found, "ideas": for next time}.
    const summary = JSON.parse(ran.stdout.trim().split(/\r?\n/).pop() ?? '')
    const words = TEXTS[await langOf($)]
    const text = summary.sessions > 0 ? words.reviewed(summary.sessions, summary.findings, summary.ideas) : words.reviewedNone
    if (summary.sessions > 0) pastReview = words.pastDone(summary.sessions, summary.findings, summary.ideas)
    done = { status: 'done', text }
  } catch (error) {
    const text = error instanceof NotInstalled ? TEXTS[await langOf($)].missing
      : `Projectale: ${error instanceof Error ? error.message : error}`
    pastReview = text
    done = { status: 'done', text, failed: true }
  }
  await update($, firstDay, () => done)
}

// The person asked for it, so it may use their limits. Up to ten minutes: the most a program may run.
async function analyzeLatest($: EngineInterface) {
  const cwd = await $.session.root()
  await update($, card, current => (current?.status === 'hint' ? null : current))
  // Claude Code shows only its spinner until the answer comes, and people typed the command again.
  const before = await read($, firstDay)
  if (before?.status !== 'running') await update($, firstDay, (): FirstDay => ({ status: 'running', count: 1 }))
  try {
    const ran = await projectale($, ['analyze', '--chat', '--project', cwd, ...(await consent($))], undefined, 10 * 60 * 1000)
    if (ran.exitCode === 0) await $.store.delete(`worked:${cwd}`) // the hint has done its job
    return (ran.exitCode === 0 && ran.stdout.trim() ? ran.stdout : `${ran.stdout}\n${ran.stderr}`).replace(/\r\n/g, '\n').trim() || TEXTS[await langOf($)].noOutput
  } catch (error) {
    if (error instanceof NotInstalled) return TEXTS[await langOf($)].notInstalled
    return `Projectale: ${error instanceof Error ? error.message : error}`
  } finally {
    // A review of the first day goes on by itself; an offer nobody answered comes back.
    if (before?.status !== 'running') await update($, firstDay, () => (before?.status === 'offer' ? before : null))
  }
}

// The dashboard is a local web server: it runs while this session is open.
let dashboardUrl: string | undefined

// Asked again before the first one is up: the same answer, not a second server.
let opening: Promise<string> | undefined

function openDashboard($: EngineInterface) {
  opening ??= startDashboard($).finally(() => { opening = undefined })
  return opening
}

// Under the address: what is on in this project, how the answers go, and what can be done next.
async function state($: EngineInterface, url: string) {
  const words = TEXTS[await langOf($)]
  const cwd = await $.session.root()
  const project = await repository($)
  const isOn = (await $.store.get(`allow:${project}`)) === true
  const isPlan = (await $.store.get(`plan:${project}`)) === true
  let done = { answered: 0, right: 0, back: 0, sessions: 0, today: [] as string[] }
  try {
    const ran = await projectale($, ['status', '--project', cwd, '--skip', await $.session.id()], undefined, 15_000)
    if (ran.exitCode === 0) done = { ...done, ...JSON.parse(ran.stdout) }
  } catch {
    // The numbers are an extra: the address and the rest are shown without them.
  }
  const now = await read($, card)
  const past = await read($, firstDay)
  const wait = Math.ceil((await pauseLeft($, project)) / 60_000)
  return [
    words.running + url,
    words.stops,
    '',
    isOn ? words.stateOn + (now?.status === 'loading' ? words.making : now?.status === 'asked' ? '' : wait > 0 ? words.wait(wait) : words.next) + (done.answered ? words.score(done.answered, done.right, done.back) : '') : words.stateOff,
    ...(done.today.length ? [words.today + (done.today.length > TOPICS_SHOWN ? '…, ' : '') + done.today.slice(-TOPICS_SHOWN).join(', ')] : []),
    ...(isOn ? [`${words.level}${url}/knowledge#profile`] : []),
    ...(past?.status === 'running' ? [words.reviewing(past.count)] : [...(pastReview ? [pastReview] : []), ...(done.sessions ? [words.unread(done.sessions)] : [])]),
    isPlan ? words.planIsOn : words.planIsOff,
    words.sent,
  ].join('\n')
}

async function startDashboard($: EngineInterface) {
  const words = TEXTS[await langOf($)]
  if (dashboardUrl) return state($, dashboardUrl)
  const argv = ['dashboard', '--project', await $.session.root()]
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
        return state($, url)
      }
    } catch {
      continue // this command does not exist on this computer
    }
    if (!TOO_OLD.test(output)) return `Projectale: ${output.trim().split(/\r?\n/).pop() || words.stopped}`
  }
  return words.notInstalled
}


const PASTED_ERROR = /\b\w*(error|exception|warning|fatal)(\[\w+\])?:|\bERR!/i // "TypeError: x is not a function"

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'projectale',
      description: 'Projectale: open the dashboard; on or off for questions; plan on or off; analyze the latest session',
      argumentHint: '[on | off | plan on | plan off | analyze]',
    })
    // Since the last session here there was work to look at: say so once, never analyze by itself.
    const cwd = await $.session.root()
    const worked = await $.store.get(`worked:${cwd}`)
    const id = await $.session.id()
    if (typeof worked === 'string' && worked !== id && (await $.store.get(`allow:${await repository($)}`)) === true) {
      await $.store.delete(`worked:${cwd}`) // only work in this session offers it again
      await update($, card, (): Card => ({ status: 'hint' }))
    }
    return next(e)
  })

  // /clear, /exit and a resume take the card away with the session. A question still open waits for the
  // next message in this project, without the pause: nothing new is made. On 'unload' the card stays.
  on('session.end', async ($, e, next) => {
    const current = e.reason === 'unload' ? null : await read($, card)
    if (current?.status === 'asked') {
      await keepClosed($, current.question)
      await $.store.delete(`asked:${await repository($)}`)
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
      await $.store.set(`plan:${await repository($)}`, word === 'plan on')
      return { text: word === 'plan on' ? words.planOn : words.planOff }
    }
    if (word !== 'on' && word !== 'off') return { text: words.usage }
    if (word === 'off') {
      await setAllowed($, false)
      return { text: words.off }
    }
    const project = await repository($)
    const wait = Math.ceil((await pauseLeft($, project)) / 60_000)
    await setAllowed($, true)
    // Turned on again soon after a question: without a word about the pause it looks broken.
    const pause = wait > 0 && (await read($, card)) === null ? `\n${words.stateOn}${words.wait(wait)}.` : ''
    return { text: words.on(project.split(/[\\/]/).filter(Boolean).pop() ?? '') + pause }
  })

  on('session.compact', async ($, e, next) => {
    const result = await next(e)
    // The summary does not keep the note. A subagent's own compaction leaves the conversation as it is.
    if (e.agentId === undefined) await $.store.delete(`plannote:${await $.session.root()}`)
    return result
  })

  on('prompt.edit', async ($, e, next) => { // typing
    const box = await next(e)
    await noticeDigits($, box.text)
    return box
  })
  on('prompt.change', async ($, e, next) => { // the line sent, cleared or recalled
    await noticeDigits($, e.text)
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    const isAboutQuestion = ABOUT_QUESTION.test(e.text)
    const plan = !e.command && !isAboutQuestion && PLAN_FROM.includes(e.origin.kind) && isTask(e.text)
      && (await $.store.get(`plan:${await repository($)}`)) === true
    const result = await next(plan ? { ...e, context: [...(e.context ?? []), await planNote($)] } : e)
    if (e.command || NOT_THE_PERSON.includes(e.origin.kind)) return result
    // The result of the first-day review has been read by now.
    await update($, firstDay, current => (current?.status === 'done' ? null : current))
    // The plugin speaks the language the person writes in. Any Russian is enough; English needs a
    // sentence of the person's own, not "ok" or a pasted error, which a Russian speaker sends too.
    const latin = e.text.match(/\b[a-z]{2,}\b/gi) ?? []
    if (/[а-яё]/i.test(e.text)) await $.store.set('lang', 'ru')
    else if (latin.length >= 5 && !e.text.trim().includes('\n') && !PASTED_ERROR.test(e.text)) await $.store.set('lang', 'en')

    const current = await read($, card)
    // An unanswered question stays. A finished card has been read by now. "loading" is left to
    // the fetch; if that died (a reload), the next question after the pause replaces it.
    if (current?.status === 'asked') return result
    // Somebody who asks about the last question is not asked the next one, and a check goes on.
    if (isAboutQuestion || (current?.status === 'answered' && current.doubt?.status === 'checking')) return result
    if (current && current.status !== 'loading') await update($, card, () => null)

    const cwd = await $.session.root()
    const isAllowed = await $.store.get(`allow:${await repository($)}`)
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

  // In a new project there is no code when the first task is sent, so the question comes after the
  // first file Claude writes, while it still works on the task.
  on('tool.call', { tool: /^(Write|Edit|Bash|PowerShell)$/ }, async ($, e, next) => {
    const result = await next(e)
    const isShell = SHELL.includes(e.tool)
    if (isShell && !writesFiles(String((e as { command?: unknown }).command ?? ''))) return result
    // A shell command can write the file and fail later, in its own check: the program looks itself.
    const isWritten = result.deny === undefined && (isShell || result.isError !== true)
    // A subagent keeps a log of its own, which the program does not read.
    if (isNoCodeYet && e.agentId === undefined && isWritten) {
      isNoCodeYet = false
      $.clock.after(LOG_DELAY, async () => {
        const isAllowed = (await $.store.get(`allow:${await repository($)}`)) === true
        if (isAllowed && (await read($, card)) === null) await startQuestion($)
      })
    }
    return result
  })

  // The events that name the permission mode: with each task, and while Claude works on it.
  on('classic.UserPromptSubmit', ($, e, next) => {
    mode = e.permission_mode ?? ''
    return next(e)
  })
  on('classic.PostToolUse', ($, e, next) => {
    mode = e.permission_mode ?? ''
    return next(e)
  })
  on('tool.check', async ($, e, next) => {
    const verdict = await next(e)
    if (verdict.decision === 'ask' && e.approver === 'person') await warnOfWindow($, e.tool)
    return verdict
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const current = await read($, card)
    const first = await read($, firstDay)
    const hasKeys = current === null ? first?.status === 'offer' : current.status !== 'loading'
    const now = hasKeys ? JSON.stringify([current, first]) : ''
    if (now !== seen) [seen, seenAt] = [now, await $.clock.now()]
    if (e.props.hasSurvey || (current === null && first === null)) return next(e)
    const words = TEXTS[await langOf($)]
    // What is said about digits is for the terminal: on a phone or in the desktop app one presses a button.
    const hasDigits = e.surface === 'terminal'
    const isStray = hasDigits && (await read($, stray))
    const isAsking = hasDigits && (await read($, asks))
    const isNew = hasDigits && (await $.store.get('answered')) !== true // never answered a question here

    const { Box, Button, Link, Text } = $.ui.resolve(e)
    // Every second piece is code.
    const rich = (text: string) => text.split(CODE).map((piece, i) => (i % 2 ? <Text color="suggestion">{piece}</Text> : piece))

    // The card above the prompt, or null where there is nothing to show.
    const cardView = (current: Card) => {
      const close = () => update($, card, () => null)

      if (current.status === 'consent') {
        return (
          <Box flexDirection="column">
            <Text bold>{words.consent}</Text>
            <Text dimColor>{words.consentCost}</Text>
            <Text>{words.consentHow}</Text>
            <Button key="close" plain hotkey="0" label={words.later} onPress={async () => {
              await $.store.set(`later:${await $.session.root()}`, await $.session.id())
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
        return <Text dimColor>{words.loading}</Text> // also after a short task, or the card comes out of nowhere
      }

      const { question } = current
      const label = labelsFor(question)
      if (current.status === 'asked') {
        const hinted = current.hinted === true
        const isOpen = hinted && current.hidden !== true
        const asked = `${question.review ? label.again : ''}${question.question}`
        // The engine shows as many rows as there is room for, and a digit works only for a button
        // in sight. In a low window (80x24 is one) the last answers would be neither: the first
        // line goes, and if that is not enough, the question and its answers take turns.
        const rows = [asked, ...(isOpen ? [`${label.hint}: ${question.hint}`] : []), ...question.options.map(option => `1: ${option}`)]
          .reduce((sum, text) => sum + rowsOf(text, e.props.bodyColumns), 1)
        const turns = rows > e.props.maxRows
        // Who asks, what it is on and why it is here.
        const about = [
          'Projectale',
          ...(question.technology && question.difficulty ? [label.technology[question.technology] ?? question.technology, label.difficulty[question.difficulty]] : []),
          current.returned ? label.wasClosed
            : question.review ? (question.technology ? (question.known ? label.wasKnown : label.wasMissed) : '')
            : question.technology ? usedIn(question, label.usedIn) : '',
        ].filter(Boolean).join(' · ')
        const onlyAnswers = turns && current.answers === true
        const turn = (answers: boolean) => update($, card, now => (now?.status === 'asked' ? { ...now, answers } : now))
        const shown = onlyAnswers ? question.options.map(option => `1: ${option}`) : [asked, ...(isOpen ? [`${label.hint}: ${question.hint}`] : [])]
        const taken = shown.reduce((sum, text) => sum + rowsOf(text, e.props.bodyColumns), 1)
        const tight = turns && taken > e.props.maxRows
        // Above the answers alone: what is asked, without the situation, if there is a row for it.
        const reminder = onlyAnswers && taken < e.props.maxRows ? question.question.split(/(?<=[.!?:])\s+/).pop() : ''
        const controls = (
          <Box>
            {turns ? <Button key="turn" plain dimColor hotkey="9" label={onlyAnswers ? label.back : label.answers} onPress={() => turn(!onlyAnswers)} /> : null}
            {turns ? <Text>   </Text> : null}
            {/* The key stays after the hint is open: a second 5 would land in the prompt line, and
                with anything there the digits stop working. */}
            {question.hint ? <Button key="hint" plain dimColor hotkey="5" label={isOpen && !onlyAnswers ? label.hideHint : label.hint}
              onPress={() => update($, card, now => (now?.status === 'asked' ? { ...now, hinted: true, hidden: isOpen && !onlyAnswers, answers: false } : now))} /> : null}
            {question.hint ? <Text>   </Text> : null}
            <Button key="close" plain dimColor hotkey="0" label={label.close} onPress={async () => {
              await close()
              // Unanswered: it comes back once, at the next question. Closed again, it is dropped.
              if (!current.returned) await keepClosed($, question)
            }} />
          </Box>
        )
        // With room to spare the question, its answers and the other keys stand apart.
        const gap = !turns && rows + 5 <= e.props.maxRows ? 1 : 0
        return (
          // Claude's last line is gray, like our first one: an empty line between, if there is room.
          <Box key="card" flexDirection="column" marginTop={rows + 3 <= e.props.maxRows ? 1 : 0}>
            {rows + 1 <= e.props.maxRows ? <Text dimColor wrap="truncate">{about}</Text> : null}
            {tight ? controls : null}
            {onlyAnswers ? null : <Text bold>{rich(asked)}</Text>}
            {reminder ? <Text dimColor wrap="truncate">{rich(reminder)}</Text> : null}
            {isOpen && !onlyAnswers ? <Text color="warning">{label.hint}: {rich(question.hint ?? '')}</Text> : null}
            <Box key="options" flexDirection="column" marginTop={gap} marginBottom={gap}>
              {(turns && !onlyAnswers ? [] : question.options).map((option, index) => (
                <Button key={`option${index}`} plain hotkey={String(index + 1)} label={bare(option)} onPress={() => answer($, question, index, hinted)} />
              ))}
            </Box>
            {tight ? null : controls}
            {(isStray || isNew) && !isAsking && !turns && rows + (about ? 2 : 1) <= e.props.maxRows ? <Text color={isStray ? 'warning' : undefined} dimColor={!isStray}>{isStray ? label.stray : label.howTo}</Text> : null}
          </Box>
        )
      }

      const right = current.picked === question.correct
      const checked = current.doubt?.status === 'checked' ? current.doubt : null
      const verdict = checked ? (checked.bad ? label.doubtBad : label.doubtGood)
        : right ? (current.hinted ? label.rightHint + (current.back ? label.comesBack : '') : label.right + (current.level ? `${label.newLevel}${label.technology[question.technology ?? ''] ?? question.technology}, ${label.difficulty[current.level]}.` : ''))
          : label.wrong + question.options[question.correct]
      const explanation = checked ? checked.why : question.explanation
      // Nothing of a wrong question is worth reading on.
      const isBad = checked?.bad === true
      const simple = isBad ? undefined : question.simple
      const quoted = !right && !checked && question.quote !== '' ? question.quote.split('\n') : []
      const failed = current.doubt?.status === 'failed' ? current.doubt.message : ''
      const isChecking = current.doubt?.status === 'checking'
      // Not after a sure right answer: there is nothing to take back.
      const canDoubt = (!right || current.hinted === true) && current.saved === true && !checked && !isChecking
      const keys = [
        ...(simple ? [`1: ${current.simpler ? label.hideSimpler : label.simpler}`] : []), ...(isBad ? [] : [`2: ${label.chat}`]),
        ...(canDoubt ? [`3: ${label.doubt}`] : []), `0: ${label.close}`,
      ].join('   ')
      // Longer than the room there is: the buttons go first, since a key works only for one in sight,
      // and the simpler words take the place of the explanation.
      const isStale = current.changed === true && !checked
      const taken = [verdict, explanation, keys, ...(isStale ? [label.changed] : []), ...(failed ? [failed] : []), ...(current.simpler && simple ? [simple] : [])]
        .reduce((sum, text) => sum + rowsOf(text, e.props.bodyColumns), (isChecking ? 1 : 0) + (question.read?.url ? 1 : 0) + (quoted.length && quoted.length + 2))
      const low = taken > e.props.maxRows
      // The question and what was picked stay above the answer, to compare them; with more room,
      // empty lines around them.
      const picked = label.picked + question.options[current.picked]
      const recap = taken + rowsOf(question.question, e.props.bodyColumns) + rowsOf(picked, e.props.bodyColumns)
      const hasRecap = recap <= e.props.maxRows
      const total = hasRecap ? recap : taken
      const gap = hasRecap && total + 3 <= e.props.maxRows ? 1 : 0
      const buttons = (
        <Box flexWrap="wrap" columnGap={3} marginTop={low ? 0 : gap}>
          {simple ? <Button key="simpler" plain dimColor hotkey="1" label={current.simpler ? label.hideSimpler : label.simpler}
            onPress={() => update($, card, now => (now?.status === 'answered' ? { ...now, simpler: !now.simpler } : now))} /> : null}
          {isBad ? null : <Button key="chat" plain dimColor hotkey="2" label={label.chat} onPress={() => askInChat($, question, current.picked, explanation, close)} />}
          {canDoubt ? <Button key="doubt" plain dimColor hotkey="3" label={label.doubt} onPress={() => doubt($, question, current.picked)} /> : null}
          <Button key="close" plain dimColor hotkey="0" label={label.close} onPress={close} />
        </Box>
      )
      return (
        <Box key="card" flexDirection="column" marginTop={total + 1 <= e.props.maxRows ? 1 : 0}>
          {hasRecap ? (
            <Box key="recap" flexDirection="column" marginBottom={gap}>
              <Text dimColor>{rich(question.question)}</Text>
              <Text dimColor>{rich(picked)}</Text>
            </Box>
          ) : null}
          <Text bold color={right || isBad ? 'success' : 'warning'}>
            {rich(verdict)}
          </Text>
          {low ? buttons : null}
          {isChecking ? <Text dimColor>{label.doubting}</Text> : null}
          {failed ? <Text color="warning">{failed}</Text> : null}
          {low && current.simpler && simple ? null : <Text>{rich(explanation)}</Text>}
          {isStale ? <Text color="warning">{label.changed}</Text> : null}
          {current.simpler && simple ? <Text>{rich(simple)}</Text> : null}
          {question.read?.url && !low ? (
            <Text dimColor>{label.read}<Link href={question.read.url}>{question.read.name}</Link></Text>
          ) : null}
          {quoted.length > 0 && (
            <Box flexDirection="column" marginTop={1}>
              <Text dimColor>{label.from}{question.file}</Text>
              {quoted.map(line => (
                <Text color="suggestion" wrap="truncate">  {line}</Text>
              ))}
            </Box>
          )}
          {low ? null : buttons}
          {isStray && !isAsking && !low ? <Text color="warning">{label.stray}</Text> : null}
        </Box>
      )
    }

    const warning = isAsking ? <Text color="warning">{words.asks}</Text> : null
    // The offer has the band to itself: a question's keys are the same digits.
    if (first?.status === 'offer') {
      return (
        <Box flexDirection="column">
          <Text bold>{words.offer(first.count)}</Text>
          <Text dimColor>{words.offerCost}</Text>
          <Box>
            <Button key="review" plain hotkey="1" label={words.offerYes} onPress={() => startReview($)} />
            <Text>   </Text>
            <Button key="noReview" plain hotkey="0" label={words.offerNo} onPress={async () => {
              await $.store.set(`firstday:${await repository($)}`, 'no')
              await update($, firstDay, () => null)
            }} />
          </Box>
          {warning}
        </Box>
      )
    }
    // How the review goes, a line above the question, which works as before.
    const line = first === null ? null : first.status === 'running'
      ? <Text dimColor>{words.reviewing(first.count)}</Text>
      : <Text color={first.failed ? 'warning' : 'success'}>{first.text}</Text>
    const shown = current === null ? null : cardView(current)
    if (shown === null) return line ?? next(e)
    if (line === null && warning === null) return shown
    return (
      <Box flexDirection="column">
        {line}
        {shown}
        {warning}
      </Box>
    )
  })
}
