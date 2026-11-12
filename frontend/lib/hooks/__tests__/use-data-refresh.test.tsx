import { describe, expect, jest, test } from "bun:test";
import { act, renderHook } from "@testing-library/react";

import { emitDataRefresh, useDataRefresh } from "../use-data-refresh";

describe("useDataRefresh", () => {
  test("runs the callback when a shell write announces a data change", () => {
    const onRefresh = jest.fn();
    renderHook(() => useDataRefresh(onRefresh));

    act(() => emitDataRefresh());

    expect(onRefresh).toHaveBeenCalledTimes(1);
  });
});
