import type { PaginatedData } from './http'

/**
 * How many server pages a walk may read. Lists are capped at 100 rows per
 * page, so 50 pages covers the documented 5k-member ceiling; the bound keeps
 * a runaway list from pinning the tab forever.
 */
export const MAX_ALL_PAGES = 50

/**
 * How many page requests a walk keeps in flight. Firing all remaining pages
 * at once turns one open of the member portal into ~200 concurrent requests
 * on a large tenant; a small window keeps the burst off the API.
 */
const PAGE_CONCURRENCY = 4

/**
 * Read every server page of a list.
 *
 * Callers that need the *whole* collection — pickers, participant filters,
 * caller lookups — cannot use the first page: it silently hides everyone
 * beyond the page size. The first page reports `pages`, so the rest are read
 * in bounded batches and concatenated in page order.
 */
export async function fetchAllPages<T>(
  fetchPage: (page: number) => Promise<PaginatedData<T>>,
  options: { maxPages?: number } = {},
): Promise<T[]> {
  const maxPages = options.maxPages ?? MAX_ALL_PAGES
  const first = await fetchPage(1)
  const remaining = Math.min(first.pages, maxPages) - 1
  if (remaining <= 0) return [...first.items]

  const items: T[] = [...first.items]
  for (let start = 2; start <= remaining + 1; start += PAGE_CONCURRENCY) {
    const batch = Array.from(
      { length: Math.min(PAGE_CONCURRENCY, remaining + 2 - start) },
      (_, index) => fetchPage(start + index),
    )
    const pages = await Promise.all(batch)
    for (const page of pages) items.push(...page.items)
  }
  return items
}
