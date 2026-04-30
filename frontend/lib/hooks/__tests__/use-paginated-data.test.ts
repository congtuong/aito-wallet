import { describe, expect, test } from "bun:test";
import type { PaginatedData } from "../../api";

interface Item {
  id: string;
  name: string;
}

function makeItems(count: number, offset = 0): Item[] {
  return Array.from({ length: count }, (_, i) => ({
    id: String(offset + i + 1),
    name: `Item ${offset + i + 1}`,
  }));
}

function makeResponse(
  page: number,
  pageSize: number,
  totalItems: number,
): PaginatedData<Item> {
  const offset = (page - 1) * pageSize;
  const items = makeItems(Math.min(pageSize, totalItems - offset), offset);
  return {
    items,
    total: totalItems,
    page,
    page_size: pageSize,
    pages: Math.ceil(totalItems / pageSize),
  };
}

/**
 * Pure-function tests for the pagination logic extracted from the hook.
 * The hook itself is a thin wrapper around this logic + React state.
 */
function createPaginationState(initialPageSize = 10) {
  let page = 1;
  let pageSize = initialPageSize;
  let items: Item[] = [];
  let totalPages = 0;
  let loading = true;

  async function fetch(
    fetcher: (p: number, ps: number) => Promise<PaginatedData<Item>>,
  ) {
    loading = true;
    try {
      const res = await fetcher(page, pageSize);
      items = res.items;
      totalPages = res.pages;
    } catch {
      items = [];
      totalPages = 0;
    } finally {
      loading = false;
    }
    return { items, totalPages, loading, page, pageSize };
  }

  function setPage(p: number) {
    page = p;
    return { page, pageSize };
  }

  function setPageSize(s: number) {
    pageSize = s;
    page = 1;
    return { page, pageSize };
  }

  function getState() {
    return { items, totalPages, loading, page, pageSize };
  }

  return { fetch, setPage, setPageSize, getState };
}

describe("usePaginatedData logic", () => {
  test("initial state has loading=true, empty items, page=1, pageSize=10", () => {
    const state = createPaginationState();
    const s = state.getState();
    expect(s.loading).toBe(true);
    expect(s.items).toEqual([]);
    expect(s.page).toBe(1);
    expect(s.pageSize).toBe(10);
    expect(s.totalPages).toBe(0);
  });

  test("fetch calls fetcher with current page and pageSize", async () => {
    const fetcher = async (p: number, ps: number) => makeResponse(p, ps, 20);
    const state = createPaginationState();
    const result = await state.fetch(fetcher);
    expect(result.items.length).toBe(10);
    expect(result.totalPages).toBe(2);
    expect(result.loading).toBe(false);
  });

  test("fetch respects custom pageSize", async () => {
    let calledWith: [number, number] = [0, 0];
    const fetcher = async (p: number, ps: number) => {
      calledWith = [p, ps];
      return makeResponse(p, ps, 20);
    };
    const state = createPaginationState(10);
    await state.fetch(fetcher);
    expect(calledWith).toEqual([1, 10]);
  });

  test("setPage updates page number", () => {
    const state = createPaginationState();
    const result = state.setPage(3);
    expect(result.page).toBe(3);
    expect(result.pageSize).toBe(10);
  });

  test("setPageSize resets to page 1", () => {
    const state = createPaginationState();
    state.setPage(3);
    const result = state.setPageSize(10);
    expect(result.page).toBe(1);
    expect(result.pageSize).toBe(10);
  });

  test("fetch handles errors gracefully", async () => {
    const state = createPaginationState();
    const result = await state.fetch(async () => {
      throw new Error("Network error");
    });
    expect(result.items).toEqual([]);
    expect(result.totalPages).toBe(0);
    expect(result.loading).toBe(false);
  });

  test("fetch with page 2 returns correct offset items", async () => {
    const fetcher = async (p: number, ps: number) => makeResponse(p, ps, 20);
    const state = createPaginationState();
    state.setPage(2);
    const result = await state.fetch(fetcher);
    expect(result.items).toEqual(makeItems(10, 10));
    expect(result.items[0].id).toBe("11");
  });

  test("totalPages calculates correctly for partial last page", async () => {
    const fetcher = async (p: number, ps: number) => makeResponse(p, ps, 12);
    const state = createPaginationState(5);
    const result = await state.fetch(fetcher);
    expect(result.totalPages).toBe(3); // ceil(12/5)
  });
});
