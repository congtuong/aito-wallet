export const COPILOT_PANEL_STORAGE_KEY = 'copilot-panel-open'

export function shouldShowCopilotPanel(pathname: string): boolean {
  if (!/^\/t\/[^/]+(?:\/.*)?$/.test(pathname)) {
    return false
  }

  return !/^\/t\/[^/]+\/chat$/.test(pathname)
}

export function getInitialCopilotPanelOpen(): boolean {
  if (typeof window === 'undefined') {
    return true
  }

  const stored = window.localStorage.getItem(COPILOT_PANEL_STORAGE_KEY)
  if (stored === null) {
    return true
  }

  return stored === 'true'
}

export function persistCopilotPanelOpen(isOpen: boolean): void {
  if (typeof window === 'undefined') {
    return
  }

  window.localStorage.setItem(COPILOT_PANEL_STORAGE_KEY, String(isOpen))
}
