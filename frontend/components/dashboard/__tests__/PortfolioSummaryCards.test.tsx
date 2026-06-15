import { describe, test, expect, beforeEach, jest } from 'bun:test';
import { render, screen } from '@testing-library/react';
import { PortfolioSummaryCards } from '../PortfolioSummaryCards';
import type { MemberResponse, ReportSummary } from '@/lib/types';

const mockFormatVnd = jest.fn((val: number) => {
  if (val === 0) return '0 ₫';
  return new Intl.NumberFormat('vi-VN').format(val) + ' ₫';
});

jest.mock('@/lib/api', () => ({
  formatVnd: (...args: number[]) => mockFormatVnd(...args),
}));

jest.mock('gsap', () => ({
  __esModule: true,
  default: {
    from: jest.fn(),
    fromTo: jest.fn(),
    context: jest.fn(() => ({ revert: jest.fn() })),
  },
}));

jest.mock('@/lib/locale-context', () => ({
  useLocale: () => ({
    t: (key: string, params?: Record<string, unknown>) => {
      const dict: Record<string, string> = {
        'dashboard.portfolio.totalDebt': 'Total Debt',
        'dashboard.portfolio.totalReceivable': 'Total Receivable',
        'dashboard.portfolio.netPosition': 'Net Position',
        'dashboard.portfolio.debtors': `${params?.count ?? 0} debtors`,
        'dashboard.portfolio.creditors': `${params?.count ?? 0} creditors`,
      };
      return dict[key] || key;
    },
    locale: 'en',
  }),
}));

const makeMember = (overrides: Partial<MemberResponse> = {}): MemberResponse => {
  const balance = overrides.balance ?? 0;
  const remainingDebt = overrides.remaining_debt ?? (balance < 0 ? Math.abs(balance) : 0);
  const credit = overrides.credit ?? (balance > 0 ? balance : 0);
  return {
    id: `member-${Math.random().toString(36).slice(2, 8)}`,
    tenant_id: 'tenant-1',
    name: 'Test Member',
    balance: 0,
    remaining_debt: remainingDebt,
    credit: credit,
    role: 'member',
    joined_at: '2026-01-01T00:00:00Z',
    has_pin: false,
    ...overrides,
  };
};

const baseReportSummary: ReportSummary = {
  total_payments: 500000,
  total_cash_outs: 300000,
  total_transfers: 150000,
  by_category: [],
};

describe('PortfolioSummaryCards', () => {
  beforeEach(() => {
    mockFormatVnd.mockClear();
  });

  test('renders all 3 card titles', () => {
    render(
      <PortfolioSummaryCards
        members={[]}
        reportSummary={baseReportSummary}
      />,
    );
    expect(screen.getByText('Total Debt')).toBeTruthy();
    expect(screen.getByText('Total Receivable')).toBeTruthy();
    expect(screen.getByText('Net Position')).toBeTruthy();
  });

  test('computes total debt from negative-balance members', () => {
    const members = [
      makeMember({ name: 'Alice', balance: -100000 }),
      makeMember({ name: 'Bob', balance: -50000 }),
      makeMember({ name: 'Charlie', balance: 200000 }),
    ];
    render(
      <PortfolioSummaryCards
        members={members}
        reportSummary={baseReportSummary}
      />,
    );
    // Total debt = 100000 + 50000 = 150000
    expect(mockFormatVnd).toHaveBeenCalledWith(150000);
  });

  test('computes total receivable from positive-balance members', () => {
    const members = [
      makeMember({ name: 'Alice', balance: -100000 }),
      makeMember({ name: 'Bob', balance: 200000 }),
      makeMember({ name: 'Charlie', balance: 300000 }),
    ];
    render(
      <PortfolioSummaryCards
        members={members}
        reportSummary={baseReportSummary}
      />,
    );
    // Total receivable = 200000 + 300000 = 500000
    expect(mockFormatVnd).toHaveBeenCalledWith(500000);
  });

  test('computes net position as receivable minus debt', () => {
    const members = [
      makeMember({ name: 'Alice', balance: -100000 }),
      makeMember({ name: 'Bob', balance: 200000 }),
    ];
    render(
      <PortfolioSummaryCards
        members={members}
        reportSummary={baseReportSummary}
      />,
    );
    // Net = 200000 - 100000 = 100000
    expect(mockFormatVnd).toHaveBeenCalledWith(100000);
  });

  test('shows zero values when members array is empty', () => {
    render(
      <PortfolioSummaryCards
        members={[]}
        reportSummary={baseReportSummary}
      />,
    );
    // Debt = 0, Receivable = 0, Net = 0
    expect(mockFormatVnd).toHaveBeenCalledWith(0);
  });

  test('shows zero values when reportSummary is null', () => {
    const members = [
      makeMember({ balance: -50000 }),
      makeMember({ balance: 100000 }),
    ];
    render(
      <PortfolioSummaryCards
        members={members}
        reportSummary={null}
      />,
    );
    // Net from members = 100000 - 50000 = 50000
    expect(mockFormatVnd).toHaveBeenCalledWith(50000);
  });

  test('shows debtor and creditor counts', () => {
    const members = [
      makeMember({ name: 'Alice', balance: -100000 }),
      makeMember({ name: 'Bob', balance: -50000 }),
      makeMember({ name: 'Charlie', balance: 200000 }),
    ];
    render(
      <PortfolioSummaryCards
        members={members}
        reportSummary={baseReportSummary}
      />,
    );
    expect(screen.getByText('2 debtors')).toBeTruthy();
    expect(screen.getByText('1 creditors')).toBeTruthy();
  });
});
