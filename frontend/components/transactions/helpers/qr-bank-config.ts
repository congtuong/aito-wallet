export function isMissingBankConfigError(error: unknown): boolean {
  if (!(error instanceof Error)) return false

  const message = error.message.toLowerCase()

  return (
    message.includes("no bank transfer configuration found") ||
    message.includes("receiver must have bank info")
  )
}
