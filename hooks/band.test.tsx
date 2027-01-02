import { expect, mock, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'

const BAND = {
  plugin: 'projectale',
  component: 'AbovePrompt',
  requestId: 'band',
  props: { hasSurvey: false, isCollapsed: false, isWorking: true, maxRows: 20, bodyColumns: 80, scroll: { offset: 0, bodyRows: 19 }, view: {} },
} as const

const QUESTION = {
  file: 'app.py', question: 'Where is data saved?', options: ['In a file', 'In memory', 'Nowhere', 'In a cache'],
  correct: 0, explanation: 'It writes a file.', quote: 'path.write_text(data)',
}

for (const surface of ['terminal', 'desktop', 'vscode', 'mobile'] as const) test(`a wrong answer shows the explanation and the quote, and is saved (${surface})`, async ($, on) => {
  const saved: string[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  // allowed in this project, and asked long ago: the mock clock starts at 0
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', (_, e) => {
    expect(e.init?.cwd).toBe('/home/me') // never the project folder
    if (e.argv.includes('--save')) saved.push(e.init?.stdin ?? '')
    return { value: { exitCode: 0, stdout: JSON.stringify(QUESTION), stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface })
  expect((await ui.find({ type: 'Text', text: /Where is data/ }))?.text).toBe('Where is data saved?')

  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: /Not quite/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /write_text/ })).toBeDefined()
  expect(JSON.parse(saved[0] ?? '{}').picked).toBe(1)
  await ui.unmount()
})

test('nothing runs before the person allows the project', async ($, on) => {
  const ran: string[] = []
  const stored: Record<string, unknown> = {}
  mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    ran.push(e.argv.join(' '))
    return { value: { exitCode: 1, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  // no digit can allow: the only button puts the question off for this session
  expect((await ui.find({ type: 'Button' }))?.key).toBe('close')
  await ui.press({ key: 'close' })
  await $.prompt.submit({ text: 'again', wait: false, origin: { kind: 'composer' } })
  expect(await ui.find({ type: 'Text', text: /ask questions/ })).toBeUndefined()
  expect(stored['allow:/p']).toBeUndefined()
  await $.command.run({ command: 'projectale', args: 'off' } as never)
  await $.prompt.submit({ text: 'more', wait: false, origin: { kind: 'composer' } })

  expect(stored['allow:/p']).toBe(false)
  expect(ran.length).toBe(0)
  await ui.unmount()
})

test('a message nobody typed starts no question and keeps the language', async ($, on) => {
  const ran: string[] = []
  const stored: Record<string, unknown> = { 'allow:/p': true, lang: 'ru' }
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  // asked long ago: the mock clock starts at 0
  on('store.get', (_, e) => ({ value: (stored[e.key] ?? -1e12) as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    ran.push(e.argv.join(' '))
    return { value: { exitCode: 0, stdout: JSON.stringify(QUESTION), stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'The background task has finished with no errors', wait: false, origin: { kind: 'task-notification' } })
  await clock.advance(5)
  expect(ran.length).toBe(0)
  expect(stored.lang).toBe('ru')
  await $.prompt.submit({ text: 'please build the page for me now', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect(ran.length).toBeGreaterThan(0)
  expect(stored.lang).toBe('en')
})

test('a failure the person must fix is shown; other failures stay quiet', async ($, on) => {
  const clock = mock.clock(on)
  let exitCode = 3
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', () => ({
    value: { exitCode, stdout: '', stderr: 'Log in to Claude Code.\n(claude failed: /login)', isStdoutTruncated: false, isStderrTruncated: false },
  }))
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /Log in/ }))?.text).toBe('Projectale: Log in to Claude Code.')
  await ui.press({ key: 'close' })
  expect(await ui.find({ type: 'Text', text: /Log in/ })).toBeUndefined()
  await ui.unmount()

  exitCode = 1
  await clock.advance(11 * 60 * 1000)
  await $.prompt.submit({ text: 'more', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const quiet = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await quiet.find({ type: 'Text', text: /Projectale/ })).toBeUndefined()
  await quiet.unmount()
})

const RAN = { stderr: '', isStdoutTruncated: false, isStderrTruncated: false }

function engine(on: Parameters<TestBody>[1], stored: Record<string, unknown>, now = () => 0, id = () => 'now',
  env: Record<string, string> = {}, root = '/p') {
  on('clock.now', () => ({ value: now() }))
  on('session.root', () => ({ value: root }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: id() }))
  on('env.get', (_, e) => ({ value: env[e.name] ?? '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('store.delete', (_, e) => {
    delete stored[e.key]
    return { value: undefined as never }
  })
}

test('/projectale analyze runs the program on this project and shows what it printed', async ($, on) => {
  const runs: string[][] = []
  engine(on, {})
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    expect(e.init?.cwd).toBe('/home/me')
    expect(e.init?.timeoutMs).toBe(600_000) // an analysis takes minutes
    return { value: { ...RAN, exitCode: 0, stdout: 'Task setting: say what done looks like' } }
  })

  const done = await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  expect(done.text).toBe('Task setting: say what done looks like')
  expect(runs[0]?.slice(-4)).toEqual(['analyze', '--chat', '--project', '/p'])
})

test('while /projectale analyze runs, the band says so, and an unanswered offer comes back after it', async ($, on) => {
  let finish = () => {}
  const { settle } = firstDay(on, {}, '2\n', false, new Promise<void>(resolve => { finish = resolve }))
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ key: 'review' })).toBeDefined()

  const running = $.command.run({ command: 'projectale', args: 'analyze' } as never)
  await settle()
  expect((await ui.find({ type: 'Text', text: /reviewing/ }))?.text).toBe('Projectale is reviewing your latest session…')
  expect(await ui.find({ key: 'review' })).toBeUndefined()
  finish()
  expect((await running).text).toBe('done')
  expect(await ui.find({ type: 'Text', text: /reviewing/ })).toBeUndefined()
  expect(await ui.find({ key: 'review' })).toBeDefined()
  await ui.unmount()
})

test('/projectale analyze in a project the person allowed passes that on', async ($, on) => {
  const runs: string[][] = []
  engine(on, { 'allow:/p': true })
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    return { value: { ...RAN, exitCode: 0, stdout: 'done' } }
  })

  await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  // without --allow the program, not run in a terminal, stops and asks for it
  expect(runs[0]?.slice(-5)).toEqual(['analyze', '--chat', '--project', '/p', '--allow'])
})

test('without Python, the commands say where to get it', async ($, on) => {
  engine(on, {})
  on('process.run', () => ({ value: { ...RAN, exitCode: 1, stdout: '', stderr: 'No module named projectale' } }))
  on('process.spawn', async function* () {
    yield { stream: 'stderr' as const, text: 'No module named projectale' }
    return { value: { code: 1, signal: null } }
  })

  for (const args of ['analyze', 'dashboard']) {
    const done = await $.command.run({ command: 'projectale', args } as never)
    expect(done.text).toContain('python.org/downloads')
  }
})

test('the plugin runs its own copy of the program first, from its folder', async ($, on) => {
  const runs: { argv: string[]; env?: Record<string, string> }[] = []
  engine(on, {})
  on('process.run', (_, e) => {
    runs.push({ argv: [...e.argv], env: e.init?.env })
    return { value: { ...RAN, exitCode: 0, stdout: 'done' } }
  })
  await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  expect(runs.length).toBe(1)
  expect(runs[0]?.argv.slice(0, 2)).toEqual(['python', '-c'])
  expect(runs[0]?.argv[2]).toContain('os.environ["PROJECTALE_CODE"]')
  expect(runs[0]?.env?.PROJECTALE_CODE).toMatch(/./) // the plugin's own folder
  expect(runs[0]?.env?.PROJECTALE_LANG).toBe('en')
})

test('the program speaks the language the plugin speaks', async ($, on) => {
  const runs: (Record<string, string> | undefined)[] = []
  engine(on, { lang: 'ru' }) // the person writes Russian; the system says nothing of it
  on('process.run', (_, e) => {
    runs.push(e.init?.env)
    return { value: { ...RAN, exitCode: 0, stdout: 'готово' } }
  })
  await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  expect(runs[0]?.PROJECTALE_LANG).toBe('ru')
})

test('a language the person set wins over the one they write in', async ($, on) => {
  const runs: (Record<string, string> | undefined)[] = []
  engine(on, { lang: 'ru' }, undefined, undefined, { PROJECTALE_LANG: 'en' })
  on('process.run', (_, e) => {
    runs.push(e.init?.env)
    return { value: { ...RAN, exitCode: 0, stdout: 'done' } }
  })
  const reply = await $.command.run({ command: 'projectale', args: 'xyz' } as never)
  expect(reply.text).toContain('Type /projectale')
  await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  expect(runs[0]?.PROJECTALE_LANG).toBe('en')
})

test('the Windows "python" that only opens the Store counts as no program', async ($, on) => {
  const STORE = 'Python was not found; run without arguments to install from the Microsoft Store, ' +
    'or disable this shortcut from Settings > Manage App Execution Aliases.\r\n'
  engine(on, {})
  on('process.run', (_, e) => {
    if (e.argv[0] === 'projectale') throw new Error('not found')
    return { value: { ...RAN, exitCode: 9009, stdout: '', stderr: STORE } }
  })
  on('process.spawn', async function* (_, e) {
    if (e.argv[0] === 'projectale') throw new Error('not found')
    yield { stream: 'stderr' as const, text: STORE }
    return { value: { code: 9009, signal: null } }
  })

  for (const args of ['analyze', 'dashboard']) {
    const done = await $.command.run({ command: 'projectale', args } as never)
    expect(done.text).toContain('python.org/downloads')
  }
})

test('the dashboard address is read whole when its port comes in two pieces', async ($, on) => {
  engine(on, {})
  on('process.spawn', async function* () {
    // 8765 was busy, so the program took 8766; the pipe cut the line in two
    yield { stream: 'stdout' as const, text: 'Dashboard is running\nhttp://127.0.0.1:87' }
    yield { stream: 'stdout' as const, text: '66\n' }
    await new Promise(() => {})
    return { value: { code: 0, signal: null } }
  })

  const done = await $.command.run({ command: 'projectale', args: 'dashboard' } as never)
  expect(done.text).toContain('http://127.0.0.1:8766\n')
})

test('/projectale dashboard starts the server once and gives its address', async ($, on) => {
  const started: string[][] = []
  engine(on, {})
  on('process.spawn', async function* (_, e) {
    started.push([...e.argv])
    yield { stream: 'stdout' as const, text: 'Dashboard is running\nhttp://127.0.0.1:8765\n' }
    await new Promise(() => {}) // a server runs until stopped
    return { value: { code: 0, signal: null } }
  })

  const [first, quick] = await Promise.all(['dashboard', ''].map((args) =>
    $.command.run({ command: 'projectale', args } as never)))
  expect(first!.text).toContain('http://127.0.0.1:8765')
  expect(quick!.text).toContain('http://127.0.0.1:8765')
  const again = await $.command.run({ command: 'projectale', args: '' } as never) // the command alone
  expect(again.text).toContain('http://127.0.0.1:8765')
  expect(started.length).toBe(1)
  expect(started[0]?.slice(-3)).toEqual(['dashboard', '--project', '/p'])
})

for (const isOn of [true, false]) test(`/projectale says what is ${isOn ? 'on' : 'off'} here and what to do next`, async ($, on) => {
  engine(on, isOn ? { 'allow:/p': true, 'plan:/p': true } : {})
  on('process.spawn', async function* () {
    yield { stream: 'stdout' as const, text: 'Dashboard is running\nhttp://127.0.0.1:8765\n' }
    await new Promise(() => {})
    return { value: { code: 0, signal: null } }
  })
  on('process.run', (_, e) => {
    expect(e.argv).toContain('status')
    return { value: { exitCode: 0, stdout: '{"answered": 7, "right": 5, "back": 2, "sessions": 3, "today": ["Lists", "Keys", "Refs", "Effects", "Context", "Props", "State"]}', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })

  const { text } = await $.command.run({ command: 'projectale', args: '' } as never)
  expect(text).toContain('http://127.0.0.1:8765\n')
  expect(text).toContain(isOn ? 'Questions: on' : 'Questions: off. To turn them on: /projectale on')
  if (isOn) expect(text).toContain('Questions: on, the next one comes while Claude works on your task. Answered 7, right 5. 2 will come back: wrong, or answered with the hint')
  expect(text).toContain('Topics today: …, Keys, Refs, Effects, Context, Props, State\n')
  expect(text).toContain('What is sent to Claude: https://github.com/Anime5hka/projectale/blob/main/docs/privacy.md')
  expect(text!.includes('http://127.0.0.1:8765/knowledge#profile')).toBe(isOn)
  expect(text).toContain('Not reviewed yet: 3 sessions. To review the latest: /projectale analyze')
  expect(text).toContain(isOn ? 'Plan before a task: on' : 'To turn it on: /projectale plan on')
})

test('after a session with work in an allowed project, the next one offers analysis and runs nothing', async ($, on) => {
  const ran: string[] = []
  const stored: Record<string, unknown> = { 'allow:/p': true, 'worked:/p': 'before' }
  engine(on, stored)
  on('command.register', () => ({ value: undefined as never }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('process.run', (_, e) => {
    ran.push(e.argv.join(' '))
    return { value: { ...RAN, exitCode: 0, stdout: '' } }
  })

  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true } as never)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /projectale analyze/ })).toBeDefined()
  expect(stored['worked:/p']).toBeUndefined() // once only: work in this session offers it again
  expect(ran.length).toBe(0)
  await ui.unmount()
})

test('a session without work, or one that was analyzed, offers nothing to the next', async ($, on) => {
  const stored: Record<string, unknown> = { 'allow:/p': true, 'worked:/p': 'first' }
  let id = 'second'
  engine(on, stored, () => 0, () => id)
  on('command.register', () => ({ value: undefined as never }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('process.run', () => ({ value: { ...RAN, exitCode: 0, stdout: 'Task setting: fine' } }))
  const hint = async () => {
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    const found = await ui.find({ type: 'Text', text: /projectale analyze/ })
    if (found) await ui.press({ key: 'close' })
    await ui.unmount()
    return found !== undefined
  }

  // the second session shows the hint for the first, and nobody works in it
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true } as never)
  expect(await hint()).toBe(true)
  id = 'third'
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true } as never)
  expect(await hint()).toBe(false)

  // the third works and analyzes it: the fourth has nothing new to look at
  stored['worked:/p'] = 'third'
  await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  id = 'fourth'
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true } as never)
  expect(await hint()).toBe(false)
})

test('no hint where questions are off', async ($, on) => {
  engine(on, { 'allow:/p': false, 'worked:/p': 'before' })
  on('command.register', () => ({ value: undefined as never }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))

  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true } as never)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /projectale analyze/ })).toBeUndefined()
  await ui.unmount()
})

test('an unknown word lists the commands', async ($, on) => {
  engine(on, {})
  const done = await $.command.run({ command: 'projectale', args: 'quiz' } as never)
  expect(done.text).toBe('Type /projectale to open the dashboard, or /projectale on, off, plan on, plan off or analyze.')
})

test('a program that runs out of time is not taken for a missing one, and is not started again', async ($, on) => {
  const runs: string[][] = []
  let now = 0
  engine(on, {}, () => now)
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    now += e.init?.timeoutMs ?? 30_000 // the engine kills it and rejects
    throw new Error('Command timed out')
  })

  const done = await $.command.run({ command: 'projectale', args: 'analyze' } as never)
  expect(runs.length).toBe(1) // another way to start it would run the model again
  expect(done.text).not.toContain('pip install')
})

test('a question may take as long as the program gives the model', async ($, on) => {
  const limits: number[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', (_, e) => {
    limits.push(e.init?.timeoutMs ?? 30_000)
    return { value: { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  expect(limits[0]).toBeGreaterThan(300_000) // projectale/llm.py waits up to 300 s for the model
})

test('the answer sends the whole card back, concept and area included', async ($, on) => {
  const card = { ...QUESTION, concept: 'File I/O', area: 'Python', technology: 'FastAPI', difficulty: 'medium', review: true, known: false, correct: 1 }
  const saved: string[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', (_, e) => {
    if (e.argv.includes('--save')) saved.push(e.init?.stdin ?? '')
    return { value: { ...RAN, exitCode: 0, stdout: e.argv.includes('--save') ? '{"back": true, "level": "hard", "changed": true}' : JSON.stringify(card) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /^Projectale · FastAPI · medium · not known last time$/ })).toBeDefined()
  await ui.press({ key: 'option1' })
  expect(JSON.parse(saved[0] ?? '{}')).toEqual({ ...card, picked: 1, sure: true })
  expect(await ui.find({ type: 'Text', text: /^Right\. New level: FastAPI, hard\.$/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /^Claude has changed this code since/ })).toBeDefined()
  await ui.unmount()
})

for (const [technology, line] of [['Git', /^Projectale · Git · easy$/], ['FastAPI', /^Projectale · FastAPI · easy · used in app\.py$/]] as const) test(`a question on ${technology} says which file uses it, if one does`, async ($, on) => {
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', () => ({ value: { ...RAN, exitCode: 0, stdout: JSON.stringify({ ...QUESTION, quote: '', technology, difficulty: 'easy', place: technology === 'Git' ? '' : 'app.py' }) } }))
  on('prompt.submit', (_, e) => ({ text: e.text }))
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: line })).toBeDefined()
  await ui.unmount()
})

test('a question that arrives after /projectale off is not shown', async ($, on) => {
  const stored: Record<string, unknown> = { 'allow:/p': true }
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: (e.key.startsWith('asked:') ? -1e12 : stored[e.key]) as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', () => ({ value: { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } }))
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await $.command.run({ command: 'projectale', args: 'off' } as never) // while the question is made
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /Where is data/ })).toBeUndefined()
  await ui.unmount()
})

test('on Windows the program ends its lines with \\r\\n: the message keeps none of it', async ($, on) => {
  const clock = mock.clock(on)
  on('session.root', () => ({ value: 'C:\\p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: 'C:\\Users\\me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', () => ({
    value: { ...RAN, exitCode: 3, stdout: '', stderr: 'Log in to Claude Code.\r\n(claude failed: /login)\r\n' },
  }))
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /Log in/ }))?.text).toBe('Projectale: Log in to Claude Code.')
  await ui.unmount()
})

// Python gone, or a save that fails (a locked database): the answer still shows, and the log says why.
for (const fail of ['throw', 'exit'] as const) {
  test(`an answer whose save fails (${fail}) still shows the explanation, and the failure is logged`, async ($, on) => {
    const logs: string[] = []
    const clock = mock.clock(on)
    on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
    on('session.id', () => ({ value: 'now' }))
    on('env.get', () => ({ value: '/home/me' }))
    on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
    on('store.set', () => ({ value: undefined }))
    on('ui.log', (_, e) => {
      logs.push(e.text)
      return { value: undefined }
    })
    on('process.run', (_, e) => {
      if (!e.argv.includes('--save')) return { value: { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } }
      if (fail === 'throw') throw new Error('python went away')
      return { value: { ...RAN, exitCode: 1, stdout: '', stderr: 'sqlite3.OperationalError: database is locked' } }
    })
    on('prompt.submit', (_, e) => ({ text: e.text }))

    await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
    await clock.advance(5)
    await clock.advance(5)
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    await ui.press({ key: 'option1' })
    expect(await ui.find({ type: 'Text', text: /Not quite/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /comes back/ })).toBeUndefined()
    expect(logs.some(line => line.startsWith('answer not saved'))).toBe(true)
    if (fail === 'exit') expect(logs.join('\n')).toContain('database is locked')
    await ui.unmount()
  })
}

test('a project with no code from the AI yet does not use up the pause', async ($, on) => {
  const deleted: string[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('allow:') ? true : -1e12 }))
  on('store.set', () => ({ value: undefined }))
  on('store.delete', (_, e) => {
    deleted.push(e.key)
    return { value: undefined }
  })
  on('process.run', () => ({ value: { ...RAN, exitCode: 4, stdout: '', stderr: 'No code written by the AI was found.' } }))
  on('prompt.submit', (_, e) => ({ text: e.text }))

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  expect(deleted).toContain('asked:/p')
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text' })).toBeUndefined() // nothing to show for it
  await ui.unmount()
})

test('a clock set back does not stop the questions', async ($, on) => {
  const stored: Record<string, unknown> = { 'allow:/p': true, 'asked:/p': 5 * 60 * 60 * 1000 }
  const asks: string[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    asks.push(e.argv.join(' '))
    return { value: { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect(asks.length).toBe(1)
  await $.prompt.submit({ text: 'go on', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect(asks.length).toBe(1) // the pause goes from the new time
})

test('questions come at most once in ten minutes', async ($, on) => {
  const stored: Record<string, unknown> = { 'allow:/p': true, 'asked:/p': -9 * 60 * 1000 }
  const asks: string[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    if (e.argv.includes('ask')) asks.push(e.argv.join(' '))
    return { value: { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect(asks.length).toBe(0) // nine minutes after the last one
  const on9 = (await $.command.run({ command: 'projectale', args: 'on' } as never)) as { text: string }
  expect(on9.text).toMatch(/\nQuestions: on, the next one in 1 min or later\.$/)
  await clock.advance(60 * 1000)
  await $.prompt.submit({ text: 'go on', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect(asks.length).toBe(1)
})

test('in a new project the question comes after the first file Claude writes', async ($, on) => {
  const stored: Record<string, unknown> = { 'allow:/p': true }
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('asked:') && !(e.key in stored) ? -1e12 : stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  let hasCode = false
  let asked = 0
  on('store.delete', (_, e) => {
    delete stored[e.key]
    return { value: undefined }
  })
  on('process.run', () => {
    asked += 1
    return { value: hasCode ? { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } : { ...RAN, exitCode: 4, stdout: '', stderr: 'No code written by the AI was found.' } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  on('tool.call', { tool: 'Write' }, (_, e) => {
    if (e.file_path === '/p/denied.py') return { deny: 'no' }
    hasCode = true
    return { result: 'ok' } as never
  })
  const write = (file: string) => $.tool.call({ tool: 'Write', file_path: file, content: 'x = 1' })

  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect(asked).toBe(1)
  await write('/p/denied.py')
  await clock.advance(5000)
  expect(asked).toBe(1) // nothing was written
  await $.tool.call({ tool: 'Write', file_path: '/p/sub.py', content: 'x = 1', agentId: 'a1' })
  await clock.advance(5000)
  expect(asked).toBe(1) // a subagent's work is not in this session's log

  await write('/p/app.py')
  await write('/p/db.py')
  await clock.advance(5000)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /Where is data/ }))?.text).toBe('Where is data saved?')
  await write('/p/more.py')
  await clock.advance(5000)
  expect(asked).toBe(2) // one question, however many files
  await ui.unmount()
})

// Claude often writes files with a shell command; it noted no Write or Edit then, and no question came.
for (const [command, count, isError] of [
  ["mkdir -p src && cat > src/app.js <<'EOF'\nconst x = 1\nEOF", 2], ["sed -i 's/a/b/' app.py", 2], ['npm create vite@latest shop', 2],
  ['echo "x = 1" | tee app.py', 2], ['ls -la && cat package.json 2>/dev/null; node -v 2>&1', 1], ['git status', 1],
  ['cp draft.py app.py && python3 -m unittest', 2, true],
  ["python3 - <<'E'\nfrom pathlib import Path\nPath('app.py').write_text('x = 1')\nE", 2],
] as [string, number, boolean?][]) test(`after "${command.split('\n')[0]}" in a new project there are ${count} looks for code`, async ($, on) => {
  const stored: Record<string, unknown> = { 'allow:/p': true }
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: e.key.startsWith('asked:') && !(e.key in stored) ? -1e12 : stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('store.delete', (_, e) => {
    delete stored[e.key]
    return { value: undefined }
  })
  let asked = 0
  on('process.run', () => {
    asked += 1
    return { value: { ...RAN, exitCode: 4, stdout: '', stderr: 'No code written by the AI was found.' } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  on('tool.call', { tool: 'Bash' }, () => (isError ? { result: 'Exit code 1', isError } : { result: { stdout: '' } }) as never)
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await $.tool.call({ tool: 'Bash', command, description: 'x' } as never)
  await clock.advance(5000)
  await clock.advance(5)
  expect(asked).toBe(count)
})

test('the plugin speaks the language the person writes in', async ($, on) => {
  const stored: Record<string, unknown> = {}
  mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', (_, e) => ({ value: e.name === 'LANG' ? 'en_US.UTF-8' : e.name === 'PROJECTALE_LANG' ? undefined : '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))

  expect((await $.command.run({ command: 'projectale', args: 'help' } as never) as { text: string }).text).toMatch(/^Type/)
  await $.prompt.submit({ text: 'Сделай кнопку', wait: false, origin: { kind: 'composer' } })
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /задавать вопросы/ })).toBeDefined()
  await ui.unmount()
  expect((await $.command.run({ command: 'projectale', args: 'off' } as never) as { text: string }).text).toMatch(/выключены/)
  // "ok" or a pasted error does not switch it to English; an English request does
  await $.prompt.submit({ text: 'ok', wait: false, origin: { kind: 'composer' } })
  await $.prompt.submit({ text: 'npm ERR! missing script: dev\nat run', wait: false, origin: { kind: 'composer' } })
  await $.prompt.submit({ text: "TypeError: cannot read properties of undefined (reading 'map')", wait: false, origin: { kind: 'composer' } })
  expect(stored.lang).toBe('ru')
  await $.prompt.submit({ text: 'please add a button that saves the list', wait: false, origin: { kind: 'composer' } })
  expect(stored.lang).toBe('en')
})

test('with plan on, a task gets the "how I understood you" note; short replies and other projects do not', async ($, on) => {
  const stored: Record<string, unknown> = { 'plan:/p': true }
  const seen: (readonly string[] | undefined)[] = []
  mock.clock(on)
  let cwd = '/p'
  let id = 'now'
  on('session.root', () => ({ value: cwd }))
  on('session.id', () => ({ value: id }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('store.delete', (_, e) => {
    delete stored[e.key]
    return { value: undefined }
  })
  on('session.compact', () => ({ skip: 'test' }))
  on('process.run', () => ({ value: { exitCode: 1, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('prompt.submit', (_, e) => {
    seen.push(e.context)
    return { text: e.text }
  })

  await $.prompt.submit({ text: 'add CSV export to the stats screen', wait: false, origin: { kind: 'composer' } })
  expect(seen[0]?.some(block => block.includes('How I understood it'))).toBe(true)
  expect(seen[0]?.some(block => block.includes('**Not said:**') && block.includes('**Не сказано:**'))).toBe(true)
  await $.prompt.submit({ text: 'да, давай', wait: false, origin: { kind: 'composer' } })
  expect(seen[1]).toBeUndefined()
  await $.prompt.submit({ text: '添加导出CSV的按钮', wait: false, origin: { kind: 'composer' } }) // no spaces to count words by
  expect(seen[2]?.some(block => block.includes('How I understood it'))).toBe(true)
  // The whole note went with the first task, and it is still in the conversation.
  expect(seen[2]!.join('').length).toBeLessThan(seen[0]!.join('').length / 3)
  await $.prompt.submit({ text: '好的', wait: false, origin: { kind: 'composer' } })
  expect(seen[3]).toBeUndefined()
  cwd = '/other'
  await $.prompt.submit({ text: 'add CSV export to the stats screen', wait: false, origin: { kind: 'composer' } })
  expect(seen[4]).toBeUndefined()

  cwd = '/p'
  id = 'later' // a new session has not seen the note
  await $.prompt.submit({ text: 'add CSV export to the stats screen', wait: false, origin: { kind: 'composer' } })
  expect(seen[5]).toEqual(seen[0])
  await $.session.compact({ trigger: 'manual', messages: [{ role: 'user', text: 'hi', toolUses: [], toolResults: [] }] } as never) // and a summary does not keep it
  await $.prompt.submit({ text: 'add CSV export to the stats screen', wait: false, origin: { kind: 'composer' } })
  expect(seen[6]).toEqual(seen[0])
})

test('/projectale plan on and off are kept per project', async ($, on) => {
  const stored: Record<string, unknown> = {}
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  const reply = await $.command.run({ command: 'projectale', args: 'plan on' } as never)
  expect(stored['plan:/p']).toBe(true)
  expect(reply.text).toContain('understood you')
  await $.command.run({ command: 'projectale', args: 'plan off' } as never)
  expect(stored['plan:/p']).toBe(false)
  await $.command.run({ command: 'projectale', args: ' Plan  ON ' } as never)  // typed by hand on a phone
  expect(stored['plan:/p']).toBe(true)
})

for (const [root, link, project] of [
  ['/p/.claude/worktrees/one', 'gitdir: /p/.git/worktrees/one\n', '/p'],
  ['/w/two', 'gitdir: ../../p/.git/worktrees/two\n', '/p'], // worktree.useRelativePaths of Git
  ['C:\\p-two', 'gitdir: C:/p/.git/worktrees/p-two\n', 'C:\\p'],
  ['/p/lib', 'gitdir: ../.git/modules/lib\n', '/p/lib'], // a submodule is another project
] as const) {
  test(`what is chosen in ${root} is kept for ${project}`, async ($, on) => {
    const stored: Record<string, unknown> = {}
    on('session.root', () => ({ value: root }))
    on('env.get', () => ({ value: '/home/me' }))
    on('fs.read', (_, e) => {
      if (!e.path.endsWith('.git')) throw new Error('ENOENT')
      return { value: link }
    })
    on('store.get', (_, e) => ({ value: stored[e.key] as never }))
    on('store.set', (_, e) => {
      stored[e.key] = e.value
      return { value: undefined }
    })
    await $.command.run({ command: 'projectale', args: 'plan on' } as never)
    const reply = await $.command.run({ command: 'projectale', args: 'off' } as never)
    expect(stored).toEqual({ [`plan:${project}`]: true, [`allow:${project}`]: false })
    expect(reply.text).toBeTruthy()
  })
}

// A question closed with 0 before it was answered: kept per project, and asked once more at the next
// question in place of a new one, which would use the person's limits again.
function closing(on: Parameters<TestBody>[1], stored: Record<string, unknown>, file: { code: string | null },
  question: object = QUESTION) {
  const clock = mock.clock(on)
  const asks: string[] = []
  const saved: string[] = []
  stored['allow:/p'] = true
  stored['asked:/p'] = -1e12
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('store.delete', (_, e) => {
    delete stored[e.key]
    return { value: undefined as never }
  })
  on('fs.read', (_, e) => {
    const path = e.path.replace(/^[A-Z]:/i, '').replaceAll('\\', '/') // Windows writes it its own way
    if (path === '/p/.git') throw new Error('it is a folder')
    expect(path).toBe('/p/app.py')
    if (file.code === null) throw new Error(`read ${e.path} failed: ENOENT`)
    return { value: file.code }
  })
  on('process.run', (_, e) => {
    if (e.argv.includes('--save')) {
      saved.push(e.init?.stdin ?? '')
      return { value: { ...RAN, exitCode: 0, stdout: '{"back": false}' } }
    }
    asks.push(e.argv.join(' '))
    return { value: { ...RAN, exitCode: 0, stdout: JSON.stringify(question) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  return { clock, asks, saved }
}

const CODE = 'import pathlib\n\ndef save(path, data):\n    path.write_text(data)\n'
const CHANGED = 'def save(path, data):\n    path.write_bytes(data)\n'

async function nextQuestion($: Parameters<TestBody>[0], clock: ReturnType<typeof mock.clock>, first = false) {
  if (!first) await clock.advance(11 * 60 * 1000) // the pause between two questions
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  return $.ui.mount({ ...BAND, surface: 'terminal' })
}

test('a question closed without an answer comes back once, as it was, and no new one is made', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { clock, asks } = closing(on, stored, { code: CODE })

  let ui = await nextQuestion($, clock, true)
  await ui.press({ key: 'close' })
  expect(await ui.find({ type: 'Text', text: /Where is data/ })).toBeUndefined()
  expect(stored['closed:/p']).toBeDefined()
  await ui.unmount()

  ui = await nextQuestion($, clock)
  expect((await ui.find({ type: 'Text', text: /Where is data/ }))?.text).toBe('Where is data saved?') // not "Again:"
  expect(await ui.find({ type: 'Text', text: /closed without an answer last time$/ })).toBeDefined()
  expect(asks.length).toBe(1) // the program was not asked for another
  for (const [index, option] of QUESTION.options.entries()) {
    expect((await ui.find({ key: `option${index}` }))?.props.label).toBe(option)
  }
  expect(await ui.find({ key: 'hint' })).toBeUndefined() // this question has none
  // closed again: it is dropped, not asked a third time
  await ui.press({ key: 'close' })
  expect(stored['closed:/p']).toBeUndefined()
  await ui.unmount()

  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(2)
  await ui.unmount()
})

test('a question that came back and is answered goes on as usual', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { clock, asks, saved } = closing(on, stored, { code: CODE })

  let ui = await nextQuestion($, clock, true)
  await ui.press({ key: 'close' })
  await ui.unmount()
  ui = await nextQuestion($, clock)
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: /Not quite/ })).toBeDefined()
  expect(JSON.parse(saved[0] ?? '{}')).toMatchObject({ question: 'Where is data saved?', picked: 1 })
  await ui.press({ key: 'close' }) // the result, not the question: nothing is kept
  expect(stored['closed:/p']).toBeUndefined()
  await ui.unmount()

  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(2)
  await ui.unmount()
})

test('two quick presses save one answer: the first', async ($, on) => {
  const { clock, saved } = closing(on, {}, { code: CODE })
  const ui = await nextQuestion($, clock, true)
  await Promise.all([ui.press({ key: 'option1' }), ui.press({ key: 'option0' })])
  expect(saved.map(text => JSON.parse(text).picked)).toEqual([1])
  expect(await ui.find({ type: 'Text', text: /Not quite/ })).toBeDefined()
  await ui.unmount()
})

test('/projectale on typed again keeps the open question', async ($, on) => {
  const { clock, asks } = closing(on, {}, { code: CODE })
  const ui = await nextQuestion($, clock, true)
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await clock.advance(5)
  await clock.advance(5)
  expect(await ui.find({ type: 'Text', text: /Where is data/ })).toBeDefined()
  expect(asks.filter(argv => argv.includes(' ask ')).length).toBe(1)
  await ui.unmount()
})

test('a question still open when the session ends comes with the next message, without the pause', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { clock, asks } = closing(on, stored, { code: CODE })
  on('session.end', (_, e) => ({ sessionId: e.sessionId }) as never)
  const end = (reason: string) => $.session.end({ reason, sessionId: 'now', resume: 'now' } as never)

  let ui = await nextQuestion($, clock, true)
  await ui.unmount()
  await end('unload') // the plugin was reloaded: the card is still there
  expect(stored['closed:/p']).toBeUndefined()
  await end('clear')
  expect(stored['closed:/p']).toBeDefined()
  expect(stored['asked:/p']).toBeUndefined()
  expect(asks.length).toBe(1) // nothing new was made for it
})

test('an answered question does not come back as a closed one', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { clock, asks, saved } = closing(on, stored, { code: CODE })

  let ui = await nextQuestion($, clock, true)
  await ui.press({ key: 'option2' })
  expect(JSON.parse(saved[0] ?? '{}').picked).toBe(2)
  await ui.press({ key: 'close' })
  expect(stored['closed:/p']).toBeUndefined()
  await ui.unmount()

  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(2)
  await ui.unmount()
})

test('a closed question about code that has changed or gone is not asked again', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const file: { code: string | null } = { code: CODE }
  const { clock, asks } = closing(on, stored, file)

  for (const changed of [CHANGED, null]) { // the quoted line is gone, then the whole file
    file.code = CODE
    const ui = await nextQuestion($, clock, asks.length === 0)
    await ui.press({ key: 'close' })
    await ui.unmount()
    file.code = changed
    const next = await nextQuestion($, clock)
    expect(stored['closed:/p']).toBeUndefined()
    await next.press({ key: 'option0' }) // the new question, answered
    await next.unmount()
  }
  expect(asks.length).toBe(4) // each time a new question was made
})

test('a closed question on general knowledge comes back though the code changed, without a stale quote', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const file: { code: string | null } = { code: CODE }
  const { clock, asks } = closing(on, stored, file, { ...QUESTION, concept: 'File I/O', area: 'Python' })

  let ui = await nextQuestion($, clock, true)
  await ui.press({ key: 'close' })
  await ui.unmount()
  file.code = CHANGED
  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(1)
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: /Not quite/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /write_text/ })).toBeUndefined() // that line is no longer there
  await ui.unmount()
})

test('a project question without a quote comes back only while its file is unchanged', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const file: { code: string | null } = { code: CODE }
  const { clock, asks } = closing(on, stored, file, { ...QUESTION, quote: '', concept: 'Project architecture' })

  let ui = await nextQuestion($, clock, true)
  await ui.press({ key: 'close' })
  await ui.unmount()
  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(1) // unchanged: it came back
  await ui.press({ key: 'close' })
  await ui.unmount()

  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(2)
  await ui.press({ key: 'close' })
  await ui.unmount()
  file.code = CODE + '\nprint("changed")\n'
  ui = await nextQuestion($, clock)
  expect(asks.length).toBe(3)
  await ui.unmount()
})

// The first day: after /projectale on, past sessions here are offered for review once, and
// reviewed only on a yes. The offer counts them without sending anything.
function firstDay(on: Parameters<TestBody>[1], stored: Record<string, unknown>, count = '2\n', question = false, analyzed?: Promise<void>) {
  const clock = mock.clock(on)
  const runs: string[][] = []
  const spawned: string[][] = []
  const review = { code: 0, stdout: 'Fix the streak\n...\n{"sessions": 2, "findings": 3, "ideas": 1}\n', stderr: '' }
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: (e.key.startsWith('asked:') ? -1e12 : stored[e.key]) as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('store.delete', (_, e) => {
    delete stored[e.key]
    return { value: undefined as never }
  })
  on('process.run', async (_, e) => {
    runs.push([...e.argv])
    if (e.argv.includes('--count')) {
      // '' stands for a program from before the first-day review
      if (count === '') return { value: { ...RAN, exitCode: 2, stdout: '', stderr: 'error: unrecognized arguments: --skip now --count' } }
      return { value: { ...RAN, exitCode: 0, stdout: count } }
    }
    if (analyzed && e.argv.includes('analyze')) {
      await analyzed
      return { value: { ...RAN, exitCode: 0, stdout: 'done' } }
    }
    if (question) return { value: { ...RAN, exitCode: 0, stdout: e.argv.includes('--save') ? '' : JSON.stringify(QUESTION) } }
    return { value: { ...RAN, exitCode: 4, stdout: '', stderr: 'No code written by the AI was found.' } } // no question
  })
  on('process.spawn', async function* (_, e) {
    if (e.argv.includes('dashboard')) {
      yield { stream: 'stdout' as const, text: 'http://127.0.0.1:8765\n' }
      return { value: { code: 0, signal: null } } // a server that runs on would stop the test's clock
    }
    spawned.push([...e.argv])
    if (review.stdout) yield { stream: 'stdout' as const, text: review.stdout }
    if (review.stderr) yield { stream: 'stderr' as const, text: review.stderr }
    return { value: { code: review.code, signal: null } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  const settle = async () => {
    for (let i = 0; i < 4; i++) await clock.advance(5)
  }
  const counts = () => runs.filter(argv => argv.includes('--count')).length
  return { runs, spawned, review, settle, counts }
}

const REVIEW = ['analyze', '--project', '/p', '--last', '5', '--skip', 'now']

test('after /projectale on, past sessions are offered for review, and nothing is reviewed without a yes', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { runs, spawned, settle } = firstDay(on, stored)

  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  const counted = runs.find(argv => argv.includes('--count')) ?? []
  // the five latest past sessions, without the one going on now; counting sends nothing
  expect(counted.slice(-8)).toEqual([...REVIEW, '--count'])

  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /review your last/ }))?.text)
    .toBe('Projectale: review your last 2 sessions here now? The dashboard will show what you could have said or checked better.')
  expect(await ui.find({ type: 'Text', text: /uses your Claude limits and takes a few minutes/ })).toBeDefined()
  // prompts go on, the offer stays, and still nothing starts by itself
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await settle()
  expect(await ui.find({ type: 'Text', text: /review your last/ })).toBeDefined()
  expect(spawned.length).toBe(0)
  expect(runs.filter(argv => argv.includes('analyze') && !argv.includes('--count')).length).toBe(0)
  expect(stored['firstday:/p']).toBeUndefined()
  await ui.unmount()
})

test('yes reviews the five latest past sessions in the background, with the consent of /projectale on', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { spawned, settle, counts } = firstDay(on, stored)

  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  await ui.press({ key: 'review' })
  expect((await ui.find({ type: 'Text', text: /reviewing/ }))?.text).toBe('Projectale is reviewing your last 2 sessions…')
  expect(await ui.find({ key: 'review' })).toBeUndefined() // no second press to start it twice
  const status = async () => (await $.command.run({ command: 'projectale', args: '' } as never)).text
  expect(await status()).toContain('Projectale is reviewing your last 2 sessions…')
  expect(stored['firstday:/p']).toBe('yes')

  await settle()
  expect(spawned.length).toBe(1)
  expect(spawned[0]?.slice(-9)).toEqual([...REVIEW, '--summary', '--allow'])
  expect((await ui.find({ type: 'Text', text: /reviewed/ }))?.text)
    .toBe('Projectale reviewed 2 sessions: 3 findings, 1 idea for next time. Type /projectale to see the reports.')
  // read by the next message; and not offered again in this project
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  expect(await ui.find({ type: 'Text', text: /reviewed/ })).toBeUndefined()
  expect(await status()).toContain('Past sessions reviewed: 2, findings: 3, ideas: 1\n') // still found there
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  expect(counts()).toBe(1)
  await ui.unmount()
})

for (const [root, name] of [['/home/me/shop/web', 'web'], ['C:\\Users\\me\\shop', 'shop']] as const) test(`/projectale on names the folder ${name}, which may be a part of the repository`, async ($, on) => {
  engine(on, {}, undefined, undefined, {}, root)
  on('process.run', () => ({ value: { ...RAN, exitCode: 4, stdout: '' } }))
  const { text } = await $.command.run({ command: 'projectale', args: 'on' } as never)
  expect(text).toContain(`Questions are on for the folder ${name}: `)
})

test('0 turns the offer down for good in this project', async ($, on) => {
  const stored: Record<string, unknown> = {}
  const { spawned, settle, counts } = firstDay(on, stored)

  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  await ui.press({ key: 'noReview' })
  expect(await ui.find({ type: 'Text', text: /review your last/ })).toBeUndefined()
  expect(stored['firstday:/p']).toBe('no')

  await $.command.run({ command: 'projectale', args: 'off' } as never)
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  expect(counts()).toBe(1)
  expect(await ui.find({ type: 'Text', text: /review your last/ })).toBeUndefined()
  expect(spawned.length).toBe(0)
  await ui.unmount()
})

for (const [why, count] of [['no past sessions', '0\n'], ['an older program', '']] as const) {
  test(`nothing is offered with ${why}`, async ($, on) => {
    const { settle } = firstDay(on, {}, count)
    await $.command.run({ command: 'projectale', args: 'on' } as never)
    await settle()
    const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
    expect(await ui.find({ type: 'Text', text: /review your last/ })).toBeUndefined()
    expect(await ui.find({ type: 'Button' })).toBeUndefined()
    await ui.unmount()
  })
}

test('/projectale off takes back an offer not answered yet', async ($, on) => {
  const { settle } = firstDay(on, {})
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  await $.command.run({ command: 'projectale', args: 'off' } as never)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /review your last/ })).toBeUndefined()
  await ui.unmount()
})

test('a question waits behind the offer, and shows under the review line', async ($, on) => {
  const { settle } = firstDay(on, {}, '2\n', true)
  await $.command.run({ command: 'projectale', args: 'on' } as never) // also makes a question
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  // both use digits: the offer is shown alone
  expect(await ui.find({ type: 'Text', text: /review your last/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Where is data/ })).toBeUndefined()
  await ui.press({ key: 'review' })
  expect(await ui.find({ type: 'Text', text: /reviewing/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Where is data/ })).toBeDefined()
  await settle()
  expect(await ui.find({ type: 'Text', text: /reviewed 2 sessions/ })).toBeDefined()
  await ui.press({ key: 'option0' }) // the question's keys work as before
  expect(await ui.find({ type: 'Text', text: /^Right/ })).toBeDefined()
  await ui.unmount()
})

test('a review that fails says what to do', async ($, on) => {
  const { review, settle } = firstDay(on, {}, '1\n')
  Object.assign(review, { code: 1, stdout: '', stderr: 'Log in to Claude Code.\n(claude failed: /login)\n' })
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /review your last/ }))?.text).toContain('review your last session here')
  await ui.press({ key: 'review' })
  await settle()
  expect((await ui.find({ type: 'Text', text: /Log in/ }))?.text).toBe('Projectale: Log in to Claude Code.')
  await ui.unmount()
})

test('the offer and its result speak Russian, with the right word forms', async ($, on) => {
  const { review, settle } = firstDay(on, { lang: 'ru' }, '5\n')
  review.stdout = '{"sessions": 5, "findings": 1, "ideas": 2}\n'
  await $.command.run({ command: 'projectale', args: 'on' } as never)
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /разобрать 5 прошлых сессий здесь сейчас/ })).toBeDefined()
  await ui.press({ key: 'review' })
  expect(await ui.find({ type: 'Text', text: /разбирает 5 прошлых сессий/ })).toBeDefined()
  await settle()
  expect((await ui.find({ type: 'Text', text: /разобрал/ }))?.text)
    .toBe('Projectale разобрал 5 сессий: 1 замечание, 2 идеи на следующий раз. Напиши /projectale, чтобы посмотреть отчёты.')
  await ui.unmount()
})

// A miss on a question with a hint: a second try, of which nothing is saved.
const HINTED = { ...QUESTION, hint: 'What survives a restart?', simple: 'Like a diary.' }
async function hinted($: Parameters<TestBody>[0], on: Parameters<TestBody>[1], stored: Record<string, unknown>, room: { maxRows?: number; bodyColumns?: number } = {}, question: object = HINTED) {
  const saved: string[] = []
  const clock = mock.clock(on)
  on('session.root', () => ({ value: '/p' }))
  on('session.cwd', () => ({ value: '/p/web' })) // after a "cd web"
  on('session.id', () => ({ value: 'now' }))
  on('prompt.change', (_, e) => ({ text: e.text }))
  on('prompt.edit', (_, e) => ({ text: e.inputText, cursor: e.inputText.length }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    if (e.argv.includes('--save')) saved.push(e.init?.stdin ?? '')
    return { value: { ...RAN, exitCode: 0, stdout: e.argv.includes('--save') ? '{"back": true}' : JSON.stringify(question) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  return { saved, clock, ui: await $.ui.mount({ ...BAND, props: { ...BAND.props, ...room }, surface: 'terminal' }) }
}
const ALLOWED = () => ({ 'allow:/p': true, 'asked:/p': -1e12, 'firstday:/p': 'no' })

test('the hint opens with 5 before the answer; a right answer after it says so and comes back', async ($, on) => {
  const { saved, ui } = await hinted($, on, ALLOWED())
  expect((await ui.find({ key: 'option3' }))?.props.hotkey).toBe('4')
  expect((await ui.find({ key: 'hint' }))?.props.hotkey).toBe('5')
  expect(await ui.find({ type: 'Text', text: /What survives/ })).toBeUndefined()
  await ui.press({ key: 'hint' })
  expect(await ui.find({ type: 'Text', text: /^Hint: What survives/ })).toBeDefined()
  expect((await ui.find({ key: 'hint' }))?.props).toMatchObject({ hotkey: '5', label: 'Hide the hint' }) // a second 5 stays out of the prompt line
  await ui.press({ key: 'hint' })
  expect(await ui.find({ type: 'Text', text: /What survives/ })).toBeUndefined()
  expect(saved.length).toBe(0)
  await ui.press({ key: 'option0' })
  expect(await ui.find({ type: 'Text', text: /Right, with the hint. It comes back/ })).toBeDefined()
  expect(saved.length).toBe(1)
  expect(JSON.parse(saved[0] ?? '{}')).toMatchObject({ picked: 0, sure: false, hint: HINTED.hint, simple: HINTED.simple })
  await ui.unmount()
})

// The engine arms a digit only for a button in sight, so in a low window the last answers had no key.
test('until the first answer the question says how to answer', async ($, on) => {
  const stored = ALLOWED()
  const { ui } = await hinted($, on, stored)
  expect(await ui.find({ type: 'Text', text: /^Press the digit of your answer, without Enter\.$/ })).toBeDefined()
  for (const surface of ['mobile', 'desktop', 'vscode'] as const) { // there the answers are buttons to press
    const there = await $.ui.mount({ ...BAND, surface })
    expect(await there.find({ key: 'option0' })).toBeDefined()
    expect(await there.find({ type: 'Text', text: /digit/ })).toBeUndefined()
    await there.unmount()
  }
  await ui.press({ key: 'option0' })
  expect(stored).toMatchObject({ answered: true })
  await ui.unmount()
})

test('an empty line stands above the card where there is room for it', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED())
  expect((await ui.find({ key: 'card' }))?.props.marginTop).toBe(1)
  await ui.press({ key: 'option0' })
  expect((await ui.find({ key: 'card' }))?.props.marginTop).toBe(1)
  await ui.unmount()
})

test('no empty line above the card in a low window', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED(), { maxRows: 7 })
  expect(await ui.find({ key: 'option0' })).toBeDefined()
  expect((await ui.find({ key: 'card' }))?.props.marginTop).toBe(0)
  await ui.unmount()
})

test('someone who has answered before is not told how to answer', async ($, on) => {
  const { ui } = await hinted($, on, { ...ALLOWED(), answered: true })
  expect(await ui.find({ key: 'option0' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /^Press the digit/ })).toBeUndefined()
  await ui.unmount()
})

test('digits left in the prompt line stop the keys, and the question says so', async ($, on) => {
  let line = ''
  on('prompt.read', () => ({ value: { text: line, cursor: line.length } }))
  const { ui, clock } = await hinted($, on, ALLOWED())
  const type = async (text: string) => {
    line = text
    await ($.prompt as any).edit({ text: '', cursor: 0, start: 0, end: 0, inputText: text, origin: { kind: 'composer' } } as never)
  }
  const note = () => ui.find({ type: 'Text', text: /^Delete the digit below/ })
  // Claude Code puts the digit into the line and a moment later gives it to the button, which has
  // to be there: nothing changes in between.
  await type('5')
  expect(await note()).toBeUndefined()
  expect((await ui.find({ key: 'hint' }))?.props.hotkey).toBe('5')
  line = ''
  await clock.advance(1500)
  expect(await note()).toBeUndefined() // the button took it
  await type('55')
  await clock.advance(1500)
  expect(await note()).toBeDefined()
  expect((await ui.find({ key: 'hint' }))?.props.hotkey).toBe('5')
  await type('5 more things')
  expect(await note()).toBeUndefined()
  await type('')
  await ui.press({ key: 'option1' })
  expect(await note()).toBeUndefined()
  await type('4')
  await clock.advance(1500)
  expect(await note()).toBeDefined()
  expect((await ui.find({ key: 'close' }))?.props.hotkey).toBe('0')
  await ($.prompt as any).change({ text: '', cursor: 0, origin: { kind: 'clear' } } as never)
  expect(await note()).toBeUndefined()
  await ui.unmount()
})

test('above a Russian question its subject is named in Russian', async ($, on) => {
  const question = { ...HINTED, question: 'Что увидит посетитель?', technology: 'Web security', difficulty: 'easy' }
  const { ui } = await hinted($, on, ALLOWED(), {}, question)
  expect(await ui.find({ type: 'Text', text: /^Projectale · Веб-безопасность · лёгкий/ })).toBeDefined()
  await ui.unmount()
})

test('in a low window the question and its answers take turns', async ($, on) => {
  const { saved, ui } = await hinted($, on, ALLOWED(), { maxRows: 5 })
  expect(await ui.find({ type: 'Text', text: HINTED.question })).toBeDefined()
  expect(await ui.find({ key: 'option0' })).toBeUndefined()
  expect((await ui.find({ key: 'turn' }))?.props).toMatchObject({ hotkey: '9', label: 'Answers' })
  await ui.press({ key: 'turn' })
  expect(await ui.find({ type: 'Text', text: HINTED.question })).toBeUndefined()
  expect((await ui.find({ key: 'option3' }))?.props.hotkey).toBe('4')
  expect((await ui.find({ key: 'turn' }))?.props.label).toBe('Question')
  await ui.press({ key: 'hint' }) // the hint is by the question
  expect(await ui.find({ type: 'Text', text: /^Hint: What survives/ })).toBeDefined()
  expect(await ui.find({ key: 'option0' })).toBeUndefined()
  await ui.press({ key: 'turn' })
  expect((await ui.find({ key: 'hint' }))?.props.label).toBe('Hint') // by the answers it is out of sight
  await ui.press({ key: 'hint' })
  expect(await ui.find({ type: 'Text', text: /^Hint: What survives/ })).toBeDefined()
  await ui.press({ key: 'turn' })
  await ui.press({ key: 'option0' })
  expect(saved.length).toBe(1)
  await ui.unmount()
})

test('above the answers alone stands what is asked, if there is a row for it', async ($, on) => {
  const question = { ...HINTED, question: 'A shop keeps its orders in a list `orders` in memory, and every new order is added to it. One night the server restarts after an update. What happens to the orders?' }
  const { ui } = await hinted($, on, ALLOWED(), { maxRows: 6, bodyColumns: 60 }, question)
  await ui.press({ key: 'turn' })
  expect(await ui.find({ type: 'Text', text: /^What happens to the orders\?$/ })).toBeDefined()
  expect(await ui.find({ key: 'option3' })).toBeDefined()
  await ui.press({ key: 'turn' })
  expect(await ui.find({ type: 'Text', text: /^What happens/ })).toBeUndefined() // the whole question is back
  await ui.unmount()
})

test('in a low window the simpler words take the place of the explanation', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED(), { maxRows: 3 })
  await ui.press({ key: 'turn' })
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: HINTED.explanation })).toBeDefined()
  await ui.press({ key: 'simpler' })
  expect(await ui.find({ type: 'Text', text: HINTED.simple })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: HINTED.explanation })).toBeUndefined()
  await ui.unmount()
})

test('with room for everything nothing takes turns', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED(), { maxRows: 6 })
  expect(await ui.find({ key: 'turn' })).toBeUndefined()
  expect(await ui.find({ key: 'option3' })).toBeDefined()
  await ui.unmount()
})

test('a miss shows the answer at once, no hint and no second try, then simpler words', async ($, on) => {
  const { saved, ui } = await hinted($, on, ALLOWED())
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: /It is: In a file/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /What survives/ })).toBeUndefined()
  expect(await ui.find({ key: 'hint' })).toBeUndefined()
  expect(await ui.find({ key: 'option0' })).toBeUndefined()
  expect(await ui.find({ type: 'Text', text: /diary/ })).toBeUndefined()
  await ui.press({ key: 'simpler' })
  expect(await ui.find({ type: 'Text', text: /diary/ })).toBeDefined()
  expect((await ui.find({ key: 'simpler' }))?.props).toMatchObject({ hotkey: '1', label: 'Hide the simple words' }) // a second 1 stays out of the prompt line
  expect(JSON.parse(saved[0] ?? '{}')).toMatchObject({ picked: 1, sure: true })
  await ui.unmount()
})

test('a question on its way is announced after a short task too', async ($, on) => {
  const clock = mock.clock(on)
  let finish = () => {}
  const made = new Promise<void>(resolve => { finish = resolve })
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: (e.key.startsWith('allow:') ? true : -1e12) as never }))
  on('store.set', () => ({ value: undefined }))
  on('process.run', async () => {
    await made
    return { value: { ...RAN, exitCode: 0, stdout: JSON.stringify(QUESTION) } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text }))
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, props: { ...BAND.props, isWorking: false }, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /preparing a question/ })).toBeDefined()
  finish()
  await clock.advance(5)
  expect(await ui.find({ key: 'option0' })).toBeDefined()
  await ui.unmount()
})

test('the question and the answer picked stay above the right one, unless the window is low', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED())
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: HINTED.question })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /^Your answer: In memory$/ })).toBeDefined()
  await ui.unmount()
})

test('in a low window the answer comes without the question', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED(), { maxRows: 7 })
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Text', text: /It is: In a file/ })).toBeDefined()
  expect(await ui.find({ key: 'recap' })).toBeUndefined()
  expect(await ui.find({ key: 'close' })).toBeDefined()
  await ui.unmount()
})

test('code in a question is drawn in its own color, without the marks; a template keeps them', async ($, on) => {
  const question = { ...HINTED, question: 'What is in `word` now?', options: ['`word` is empty', '`Hi ${name}`', 'c', 'd'] }
  const { ui } = await hinted($, on, ALLOWED(), {}, question)
  expect((await ui.find({ type: 'Text', text: /^word$/ }))?.props.color).toBe('suggestion')
  expect(await ui.find({ type: 'Text', text: /`word`/ })).toBeUndefined()
  expect((await ui.find({ key: 'option0' }))?.props.label).toBe('word is empty')
  expect((await ui.find({ key: 'option1' }))?.props.label).toBe('`Hi ${name}`')
  await ui.unmount()
})

test('with room to spare the answers stand apart from the question', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED())
  expect((await ui.find({ key: 'options' }))?.props.marginTop).toBe(1)
  await ui.unmount()
})

// Claude Code's "Do you want to proceed? 1. Yes" takes a digit the moment it opens.
test('a permission window waits a second while the person may be answering, and says so', async ($, on) => {
  let mode = 'default'
  let decision: 'ask' | 'allow' = 'ask'
  on('tool.check', () => ({ decision }))
  on('classic.UserPromptSubmit', () => ({}))
  on('tool.call', { tool: 'Bash' }, () => ({ result: 'ok' }) as never)
  const { clock, saved, ui } = await hinted($, on, ALLOWED())
  const soon = { type: 'Text', text: /about to ask for permission/ } as const
  const check = async (tool = 'Bash') => {
    await $.classic.UserPromptSubmit({ prompt: 'go on', permission_mode: mode })
    let isDone = false
    const verdict = $.tool.check({ tool, input: { command: 'ls' }, approver: 'person' } as never).then(found => {
      isDone = true
      return found
    })
    await clock.advance(1)
    return { verdict, isHeld: () => !isDone }
  }

  const first = await check()
  expect(first.isHeld()).toBe(true)
  expect(await ui.find(soon)).toBeDefined()
  await ui.press({ key: 'option1' }) // the key that was already on its way answers the question
  expect(saved.length).toBe(1)
  await clock.advance(1000)
  expect((await first.verdict).decision).toBe('ask') // handed on as it came
  expect(await ui.find(soon)).toBeUndefined()

  decision = 'allow' // no window
  expect((await check()).isHeld()).toBe(false)
  decision = 'ask'
  mode = 'auto' // a model decides there, except where only the person can
  expect((await check()).isHeld()).toBe(false)
  const plan = await check('ExitPlanMode')
  expect(plan.isHeld()).toBe(true)
  await clock.advance(1000)
  mode = 'default'
  await clock.advance(61 * 1000) // nobody is answering any more
  expect((await check()).isHeld()).toBe(false)
  await ui.press({ key: 'close' })
  expect((await check()).isHeld()).toBe(false)
  await ui.unmount()
})

test('Escape in the second before a permission window does not leave the line on the screen', async ($, on) => {
  on('tool.check', () => ({ decision: 'ask' }) as const)
  // The hook ends where it stands: its sleep never comes back.
  const stopped = ((event: string, ...rest: unknown[]) =>
    (on as (...all: unknown[]) => void)(event, ...(event === 'clock.sleep' ? [() => new Promise(() => {})] : rest))) as typeof on
  const { clock, ui } = await hinted($, stopped, ALLOWED())
  const soon = { type: 'Text', text: /about to ask for permission/ } as const
  void $.tool.check({ tool: 'Bash', input: { command: 'ls' }, approver: 'person' } as never)
  await clock.advance(1)
  expect(await ui.find(soon)).toBeDefined()
  await clock.advance(1000)
  expect(await ui.find(soon)).toBeUndefined()
})

test('a question closed at its hint was not answered: it comes back once', async ($, on) => {
  const stored: Record<string, unknown> = ALLOWED()
  const { saved, ui } = await hinted($, on, stored)
  await ui.press({ key: 'hint' })
  await ui.press({ key: 'close' })
  expect(stored['closed:/p']).toBeDefined()
  expect(saved.length).toBe(0)
  await ui.unmount()
})

test('after an answer there is a link to read more, unless the window is low', async ($, on) => {
  const url = 'https://react.dev/learn/render-and-commit'
  const { ui } = await hinted($, on, ALLOWED(), {}, { ...HINTED, read: { name: 'React docs', url } })
  expect(await ui.find({ type: 'Link' })).toBeUndefined() // the page would give the answer away
  await ui.press({ key: 'option1' })
  expect((await ui.find({ type: 'Link' }))?.props.href).toBe(url)
  await ui.unmount()
})

test('a question no source has shows no link', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED(), {}, { ...HINTED, read: {} })
  await ui.press({ key: 'option1' })
  expect(await ui.find({ type: 'Link' })).toBeUndefined()
  await ui.unmount()
})

// Presses the wrong option, with a prompt that keeps its draft and a program that answers a check.
async function doubted($: Parameters<TestBody>[0], on: Parameters<TestBody>[1], check: { exitCode: number; stdout: string; stderr?: string } = { exitCode: 0, stdout: '{}' }, draft = '', isFilled = true) {
  const sent: string[] = []
  const filled: { text: string; mode?: string }[] = []
  const clock = mock.clock(on)
  const stored: Record<string, unknown> = ALLOWED()
  on('session.root', () => ({ value: '/p' }))
  on('session.id', () => ({ value: 'now' }))
  on('env.get', () => ({ value: '/home/me' }))
  on('store.get', (_, e) => ({ value: stored[e.key] as never }))
  on('store.set', (_, e) => {
    stored[e.key] = e.value
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    if (e.argv.includes('--dispute')) sent.push(e.init?.stdin ?? '')
    return { value: e.argv.includes('--dispute') ? { ...RAN, ...check }
      : { ...RAN, exitCode: 0, stdout: e.argv.includes('--save') ? '{"back": true}' : JSON.stringify(HINTED) } }
  })
  on('prompt.read', () => ({ value: { text: draft, cursor: draft.length } }) as never)
  on('prompt.fill', (_, e) => {
    filled.push({ text: e.text, mode: e.mode })
    return { isFilled } as never
  })
  on('prompt.submit', (_, e) => ({ text: e.text, context: e.context }))
  await $.prompt.submit({ text: 'build it', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  await ui.press({ key: 'option1' })
  return { sent, filled, stored, clock, ui }
}

test('a wrong question is taken back, and only closing is left', async ($, on) => {
  const { sent, clock, ui } = await doubted($, on, { exitCode: 0, stdout: '{"bad": true, "why": "A cache is a file too."}' })
  expect((await ui.find({ key: 'doubt' }))?.props.hotkey).toBe('3')
  await ui.press({ key: 'doubt' })
  expect(await ui.find({ type: 'Text', text: /Checking/ })).toBeDefined()
  expect(await ui.find({ key: 'doubt' })).toBeUndefined()
  // A prompt sent meanwhile does not put the check away.
  await $.prompt.submit({ text: 'now add a button please', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  expect(JSON.parse(sent[0] ?? '{}')).toMatchObject({ question: HINTED.question, picked: 1 })
  expect(await ui.find({ type: 'Text', text: /does not count/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /A cache is a file too/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: HINTED.explanation })).toBeUndefined()
  for (const key of ['doubt', 'chat', 'simpler']) expect(await ui.find({ key })).toBeUndefined()
  expect(await ui.find({ key: 'close' })).toBeDefined()
  expect(sent.length).toBe(1)
  await ui.unmount()
})

test('a question that was right says why, and is not checked again', async ($, on) => {
  const { filled, clock, ui } = await doubted($, on, { exitCode: 0, stdout: '{"bad": false, "why": "Memory is gone after a restart."}' })
  await ui.press({ key: 'doubt' })
  await clock.advance(5)
  expect(await ui.find({ type: 'Text', text: /The question is right/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /gone after a restart/ })).toBeDefined()
  expect(await ui.find({ key: 'doubt' })).toBeUndefined()
  await ui.press({ key: 'chat' }) // with the words the person has just read
  expect(filled[0]?.text).toMatch(/Why: Memory is gone after a restart\./)
  await ui.unmount()
})

test('a check that failed says why and can be repeated', async ($, on) => {
  const { sent, clock, ui } = await doubted($, on, { exitCode: 3, stdout: '', stderr: 'Log in to Claude Code' })
  await ui.press({ key: 'doubt' })
  await clock.advance(5)
  expect(await ui.find({ type: 'Text', text: /Log in to Claude Code/ })).toBeDefined()
  await ui.press({ key: 'doubt' })
  await clock.advance(5)
  expect(sent.length).toBe(2)
  await ui.unmount()
})

test('a sure right answer leaves nothing to take back', async ($, on) => {
  const { ui } = await hinted($, on, ALLOWED())
  await ui.press({ key: 'option0' })
  expect(await ui.find({ key: 'doubt' })).toBeUndefined()
  expect(await ui.find({ key: 'chat' })).toBeDefined()
  await ui.unmount()
})

test('asking in the chat puts the question after the draft, sends nothing and closes the card', async ($, on) => {
  const { filled, ui } = await doubted($, on, undefined, 'my draft')
  await ui.press({ key: 'chat' })
  expect(filled.length).toBe(1)
  expect(filled[0]?.mode).toBe('append')
  expect(filled[0]?.text).toMatch(/^\n\nProjectale question: Where is data saved\?\nFile: app\.py\nRight answer: In a file\nMy answer: In memory\nWhy: It writes a file\.\n\nJust explain/)
  expect(await ui.find({ key: 'close' })).toBeUndefined()
  await ui.unmount()
})

test('a prompt that is busy keeps the card', async ($, on) => {
  const toasts: string[] = []
  on('ui.toast', (_, e) => {
    toasts.push(String(e.text))
    return { value: undefined } as never
  })
  const { ui } = await doubted($, on, undefined, '', false)
  await ui.press({ key: 'chat' })
  expect(toasts[0]).toMatch(/prompt is busy/)
  expect(await ui.find({ key: 'chat' })).toBeDefined()
  await ui.unmount()
})

test('a prompt about the question starts no new one and is not planned', async ($, on) => {
  const { stored, filled, clock, ui } = await doubted($, on)
  stored['plan:/p'] = true
  await ui.press({ key: 'chat' })
  stored['asked:/p'] = -1e12
  const sent = await $.prompt.submit({ text: `${filled[0]?.text}why not a cache?`, wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  expect((sent as { context?: string[] }).context ?? []).toEqual([])
  expect(stored['asked:/p']).toBe(-1e12)
  await ui.unmount()
})
