import { resolveEffectiveTheme } from './theme-mode'

describe('resolveEffectiveTheme', () => {
  it('returns explicit light mode', () => {
    expect(resolveEffectiveTheme('light', true)).toBe('light')
    expect(resolveEffectiveTheme('light', false)).toBe('light')
  })

  it('returns explicit dark mode', () => {
    expect(resolveEffectiveTheme('dark', true)).toBe('dark')
    expect(resolveEffectiveTheme('dark', false)).toBe('dark')
  })

  it('uses system preference when mode is system', () => {
    expect(resolveEffectiveTheme('system', true)).toBe('dark')
    expect(resolveEffectiveTheme('system', false)).toBe('light')
  })
})
