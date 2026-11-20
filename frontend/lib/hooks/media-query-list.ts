/**
 * Subscribe to a media query on both MediaQueryList APIs.
 *
 * Safari before 14 only implements the deprecated
 * `addListener`/`removeListener` pair. Calling `addEventListener` there
 * throws inside `useSyncExternalStore`'s subscriber and takes the component
 * tree down with it, so probe for the modern method first.
 */
export function subscribeToMediaQuery(
  query: string,
  onChange: () => void,
): () => void {
  if (typeof window === "undefined") return () => {};
  const media = window.matchMedia(query);
  if (typeof media.addEventListener === "function") {
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }
  media.addListener(onChange);
  return () => media.removeListener(onChange);
}
