import { afterEach, describe, expect, test } from 'bun:test'

import {
  COPILOT_PANEL_STORAGE_KEY,
  getInitialCopilotPanelOpen,
  persistCopilotPanelOpen,
  shouldShowCopilotPanel,
} from './copilot-panel'

class MemoryStorage {
  private readonly store = new Map<string, string>()

  clear() {
    this.store.clear()
  }

  getItem(key: string) {
    return this.store.get(key) ?? null
  }

  setItem(key: string, value: string) {
    this.store.set(key, value)
  }
}

const storage = new MemoryStorage()

Object.defineProperty(globalThis, 'window', {
  value: { localStorage: storage },
  configurable: true,
})

Object.defineProperty(globalThis, 'localStorage', {
  value: storage,
  configurable: true,
})

describe('copilot panel helpers', () => {
  afterEach(() => {
    localStorage.clear()
  })

  test('shows panel only on tenant-scoped app routes', () => {
    expect(shouldShowCopilotPanel('/')).toBe(false)
    expect(shouldShowCopilotPanel('/login')).toBe(false)
    expect(shouldShowCopilotPanel('/t/tenant-123')).toBe(true)
    expect(shouldShowCopilotPanel('/t/tenant-123/cash-outs')).toBe(true)
    expect(shouldShowCopilotPanel('/t/tenant-123/chat')).toBe(false)
  })

  test('defaults panel open when no preference is stored', () => {
    expect(getInitialCopilotPanelOpen()).toBe(true)
  })

  test('persists and restores open state', () => {
    persistCopilotPanelOpen(false)
    expect(localStorage.getItem(COPILOT_PANEL_STORAGE_KEY)).toBe('false')
    expect(getInitialCopilotPanelOpen()).toBe(false)

    persistCopilotPanelOpen(true)
    expect(localStorage.getItem(COPILOT_PANEL_STORAGE_KEY)).toBe('true')
    expect(getInitialCopilotPanelOpen()).toBe(true)
  })
})
