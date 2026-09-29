import {
  describe,
  it,
  expect,
} from "bun:test";
import { render } from "@testing-library/react";

describe("smoke-div", () => {
  it("renders", () => {
    render(<div>hi</div>);
    expect(true).toBe(true);
  });
});
