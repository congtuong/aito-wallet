import { describe, expect, test } from "bun:test";
import { contributionAmounts, contributionArrival, receivedAt, showcaseCopy } from "./showcase-copy";

describe("wallet contribution states", () => {
  test("each contribution is counted only after arrival, including reverse scrolling", () => {
    expect(receivedAt(0)).toBe(0);
    let total = 0;
    contributionArrival.forEach((arrival, i) => {
      expect(receivedAt(arrival - 0.00001)).toBe(total);
      total += contributionAmounts[i];
      expect(receivedAt(arrival)).toBe(total);
    });
    expect(receivedAt(1)).toBe(1620000);
    expect(receivedAt(0.6)).toBe(1560000);
    expect(receivedAt(0.4)).toBe(1200000);
    expect(receivedAt(0.1)).toBe(0);
  });
  test("both languages cover every scene and contribution", () => {
    expect(Object.keys(showcaseCopy.en).sort()).toEqual(Object.keys(showcaseCopy.vi).sort());
    for (const copy of Object.values(showcaseCopy)) {
      expect(copy.names.length).toBe(contributionAmounts.length);
      expect(copy.contributions.length).toBe(contributionAmounts.length);
      expect(copy.features.length).toBe(4);
      expect(copy.steps.length).toBe(3);
    }
  });
});
