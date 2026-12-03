import { expect, mock, test } from 'claude-code/testing'

const BAND = {
  plugin: 'projectale-quiz',
  component: 'AbovePrompt',
  requestId: 'band',
  props: { hasSurvey: false, isCollapsed: false, isWorking: true, maxRows: 20, bodyColumns: 80, scroll: { offset: 0, bodyRows: 19 }, view: {} },
} as const

const QUESTION = {
  file: 'app.py', question: 'Where is data saved?', options: ['In a file', 'In memory', 'Nowhere'],
  correct: 0, explanation: 'It writes a file.', quote: 'path.write_text(data)',
}

test('a wrong answer shows the explanation and the quote, and is saved', async ($, on) => {
  const saved: string[] = []
  const clock = mock.clock(on)
  on('session.cwd', () => ({ value: '/p' }))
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
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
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
  on('session.cwd', () => ({ value: '/p' }))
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
  // no digit can allow: there is nothing to press
  expect(await ui.find({ type: 'Button' })).toBeUndefined()
  await $.command.run({ command: 'projectale', args: 'off' } as never)
  await $.prompt.submit({ text: 'more', wait: false, origin: { kind: 'composer' } })

  expect(stored['allow:/p']).toBe(false)
  expect(ran.length).toBe(0)
  await ui.unmount()
})

test('a failure the person must fix is shown; other failures stay quiet', async ($, on) => {
  const clock = mock.clock(on)
  let exitCode = 3
  on('session.cwd', () => ({ value: '/p' }))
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
  await clock.advance(21 * 60 * 1000)
  await $.prompt.submit({ text: 'more', wait: false, origin: { kind: 'composer' } })
  await clock.advance(5)
  await clock.advance(5)
  const quiet = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await quiet.find({ type: 'Text', text: /Projectale/ })).toBeUndefined()
  await quiet.unmount()
})
