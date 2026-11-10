import { describe, expect, it } from "bun:test";

import { paginate } from "./portal-pager";

describe("paginate", () => {
  it("slices the requested page and reports the page count", () => {
    const items = [1, 2, 3, 4, 5, 6, 7];
    const view = paginate(items, 2, 3);
    expect(view.items).toEqual([4, 5, 6]);
    expect(view.page).toBe(2);
    expect(view.pages).toBe(3);
  });

  it("clamps an out-of-range page to the last page", () => {
    const view = paginate([1, 2, 3], 9, 2);
    expect(view.page).toBe(2);
    expect(view.items).toEqual([3]);
  });

  it("always exposes at least one page", () => {
    const view = paginate([], 1, 10);
    expect(view.items).toEqual([]);
    expect(view.pages).toBe(1);
    expect(view.page).toBe(1);
  });
});
