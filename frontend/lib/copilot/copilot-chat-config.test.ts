import { getCopilotImageAttachmentsConfig } from './copilot-chat-config'

describe('getCopilotImageAttachmentsConfig', () => {
  it('enables image attachments with safe defaults', () => {
    const config = getCopilotImageAttachmentsConfig()

    expect(config.enabled).toBe(true)
    expect(config.accept).toContain('image/')
    expect(config.maxSize).toBeGreaterThan(0)
  })
})
