/**
 * Update the current URL query string without a Next.js router navigation.
 *
 * In-page UI state (active tab, activity filter, open slide-over) should be
 * shareable and survive refresh without triggering an RSC request and a
 * second render of the page. Next's App Router integrates native
 * `history.replaceState` with `useSearchParams`, so consumers still observe
 * the new query string.
 */
export function replaceQuery(mutate: (params: URLSearchParams) => void): void {
  if (typeof window === "undefined") return;
  const params = new URLSearchParams(window.location.search);
  mutate(params);
  const qs = params.toString();
  const { pathname, hash } = window.location;
  window.history.replaceState(
    null,
    "",
    `${pathname}${qs ? `?${qs}` : ""}${hash}`,
  );
}
