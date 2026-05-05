const MAX_IMAGE_ATTACHMENT_SIZE_BYTES = 10 * 1024 * 1024

export function getCopilotImageAttachmentsConfig() {
  return {
    enabled: true,
    accept: 'image/*',
    maxSize: MAX_IMAGE_ATTACHMENT_SIZE_BYTES,
  }
}
