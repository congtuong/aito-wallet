import { readFileSync } from 'node:fs'

import {
  MAX_IMAGE_ATTACHMENT_SIZE_BYTES,
  encodedAttachmentBytes,
  getCopilotImageAttachmentsConfig,
} from './copilot-chat-config'

/** JSON wrapper, message text, and the rest of the run payload. */
const ENVELOPE_BYTES = 256 * 1024
/** Documented ceiling for a Gemini request carrying inline image data. */
const GEMINI_INLINE_REQUEST_LIMIT_BYTES = 20 * 1024 * 1024

function nginxBodyLimitBytes(): number {
  const template = readFileSync(
    new URL('../../../nginx/nginx.conf.template', import.meta.url),
    'utf8',
  )
  const match = /client_max_body_size\s+(\d+)([kKmMgG])?/.exec(template)
  if (!match) throw new Error('client_max_body_size missing from the nginx template')

  const value = Number(match[1])
  const unit = (match[2] ?? '').toLowerCase()
  const multiplier = unit === 'g' ? 1024 ** 3 : unit === 'm' ? 1024 ** 2 : unit === 'k' ? 1024 : 1
  return value * multiplier
}

describe('getCopilotImageAttachmentsConfig', () => {
  it('enables image attachments with safe defaults', () => {
    const config = getCopilotImageAttachmentsConfig()

    expect(config.enabled).toBe(true)
    expect(config.accept).toContain('image/')
    expect(config.maxSize).toBeGreaterThan(0)
    expect(config.maxSize).toBe(MAX_IMAGE_ATTACHMENT_SIZE_BYTES)
  })
})

describe('chat image size budget', () => {
  it('inlines base64 at the 4/3 the request actually costs', () => {
    expect(encodedAttachmentBytes(3)).toBe(4)
    expect(encodedAttachmentBytes(MAX_IMAGE_ATTACHMENT_SIZE_BYTES)).toBe(
      Math.ceil(MAX_IMAGE_ATTACHMENT_SIZE_BYTES / 3) * 4,
    )
  })

  it('keeps an accepted photo inside the nginx body limit', () => {
    // A photo the composer accepts must not become a 413 at the edge: nginx
    // rejects the whole request before CopilotKit or /agui sees it.
    const encoded = encodedAttachmentBytes(MAX_IMAGE_ATTACHMENT_SIZE_BYTES)

    expect(encoded + ENVELOPE_BYTES).toBeLessThanOrEqual(nginxBodyLimitBytes())
  })

  it('keeps a thread of four photos inside the nginx body limit', () => {
    // CopilotKit re-sends the conversation on every run, so the pictures of
    // earlier turns travel with the next question.
    const encoded = encodedAttachmentBytes(MAX_IMAGE_ATTACHMENT_SIZE_BYTES)

    expect(4 * encoded + ENVELOPE_BYTES).toBeLessThanOrEqual(nginxBodyLimitBytes())
  })

  it('keeps one turn of photos inside the model inline-image ceiling', () => {
    // The agents drop older turns' images, so only the current turn reaches
    // the model - but that turn still has to fit.
    const encoded = encodedAttachmentBytes(MAX_IMAGE_ATTACHMENT_SIZE_BYTES)

    expect(encoded + ENVELOPE_BYTES).toBeLessThan(GEMINI_INLINE_REQUEST_LIMIT_BYTES)
  })
})
