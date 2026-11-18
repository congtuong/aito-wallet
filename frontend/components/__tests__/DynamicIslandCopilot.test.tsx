import { describe, expect, it, jest } from "bun:test";
import { render } from "@testing-library/react";

// A phone is outside the island's md–xl window; the component must return
// before calling the CopilotKit hook.
jest.mock("@/lib/hooks/use-media-query", () => ({
  useMediaQuery: () => false,
}));

jest.mock("@copilotkit/react-core", () => ({
  useCopilotChat: () => {
    throw new Error("useCopilotChat must not run outside the island breakpoint");
  },
}));

import { DynamicIslandCopilot } from "../DynamicIslandCopilot";

describe("DynamicIslandCopilot", () => {
  it("renders nothing on a phone without touching CopilotKit", () => {
    const { container } = render(<DynamicIslandCopilot tenantId="t1" />);
    expect(container.textContent).toBe("");
  });
});
