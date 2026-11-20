import { afterEach, describe, expect, test } from 'bun:test'

import {
  COPILOT_PANEL_STORAGE_KEY,
  getInitialCopilotPanelOpen,
  persistCopilotPanelOpen,
  shouldShowCopilotPanel,
} from './copilot-panel'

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

  test('defaults panel closed when no preference is stored', () => {
    expect(getInitialCopilotPanelOpen()).toBe(false)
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
