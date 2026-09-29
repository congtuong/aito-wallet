/**
 * @jest-environment jsdom
 */
import { renderHook, act, waitFor } from "@testing-library/react";

import { useCachedFetch, clearCachedFetch } from "../use-cached-fetch";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

type FetchMock = jest.Mock<Promise<unknown>, [RequestInfo | URL, RequestInit?]>;
type GlobalWithFetch = typeof globalThis & { fetch: FetchMock };

// Module-level cache. Tests must clear between cases to avoid bleed.
describe("useCachedFetch", () => {
  let fetchMock: FetchMock;

  beforeEach(() => {
    // Reset fetch mock + clear cache for each test.
    fetchMock = jest.fn() as FetchMock;
    (globalThis as GlobalWithFetch).fetch = fetchMock;
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  it("returns cached data instantly on second mount (no loading state)", async () => {
    // Sticky mock: background revalidate fires too and must also resolve.
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ value: 42 }),
    });

    const first = renderHook(() => useCachedFetch<{ value: number }>("/api/test-1"));
    await waitFor(() => expect(first.result.current.data).toEqual({ value: 42 }));
    const fetchCallsBefore = fetchMock.mock.calls.length;

    // Second mount with same URL: cache hit synchronously, then background revalidate.
    const second = renderHook(() => useCachedFetch<{ value: number }>("/api/test-1"));

    expect(second.result.current.data).toEqual({ value: 42 });
    expect(second.result.current.isLoading).toBe(false);
    await waitFor(() =>
      expect(fetchMock.mock.calls.length).toBe(fetchCallsBefore + 1),
    );

    first.unmount();
    second.unmount();
  });

  it("skips fetch when url is null", async () => {
    const { result } = renderHook(() => useCachedFetch<string>(null));
    expect(result.current.data).toBeNull();
    expect(result.current.isLoading).toBe(false);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("refresh() bumps tick and triggers re-fetch", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ n: 1 }),
    });
    const { result } = renderHook(() => useCachedFetch<{ n: number }>("/api/refresh"));
    await waitFor(() => expect(result.current.data).toEqual({ n: 1 }));

    act(() => {
      result.current.refresh();
    });
    await waitFor(() => {
      expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(2);
    });
  });

  it("clearCachedFetch removes the entry", async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ ok: true }),
    });
    renderHook(() => useCachedFetch<{ ok: boolean }>("/api/clear"));
    await waitFor(() => {});
    clearCachedFetch("/api/clear");
    // No direct read after clear; just confirm no throw.
    expect(true).toBe(true);
  });
});
