export const COPILOT_PANEL_STORAGE_KEY = 'copilot-panel-open'

export function shouldShowCopilotPanel(pathname: string): boolean {
  if (!/^\/t\/[^/]+(?:\/.*)?$/.test(pathname)) {
    return false
  }

  return !/^\/t\/[^/]+\/chat$/.test(pathname)
}

export function getInitialCopilotPanelOpen(): boolean {
  if (typeof window === 'undefined') {
    return false
  }

  const stored = window.localStorage.getItem(COPILOT_PANEL_STORAGE_KEY)
  if (stored === null) {
    // Closed by default: the panel is optional, and a panel that opens itself
    // on a tablet covers the page before the user asks for it.
    return false
  }

  return stored === 'true'
}

export function persistCopilotPanelOpen(isOpen: boolean): void {
  if (typeof window === 'undefined') {
    return
  }

  window.localStorage.setItem(COPILOT_PANEL_STORAGE_KEY, String(isOpen))
}
