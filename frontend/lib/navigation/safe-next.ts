/**
 * Resolve a `?next=` redirect target to a path on this origin.
 *
 * A prefix check is not enough. URL parsing rewrites a backslash to a slash
 * for http(s) URLs, so `/\evil.example` — which passes
 * `startsWith("/") && !startsWith("//")` — normalises to
 * `https://evil.example/` and leaves the app. Anything the browser would treat
 * as a different origin resolves to `"/"`; anything same-origin is reduced to
 * its normalised path so the router never receives an absolute URL.
 */
export function safeNextPath(raw: string | null | undefined, origin: string): string {
  if (!raw) return "/";

  let target: URL;
  try {
    target = new URL(raw, origin);
  } catch {
    return "/";
  }

  if (target.origin !== origin) return "/";

  const path = `${target.pathname}${target.search}${target.hash}`;
  // `//host` would be read as a scheme-relative URL by some consumers.
  return path.startsWith("//") ? "/" : path;
}
