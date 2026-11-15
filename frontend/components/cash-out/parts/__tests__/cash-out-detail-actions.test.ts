/**
 * Post-action publications must respect the sheet's current cash-out.
 *
 * The initial load was cancelled on id change, but the actions and the
 * post-save refresh still wrote through raw setters after awaiting: a slow
 * approve/close/reload for expense A repainted the sheet with A while the user
 * had already opened B.
 */
import { describe, expect, test, jest } from "bun:test";

const deferred = <T,>() => {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
};

const api = {
  get: jest.fn(),
  approve: jest.fn(),
  reject: jest.fn(),
  close: jest.fn(),
  cancel: jest.fn(),
  transferOwnership: jest.fn(),
  update: jest.fn(),
  delete: jest.fn(),
  resendNotifications: jest.fn(),
};
jest.mock("@/lib/api", () => ({
  cashOutApi: api,
  transferApi: { list: jest.fn(async () => ({ items: [], pages: 1 })) },
  noteApi: { list: jest.fn(async () => ({ items: [], total: 0 })) },
  paymentApi: { approvePayment: jest.fn(), rejectPayment: jest.fn() },
}));
jest.mock("sonner", () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

import type { CashOutDetailActionDeps } from "../cash-out-detail-actions";
import {
  approveCashOutAction,
  reloadCashOutDetail,
  resendCashOutNotificationsAction,
} from "../cash-out-detail-actions";

const cashOutA = {
  id: "cashout-a",
  tenant_id: "tenant-1",
  created_by: "m1",
  paid_by: "m1",
  title: "A",
  category: "booking",
  total_amount: 100_000,
  discount_amount: 0,
  status: "pending_approval" as const,
  line_items: [],
  approvals: [],
  approvals_required: 2,
  approvals_count: 0,
  rejections_count: 0,
  created_at: "2026-11-10T09:00:00Z",
  closed_at: null,
};

function makeDeps(overrides: Partial<CashOutDetailActionDeps> = {}) {
  const deps = {
    tenantId: "tenant-1",
    cashOut: cashOutA,
    currentTenantMember: { id: "m1", name: "M", role: "admin" },
    transfers: [],
    notes: [],
    newOwnerId: "",
    newNoteContent: "",
    newNoteAttachmentUrl: "",
    t: (key: string) => key,
    onChanged: jest.fn(),
    onClose: jest.fn(),
    isStale: jest.fn(() => false),
    setCashOut: jest.fn(),
    setTransfers: jest.fn(),
    setNotes: jest.fn(),
    setIsActionLoading: jest.fn(),
    setIsSubmittingNote: jest.fn(),
    setIsTransferring: jest.fn(),
    setIsTransferDialogOpen: jest.fn(),
    setNewOwnerId: jest.fn(),
    setNewNoteContent: jest.fn(),
    setNewNoteAttachmentUrl: jest.fn(),
    ...overrides,
  } as unknown as CashOutDetailActionDeps;
  return deps;
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

describe("cash-out detail actions", () => {
  test("a reload that resolves after switching sheets publishes nothing", async () => {
    const pending = deferred<typeof cashOutA>();
    api.get.mockImplementationOnce(() => pending.promise);

    let stale = false;
    const deps = makeDeps({ isStale: () => stale });

    reloadCashOutDetail(deps, cashOutA.id);
    stale = true; // the user opened another cash-out meanwhile
    pending.resolve(cashOutA);
    await flush();

    expect(deps.setCashOut).not.toHaveBeenCalled();
    expect(deps.setTransfers).not.toHaveBeenCalled();
    expect(deps.setNotes).not.toHaveBeenCalled();
  });

  test("a reload for the cash-out still on screen publishes", async () => {
    const pending = deferred<typeof cashOutA>();
    api.get.mockImplementationOnce(() => pending.promise);

    const deps = makeDeps();
    reloadCashOutDetail(deps, cashOutA.id);
    pending.resolve(cashOutA);
    await flush();

    expect(deps.setCashOut).toHaveBeenCalledWith(cashOutA);
  });

  test("a debtor cannot resend the payer's notifications", async () => {
    const deps = makeDeps({
      cashOut: {
        ...cashOutA,
        status: "closed" as const,
        created_by: "payer",
        paid_by: "payer",
      },
      currentTenantMember: { id: "debtor", name: "D", role: "member" },
    });

    await resendCashOutNotificationsAction(deps);

    expect(api.resendNotifications).not.toHaveBeenCalled();
  });

  test("the payer can resend closed-invoice notifications", async () => {
    window.confirm = jest.fn(() => true);
    const deps = makeDeps({
      cashOut: {
        ...cashOutA,
        status: "closed" as const,
        created_by: "payer",
        paid_by: "payer",
      },
      currentTenantMember: { id: "payer", name: "P", role: "member" },
    });

    await resendCashOutNotificationsAction(deps);

    expect(api.resendNotifications).toHaveBeenCalledWith("tenant-1", "cashout-a");
  });

  test("an approve that resolves after switching sheets does not repaint", async () => {
    const pending = deferred<typeof cashOutA>();
    api.approve.mockImplementationOnce(() => pending.promise);

    let stale = false;
    const deps = makeDeps({ isStale: () => stale });

    const action = approveCashOutAction(deps);
    stale = true;
    pending.resolve(cashOutA);
    await action;

    expect(deps.setCashOut).not.toHaveBeenCalled();
    // The list still refreshes: only the detail publication is dropped.
    expect(deps.onChanged).toHaveBeenCalled();
  });
});
