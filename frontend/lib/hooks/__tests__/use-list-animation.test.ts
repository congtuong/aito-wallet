import { describe, expect, test } from "bun:test";

/**
 * Test the animation decision logic extracted from the hook.
 * The hook uses isFirstRender ref to skip mount animation,
 * then animates on subsequent items changes.
 */
function createAnimationTracker() {
  let isFirstRender = true;
  let animationCount = 0;
  let lastAnimatedChildren: unknown = null;
  let contextReverted = false;

  function onItemsChange(children: unknown[] | null) {
    if (!children) return;

    if (isFirstRender) {
      isFirstRender = false;
      return; // skip mount animation
    }

    animationCount++;
    lastAnimatedChildren = children;
  }

  function unmount() {
    contextReverted = true;
  }

  return {
    onItemsChange,
    unmount,
    get animationCount() { return animationCount; },
    get lastAnimatedChildren() { return lastAnimatedChildren; },
    get contextReverted() { return contextReverted; },
  };
}

describe("useListAnimation logic", () => {
  test("does not animate on initial mount", () => {
    const tracker = createAnimationTracker();
    tracker.onItemsChange(["a", "b"]);
    expect(tracker.animationCount).toBe(0);
  });

  test("animates when items change after mount", () => {
    const tracker = createAnimationTracker();
    tracker.onItemsChange(["a"]); // mount (skipped)
    tracker.onItemsChange(["b"]); // change (animated)
    expect(tracker.animationCount).toBe(1);
    expect(tracker.lastAnimatedChildren).toEqual(["b"]);
  });

  test("does not animate null children", () => {
    const tracker = createAnimationTracker();
    tracker.onItemsChange(["a"]); // mount
    tracker.onItemsChange(null); // null ref
    expect(tracker.animationCount).toBe(0);
  });

  test("animates multiple times on successive changes", () => {
    const tracker = createAnimationTracker();
    tracker.onItemsChange(["a"]); // mount
    tracker.onItemsChange(["b"]); // 1st change
    tracker.onItemsChange(["c"]); // 2nd change
    tracker.onItemsChange(["d"]); // 3rd change
    expect(tracker.animationCount).toBe(3);
  });

  test("cleanup reverts context on unmount", () => {
    const tracker = createAnimationTracker();
    tracker.onItemsChange(["a"]);
    expect(tracker.contextReverted).toBe(false);
    tracker.unmount();
    expect(tracker.contextReverted).toBe(true);
  });
});
