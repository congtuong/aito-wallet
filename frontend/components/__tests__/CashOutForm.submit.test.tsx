import { describe, expect, mock, test } from "bun:test";
import { act, fireEvent, render } from "@testing-library/react";

mock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: "vi", t: (key: string) => key }),
}));

mock.module("@/components/MemberSelector", () => ({
  MemberSelector: ({ label }: { label?: string }) => (
    <button type="button">{label}</button>
  ),
}));

// The component must be imported after mock.module registers the locale and
// member-selector stubs; a static import would bind the real modules first.
const { CashOutForm } = await import("@/components/CashOutForm");

// JSDOM does not implement scrollIntoView; the invalid path focuses the
// payer field and scrolls it into view.
Element.prototype.scrollIntoView = () => {};

const member = {
  id: "m1",
  tenant_id: "t1",
  user_id: "u1",
  name: "Alice",
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
};

const validPrefill = {
  paid_by: "m1",
  line_items: [
    {
      description: "Court",
      quantity: 1,
      unit_price: 100000,
      discount_amount: 0,
      split_type: "equal" as const,
      participant_ids: ["m1"],
    },
  ],
};

async function submitInnerForm(container: HTMLElement) {
  const forms = container.querySelectorAll("form");
  expect(forms.length).toBe(2);
  await act(async () => {
    fireEvent.submit(forms[1]);
  });
}

describe("CashOutForm submit isolation", () => {
  test("does not bubble an invalid submit to an ancestor form", async () => {
    const outer = mock(() => {});
    const onSubmit = mock(async () => {});
    const { container } = render(
      <form onSubmit={outer}>
        <CashOutForm
          tenantId="t1"
          members={[member]}
          onSubmit={onSubmit}
          onCancel={() => {}}
          submitLabel="Save"
        />
      </form>,
    );

    await submitInnerForm(container);
    expect(onSubmit).not.toHaveBeenCalled();
    expect(outer).not.toHaveBeenCalled();
  });

  test("does not bubble a successful save to an ancestor form", async () => {
    const outer = mock(() => {});
    const onSubmit = mock(async () => {});
    const { container } = render(
      <form onSubmit={outer}>
        <CashOutForm
          tenantId="t1"
          members={[member]}
          prefill={validPrefill}
          onSubmit={onSubmit}
          onCancel={() => {}}
          submitLabel="Save"
        />
      </form>,
    );

    await submitInnerForm(container);
    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(outer).not.toHaveBeenCalled();
  });
});
