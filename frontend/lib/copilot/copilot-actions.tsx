'use client'

import React from 'react'
import { CheckCircle2, Send, XCircle } from 'lucide-react'
import { CreateExpenseRenderer } from '@/components/copilot/CreateExpenseRenderer'
import { BankTransferQrRenderer, unwrapToolResult } from '@/components/copilot/BankTransferQrRenderer'
import { ListExpensesRenderer } from '@/components/copilot/ListExpensesRenderer'
import { SettlementQrRenderer } from '@/components/copilot/SettlementQrRenderer'
import { ReportRenderer } from '@/components/copilot/ReportRenderer'
import { BaseToolRenderer } from '@/components/copilot/BaseToolRenderer'

/**
 * Interface for Copilot actions handled in the frontend.
 * This registry allows for easy addition of new tool renderers and callbacks.
 */
export interface CentralizedCopilotAction {
  name: string
  description: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  parameters?: any[]
  available?: 'remote' | 'disabled'
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  render: (props: any) => React.JSX.Element
}

export const COPILOT_ACTIONS: CentralizedCopilotAction[] = [
  {
    name: 'create_expense',
    description: "Create a new shared expense",
    available: 'remote',
    render: (props) => <CreateExpenseRenderer {...props} />,
  },
  {
    name: 'create_multi_line_expense',
    description: "Create a multi-line expense (e.g. court fees + shuttlecocks)",
    available: 'remote',
    render: (props) => <CreateExpenseRenderer {...props} />, // Reusing CreateExpenseRenderer
  },
  {
    name: 'list_expenses',
    description: "List all expenses",
    available: 'remote',
    render: (props) => <ListExpensesRenderer {...props} />,
  },
  {
    name: 'get_summary',
    description: "View overview report",
    available: 'remote',
    parameters: [],
    render: (props) => <ReportRenderer title="Overview Report" {...props} />,
  },
  {
    name: 'get_pairwise_debts',
    description: "View pairwise net debt report",
    available: 'remote',
    parameters: [],
    render: (props) => <ReportRenderer title="Debt Report" {...props} />,
  },
  {
    name: 'get_monthly_report',
    description: "View monthly report",
    available: 'remote',
    parameters: [],
    render: (props) => <ReportRenderer title="Monthly Report" {...props} />,
  },
  {
    name: 'list_members',
    description: "List members and their balances",
    available: 'remote',
    parameters: [],
    render: (props) => <ReportRenderer title="Member List" {...props} />,
  },
  {
    name: 'close_expense',
    description: "Settle an expense to update balances",
    available: 'remote',
    parameters: [
      {
        name: 'cash_out_id',
        type: 'string',
        description: 'The ID of the cash out to settle',
        required: true,
      },
    ],
    render: (props) => {
      const unwrapped = unwrapToolResult(props.result)
      const isSuccess = unwrapped && typeof unwrapped === 'object' && 'success' in unwrapped && (unwrapped as { success: boolean }).success
      const message = unwrapped && typeof unwrapped === 'object' && 'message' in unwrapped
        ? (unwrapped as { message: string }).message
        : typeof props.result === 'string' ? props.result : JSON.stringify(props.result)
      return (
        <BaseToolRenderer
          status={props.status}
          title={props.status === 'executing' ? 'Settling expense...' : isSuccess ? 'Expense Settled' : 'Settle Expense'}
        >
          <div className="text-xs p-2 bg-muted rounded my-1 italic">
            {props.status === 'executing' ? 'Settling expense...' : message}
          </div>
        </BaseToolRenderer>
      )
    },
  },
  {
    name: 'settle_all_debts',
    description: 'Settle all debts to one creditor in one batch with a single QR',
    available: 'remote',
    parameters: [
      {
        name: 'to_member_identifier',
        type: 'string',
        description: 'Name or UUID of the creditor',
        required: true,
      },
    ],
    render: (props) => <SettlementQrRenderer {...props} />,
  },
  {
    name: 'settle_all_debts_from_debtor',
    description: 'Settle all debts a debtor owes you in one batch with a single QR',
    available: 'remote',
    parameters: [
      {
        name: 'from_member_identifier',
        type: 'string',
        description: 'Name or UUID of the debtor',
        required: true,
      },
    ],
    render: (props) => <SettlementQrRenderer {...props} />,
  },
  {
    name: 'bulk_create_net_settlements',
    description: 'Create settlement batches and QRs for all net debts',
    available: 'remote',
    parameters: [
      {
        name: 'scope',
        type: 'string',
        description: "Scope: 'self' or 'tenant'",
        required: true,
      },
    ],
    render: (props) => <SettlementQrRenderer {...props} />,
  },
  {
    name: 'generate_bank_transfer_qr',
    description: 'Generate a Bank QR for one specific pending transfer',
    available: 'remote',
    parameters: [
      {
        name: 'transfer_id',
        type: 'string',
        description: 'The ID of the transfer',
        required: true,
      },
    ],
    render: (props) => <BankTransferQrRenderer {...props} />,
  },
  {
    name: 'request_payment_review',
    description: 'Ask the receiver to review a payment',
    available: 'remote',
    parameters: [
      {
        name: 'payment_id',
        type: 'string',
        description: 'The ID of the payment to review',
        required: true,
      },
    ],
    render: (props) => {
      const unwrapped = unwrapToolResult(props.result)
      const message = unwrapped && typeof unwrapped === 'object' && 'message' in unwrapped
        ? (unwrapped as { message: string }).message
        : typeof props.result === 'string' ? props.result : JSON.stringify(props.result)
      const isSuccess = unwrapped && typeof unwrapped === 'object' && 'success' in unwrapped && (unwrapped as { success: boolean }).success
      return (
        <BaseToolRenderer status={props.status} title="Payment Review" icon={Send}>
          <div className="text-xs p-2 bg-muted rounded my-1 italic">
            {props.status === 'executing' ? 'Requesting review...' : message}
          </div>
        </BaseToolRenderer>
      )
    },
  },
  {
    name: 'approve_payment_review',
    description: 'Approve a payment review',
    available: 'remote',
    parameters: [
      {
        name: 'payment_id',
        type: 'string',
        description: 'The ID of the payment to approve',
        required: true,
      },
    ],
    render: (props) => {
      const unwrapped = unwrapToolResult(props.result)
      const message = unwrapped && typeof unwrapped === 'object' && 'message' in unwrapped
        ? (unwrapped as { message: string }).message
        : typeof props.result === 'string' ? props.result : JSON.stringify(props.result)
      return (
        <BaseToolRenderer status={props.status} title="Approve Payment" icon={CheckCircle2}>
          <div className="text-xs p-2 bg-muted rounded my-1 italic">
            {props.status === 'executing' ? 'Approving payment...' : message}
          </div>
        </BaseToolRenderer>
      )
    },
  },
  {
    name: 'reject_payment_review',
    description: 'Reject a payment review',
    available: 'remote',
    parameters: [
      {
        name: 'payment_id',
        type: 'string',
        description: 'The ID of the payment to reject',
        required: true,
      },
    ],
    render: (props) => {
      const unwrapped = unwrapToolResult(props.result)
      const message = unwrapped && typeof unwrapped === 'object' && 'message' in unwrapped
        ? (unwrapped as { message: string }).message
        : typeof props.result === 'string' ? props.result : JSON.stringify(props.result)
      return (
        <BaseToolRenderer status={props.status} title="Reject Payment" icon={XCircle}>
          <div className="text-xs p-2 bg-muted rounded my-1 italic">
            {props.status === 'executing' ? 'Rejecting payment...' : message}
          </div>
        </BaseToolRenderer>
      )
    },
  },
]
