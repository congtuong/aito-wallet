import { describe, expect, test } from "bun:test";
import type { PaginatedData } from "../http";
import { fetchAllPages } from "../pagination";

function page<T>(items: T[], pageNumber: number, pages: number): PaginatedData<T> {
  return {
    items,
    total: pages * items.length,
    page: pageNumber,
    page_size: items.length,
    pages,
  };
}

describe("fetchAllPages", () => {
  test("walks every server page in order", async () => {
    const calls: number[] = [];
    const fetchPage = async (pageNumber: number) => {
      calls.push(pageNumber);
      return page([pageNumber * 10, pageNumber * 10 + 1], pageNumber, 3);
    };

    await expect(fetchAllPages(fetchPage)).resolves.toEqual([10, 11, 20, 21, 30, 31]);
    expect(calls.sort((a, b) => a - b)).toEqual([1, 2, 3]);
  });

  test("stops after the first page when the server reports one", async () => {
    let calls = 0;
    const fetchPage = async (pageNumber: number) => {
      calls += 1;
      return page(["only"], pageNumber, 1);
    };

    await expect(fetchAllPages(fetchPage)).resolves.toEqual(["only"]);
    expect(calls).toBe(1);
  });

  test("honours the page bound", async () => {
    const calls: number[] = [];
    const fetchPage = async (pageNumber: number) => {
      calls.push(pageNumber);
      return page([pageNumber], pageNumber, 5);
    };

    await fetchAllPages(fetchPage, { maxPages: 2 });
    expect(calls.sort((a, b) => a - b)).toEqual([1, 2]);
  });
});
