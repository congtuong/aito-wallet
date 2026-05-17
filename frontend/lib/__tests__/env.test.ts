import { describe, expect, test } from 'bun:test'

// We test the function logic by importing after setting env
describe('isDevEnv', () => {
  test('returns true when NODE_ENV is development', () => {
    process.env.NODE_ENV = 'development'
    // Dynamic import to pick up the env change
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const { isDevEnv } = require('../env')
    expect(isDevEnv()).toBe(true)
  })

  test('returns false when NODE_ENV is production', () => {
    process.env.NODE_ENV = 'production'
    // Clear module cache to re-evaluate
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    delete require.cache[require.resolve('../env')]
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const { isDevEnv } = require('../env')
    expect(isDevEnv()).toBe(false)
  })

  test('returns false when NODE_ENV is test', () => {
    process.env.NODE_ENV = 'test'
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    delete require.cache[require.resolve('../env')]
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const { isDevEnv } = require('../env')
    expect(isDevEnv()).toBe(false)
  })
})
