import { afterEach, describe, expect, it } from "bun:test";

import { subscribeToMediaQuery } from "../media-query-list";

const originalMatchMedia = window.matchMedia;

afterEach(() => {
  window.matchMedia = originalMatchMedia;
});

describe("subscribeToMediaQuery", () => {
  it("uses addListener/removeListener on a legacy MediaQueryList", () => {
    const events: string[] = [];
    window.matchMedia = (() =>
      ({
        matches: true,
        media: "(min-width: 1280px)",
        // Safari < 14 only exposes the deprecated pair.
        addListener: () => events.push("add"),
        removeListener: () => events.push("remove"),
      }) as unknown as MediaQueryList) as typeof window.matchMedia;

    const unsubscribe = subscribeToMediaQuery("(min-width: 1280px)", () => {});
    expect(events).toEqual(["add"]);

    unsubscribe();
    expect(events).toEqual(["add", "remove"]);
  });

  it("uses addEventListener/removeEventListener when available", () => {
    const events: string[] = [];
    window.matchMedia = (() =>
      ({
        matches: false,
        media: "(min-width: 1280px)",
        addEventListener: () => events.push("add"),
        removeEventListener: () => events.push("remove"),
      }) as unknown as MediaQueryList) as typeof window.matchMedia;

    const unsubscribe = subscribeToMediaQuery("(min-width: 1280px)", () => {});
    expect(events).toEqual(["add"]);

    unsubscribe();
    expect(events).toEqual(["add", "remove"]);
  });
});
