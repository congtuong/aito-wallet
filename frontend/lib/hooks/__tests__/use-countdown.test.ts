import { afterAll, beforeAll, describe, expect, it } from "bun:test";
import { renderHook } from "@testing-library/react";

import { useCountdown } from "@/components/share/hooks/use-countdown";

const NOW = 1_700_000_000_000;
let originalDateNow: () => number;

describe("useCountdown", () => {
  beforeAll(() => {
    originalDateNow = Date.now;
    Date.now = () => NOW;
  });
  afterAll(() => {
    Date.now = originalDateNow;
  });

  it("returns zero seconds when deadline is null", () => {
    const { result } = renderHook(() => useCountdown(null));
    expect(result.current.seconds).toBe(0);
    expect(result.current.expired).toBe(false);
  });

  it("returns positive seconds when deadline is in the future", () => {
    const { result } = renderHook(() => useCountdown(NOW + 30_000));
    expect(result.current.seconds).toBeGreaterThan(0);
    expect(result.current.expired).toBe(false);
  });

  it("marks expired when the deadline is in the past", () => {
    const { result } = renderHook(() => useCountdown(NOW - 1000));
    expect(result.current.seconds).toBe(0);
    expect(result.current.expired).toBe(true);
  });
});
