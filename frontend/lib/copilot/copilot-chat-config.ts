/**
 * Raw bytes of one photo the chat composer accepts.
 *
 * The composer checks the file before reading it, but the request it sends is
 * larger: CopilotKit inlines the file as base64 (`4 * ceil(bytes / 3)`
 * characters) and re-sends the whole thread on every run. The cap, the nginx
 * `client_max_body_size` and the model's inline-image ceiling have to agree;
 * `copilot-chat-config.test.ts` holds all three to their numbers.
 */
export const MAX_IMAGE_ATTACHMENT_SIZE_BYTES = 5 * 1024 * 1024

/** Bytes the chat request grows by for one attachment of `rawBytes`. */
export function encodedAttachmentBytes(rawBytes: number): number {
  return Math.ceil(rawBytes / 3) * 4
}

export function getCopilotImageAttachmentsConfig() {
  return {
    enabled: true,
    accept: 'image/*',
    maxSize: MAX_IMAGE_ATTACHMENT_SIZE_BYTES,
  }
}
