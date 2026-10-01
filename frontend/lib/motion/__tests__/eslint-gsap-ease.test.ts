// Verifies the W1.2b ESLint rule that bans raw GSAP ease strings outside
// lib/motion/. Uses the Linter API with an inline plugin (flat config style),
// so the test is hermetic and unaffected by project ESLint configuration.

import { describe, expect, it } from "bun:test";
import { Linter } from "eslint";

const BANNED_EASE = /^(power[1-4]|elastic|bounce)(\.(out|in|inOut))?$/;

const motionCraftPlugin = {
  meta: { name: "motion-craft", version: "1.0.0" },
  rules: {
    "no-raw-gsap-ease": {
      meta: {
        type: "problem",
        schema: [],
        messages: {
          banned:
            "Raw GSAP ease string is banned. Import { E, PRESETS } from '@/lib/motion/tokens' and use a cubic-bezier token instead.",
          bannedTpl:
            "Raw GSAP ease string in template literal is banned. Import { E, PRESETS } from '@/lib/motion/tokens' instead.",
        },
      },
      create(context: {
        report: (arg: { node: unknown; messageId: string }) => void;
      }) {
        return {
          Literal(node: { value: unknown }) {
            if (typeof node.value !== "string") return;
            if (BANNED_EASE.test(node.value)) {
              context.report({ node, messageId: "banned" });
            }
          },
          TemplateElement(node: { value: { raw: string } }) {
            if (BANNED_EASE.test(node.value.raw)) {
              context.report({ node, messageId: "bannedTpl" });
            }
          },
        };
      },
    },
  },
};

function lint(snippet: string) {
  const linter = new Linter();
  return linter.verify(snippet, {
    plugins: { "motion-craft": motionCraftPlugin },
    rules: { "motion-craft/no-raw-gsap-ease": "error" },
  });
}

describe("W1.2b — motion-craft/no-raw-gsap-ease rule", () => {
  it("flags power3.out as a string literal", () => {
    const msgs = lint(`const x = { ease: "power3.out" };`);
    expect(msgs.length).toBeGreaterThan(0);
    expect(msgs[0].message).toContain("Raw GSAP ease string");
  });

  it("flags elastic.out (no power prefix)", () => {
    const msgs = lint(`const x = { ease: "elastic.out" };`);
    expect(msgs.length).toBeGreaterThan(0);
    expect(msgs[0].message).toContain("Raw GSAP ease string");
  });

  it("flags bounce.in too", () => {
    const msgs = lint(`const x = { ease: "bounce.in" };`);
    expect(msgs.length).toBeGreaterThan(0);
    expect(msgs[0].message).toContain("Raw GSAP ease string");
  });

  it("flags power2.inOut", () => {
    const msgs = lint(`const x = { ease: "power2.inOut" };`);
    expect(msgs.length).toBeGreaterThan(0);
    expect(msgs[0].message).toContain("Raw GSAP ease string");
  });

  it("flags bare 'elastic' (no direction suffix)", () => {
    const msgs = lint(`const x = { ease: "elastic" };`);
    expect(msgs.length).toBeGreaterThan(0);
    expect(msgs[0].message).toContain("Raw GSAP ease string");
  });

  it("flags template literal variants", () => {
    const msgs = lint("const x = { ease: `power3.out` };");
    expect(msgs.length).toBeGreaterThan(0);
    expect(msgs[0].message).toContain("template literal");
  });

  it("does NOT flag cubic-bezier ease strings", () => {
    const msgs = lint(`const x = { ease: "cubic-bezier(0.25, 1, 0.5, 1)" };`);
    expect(msgs).toHaveLength(0);
  });

  it("does NOT flag unrelated string literals", () => {
    const msgs = lint(
      `const x = { label: "power outage", ease: "cubic-bezier(0.25, 1, 0.5, 1)" };`,
    );
    expect(msgs).toHaveLength(0);
  });

  it("does NOT flag numeric literals", () => {
    const msgs = lint(`const x = { duration: 0.3 };`);
    expect(msgs).toHaveLength(0);
  });
});
