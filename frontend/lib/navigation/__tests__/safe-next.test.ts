import { describe, expect, test } from "bun:test";

import { safeNextPath } from "../safe-next";

const ORIGIN = "https://app.courtpay.test";

describe("safeNextPath", () => {
  test("keeps a same-origin path with its query", () => {
    expect(safeNextPath("/t/abc/dashboard?tab=finance", ORIGIN)).toBe(
      "/t/abc/dashboard?tab=finance",
    );
  });

  test("defaults when there is no target", () => {
    expect(safeNextPath(null, ORIGIN)).toBe("/");
    expect(safeNextPath("", ORIGIN)).toBe("/");
  });

  test("rejects a scheme-relative host", () => {
    expect(safeNextPath("//evil.example", ORIGIN)).toBe("/");
    expect(safeNextPath("//evil.example/t/1", ORIGIN)).toBe("/");
  });

  test("rejects a backslash host (normalised to a slash by URL parsing)", () => {
    // ?next=%2F%5Cevil.example decodes to this and used to be accepted.
    expect(safeNextPath("/\\evil.example", ORIGIN)).toBe("/");
    expect(safeNextPath("/\\/evil.example", ORIGIN)).toBe("/");
    expect(safeNextPath("\\\\evil.example", ORIGIN)).toBe("/");
  });

  test("rejects an absolute external URL", () => {
    expect(safeNextPath("https://evil.example/x", ORIGIN)).toBe("/");
    expect(safeNextPath("http://app.courtpay.test.evil.example", ORIGIN)).toBe("/");
  });

  test("rejects non-http schemes", () => {
    expect(safeNextPath("javascript:alert(1)", ORIGIN)).toBe("/");
    expect(safeNextPath("data:text/html,<script>", ORIGIN)).toBe("/");
  });
});
