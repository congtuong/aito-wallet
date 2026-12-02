import { describe, expect, test } from 'bun:test';

import type { TransferResponse } from '@/components/transactions/types/transfer';
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from '@/components/members/types/settlement';

import { buildFinanceModel } from './portal-finance-model';

const ME = 'member-me';
const THEM = 'member-them';

function transfer(overrides: Partial<TransferResponse>): TransferResponse {
  return {
    id: 'transfer-1',
    tenant_id: 'tenant-1',
    from_member_id: ME,
    to_member_id: THEM,
    amount: 100_000,
    paid_amount: 0,
    remaining_amount: 100_000,
    created_by: ME,
    status: 'pending',
    settlement_method: 'manual',
    created_at: '2026-11-20T00:00:00Z',
    ...overrides,
  };
}

function pair(overrides: Partial<NetDebtPair> = {}): NetDebtPair {
  return {
    from_member_id: ME,
    to_member_id: THEM,
    from_member_name: 'Me',
    to_member_name: 'Them',
    net_amount: 100_000,
    ...overrides,
  };
}

function batch(
  overrides: Partial<SettlementBatchResponse> = {},
): SettlementBatchResponse {
  return {
    id: 'batch-1',
    tenant_id: 'tenant-1',
    from_member_id: ME,
    to_member_id: THEM,
    total_amount: 100_000,
    paid_amount: 0,
    remaining_amount: 100_000,
    transfer_count: 1,
    status: 'pending',
    bank_config_id: null,
    paid_at: null,
    created_by: ME,
    transfer_ids: ['transfer-1'],
    from_member_name: 'Me',
    to_member_name: 'Them',
    ...overrides,
  };
}

describe('buildFinanceModel', () => {
  test('a single owed pair becomes one payable row', () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair()],
      transfers: [transfer({})],
      batches: [],
    });

    expect(model.receive).toEqual([]);
    expect(model.owe).toHaveLength(1);
    expect(model.owe[0]).toMatchObject({
      name: 'Them',
      amount: 100_000,
      remainingAmount: 100_000,
      claimedTransferIds: [],
      batch: null,
    });
  });

  test('top-up credits are not payments between members', () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair()],
      transfers: [
        transfer({}),
        transfer({
          id: 'credit-1',
          from_member_id: null as unknown as string,
          to_member_id: ME,
          status: 'completed',
        }),
      ],
      batches: [],
    });

    const row = model.owe[0];
    expect(row.remainingAmount).toBe(100_000);
    expect(row.paidAmount).toBe(0);
  });

  test('a reported payment marks the row as claimed but keeps the batch', () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair()],
      transfers: [transfer({ status: 'progressing' })],
      batches: [batch()],
    });

    expect(model.owe[0].claimedTransferIds).toEqual(['transfer-1']);
    expect(model.owe[0].batch?.id).toBe('batch-1');
  });

  test('an incoming claim is what the receiver must confirm', () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair({ from_member_id: THEM, to_member_id: ME })],
      transfers: [
        transfer({
          id: 'incoming-1',
          from_member_id: THEM,
          to_member_id: ME,
          status: 'progressing',
        }),
      ],
      batches: [],
    });

    expect(model.owe).toEqual([]);
    expect(model.receive[0].confirmTransferIds).toEqual(['incoming-1']);
    expect(model.receive[0].claimedTransferIds).toEqual([]);
  });

  test('a partial transfer reports confirmed money without touching the net', () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair({ net_amount: 60_000 })],
      transfers: [
        transfer({
          amount: 100_000,
          paid_amount: 40_000,
          remaining_amount: 60_000,
          status: 'partially_paid',
        }),
      ],
      batches: [],
    });

    expect(model.owe[0]).toMatchObject({
      amount: 60_000,
      paidAmount: 40_000,
      remainingAmount: 60_000,
      hasPartial: true,
    });
  });

  test("mixed status separates the reported amount from the outstanding net", () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair({ from_member_id: THEM, to_member_id: ME, net_amount: 100_000 })],
      transfers: [
        transfer({
          id: "pending-1",
          from_member_id: THEM,
          to_member_id: ME,
          amount: 70_000,
          remaining_amount: 70_000,
          status: "pending",
        }),
        transfer({
          id: "reported-1",
          from_member_id: THEM,
          to_member_id: ME,
          amount: 30_000,
          remaining_amount: 30_000,
          status: "progressing",
        }),
      ],
      batches: [],
    });

    expect(model.receive[0]).toMatchObject({
      amount: 100_000,
      claimedAmount: 30_000,
      confirmTransferIds: ["reported-1"],
    });
  });

  test("the row amount is the net, not the gross outgoing transfer", () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair({ net_amount: 20_000 })],
      transfers: [
        transfer({
          id: "out-1",
          amount: 100_000,
          remaining_amount: 100_000,
          status: "pending",
        }),
        transfer({
          id: "in-1",
          from_member_id: THEM,
          to_member_id: ME,
          amount: 80_000,
          remaining_amount: 80_000,
          status: "pending",
        }),
      ],
      batches: [],
    });

    expect(model.owe[0].amount).toBe(20_000);
    expect(model.owe[0].remainingAmount).toBe(100_000);
  });

  test('a batch in the other direction is not reused for this pair direction', () => {
    const model = buildFinanceModel({
      memberId: ME,
      simplified: [pair({ from_member_id: THEM, to_member_id: ME })],
      transfers: [],
      batches: [batch()],
    });

    expect(model.receive[0].batch).toBeNull();
  });
});
