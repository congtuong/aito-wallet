import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

// W1.2b — motion-craft ESLint plugin. Single rule that bans raw GSAP ease
// strings (`power1`-`power4` / `elastic` / `bounce`, with optional `.in/.out/
// .inOut`) outside lib/motion/. Cubic-bezier tokens from E.* / PRESETS.* are
// the only allowed form (motion-craft §2).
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
      create(context) {
        return {
          Literal(node) {
            if (typeof node.value !== "string") return;
            if (BANNED_EASE.test(node.value)) {
              context.report({ node, messageId: "banned" });
            }
          },
          TemplateElement(node) {
            if (BANNED_EASE.test(node.value.raw)) {
              context.report({ node, messageId: "bannedTpl" });
            }
          },
        };
      },
    },
  },
};

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
  // W1.2b — ban raw GSAP ease strings outside lib/motion/.
  // Use E.* / PRESETS.* from "@/lib/motion/tokens" instead.
  {
    files: ["**/*.{ts,tsx}"],
    ignores: [
      "lib/motion/**",
      // Tests can name banned tokens as fixtures without tripping the rule.
      "**/__tests__/**",
    ],
    plugins: {
      "motion-craft": motionCraftPlugin,
    },
    rules: {
      "motion-craft/no-raw-gsap-ease": "error",
    },
  },
]);

export default eslintConfig;
