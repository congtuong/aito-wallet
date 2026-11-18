/**
 * Hand the QR image to the device.
 *
 * The download fallback uses the data URL directly, so it works even when the
 * base64 decode for the share sheet fails. Mobile browsers save images
 * through the share sheet (Photos/Files); a plain `<a download>` is the
 * desktop fallback. The image is the VietQR payload already rendered by the
 * dialog, so the amount and memo travel with it — an app without deeplink
 * autofill can still scan it from the library.
 */

function dataUrlToFile(dataUrl: string, filename: string): File | null {
  if (typeof File === "undefined") return null;

  const match = /^data:([^;,]+)?(;base64)?,(.*)$/.exec(dataUrl);
  if (!match) return null;

  const [, mime = "image/png", base64, data] = match;
  let bytes: Uint8Array;
  if (base64) {
    const binary = atob(data);
    bytes = new Uint8Array(binary.length);
    for (let index = 0; index < binary.length; index += 1) {
      bytes[index] = binary.charCodeAt(index);
    }
  } else {
    bytes = new TextEncoder().encode(decodeURIComponent(data));
  }
  // BlobPart wants a concrete ArrayBuffer; the copied buffer avoids the
  // ArrayBufferLike/SharedArrayBuffer generic in the DOM lib.
  const buffer = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(buffer).set(bytes);
  return new File([buffer], filename, { type: mime });
}

export async function saveQrImage(
  dataUrl: string,
  filename: string,
  title: string,
): Promise<void> {
  if (!dataUrl.startsWith("data:")) return;

  const nav = navigator as Navigator & {
    canShare?: (data: ShareData) => boolean;
    share?: (data: ShareData) => Promise<void>;
  };

  // Sharing needs a File; a decode failure must not block the download.
  let file: File | null = null;
  try {
    file = dataUrlToFile(dataUrl, filename);
  } catch {
    file = null;
  }

  if (file && nav.canShare?.({ files: [file] }) && nav.share) {
    try {
      await nav.share({ files: [file], title });
      return;
    } catch (error) {
      // Dismissing the share sheet is not a failure; fall through to download
      // only for real errors.
      if (error instanceof DOMException && error.name === "AbortError") return;
    }
  }

  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
}
