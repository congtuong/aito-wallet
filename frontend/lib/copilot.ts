export function getCopilotRuntimeUrl(): string {
  return '/api/copilotkit'
}

export function getAgentName(): string {
  return 'badminton-assistant'
}

export function getAuthHeaders(token: string | null): Record<string, string> {
  if (!token) return {}
  return { Authorization: `Bearer ${token}` }
}
