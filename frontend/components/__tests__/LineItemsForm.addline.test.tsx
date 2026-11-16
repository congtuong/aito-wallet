import { describe, expect, mock, test } from "bun:test";
import { fireEvent, render } from "@testing-library/react";

mock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: "vi", t: (key: string) => key }),
}));

// mock.module must register the locale stub before the component binds it; a
// static import would load the real module first (see CashOutForm.submit.test).
const { LineItemsForm } = await import("@/components/LineItemsForm");
const { createEmptyLineItem } = await import(
  "@/components/cash-out/helpers/cash-out-helpers"
);

const member = (id: string, name: string) => ({
  id,
  tenant_id: "t1",
  user_id: null,
  name,
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
});

describe("LineItemsForm add line", () => {
  test("a new line starts with no participants selected", () => {
    const members = [member("m1", "Alice"), member("m2", "Bob")];
    const onChange = mock(() => {});
    const { getByText } = render(
      <LineItemsForm
        items={[createEmptyLineItem(["m1"])]}
        members={members}
        onChange={onChange}
      />,
    );

    fireEvent.click(getByText("cashOut.form.lineItems.addLine"));

    expect(onChange).toHaveBeenCalledTimes(1);
    const next = (onChange.mock.calls[0] as unknown[])[0] as Array<{
      participant_ids: string[];
    }>;
    expect(next).toHaveLength(2);
    expect(next[1].participant_ids).toEqual([]);
  });
});
