'use client'

import React from 'react'
import { CreateExpenseRenderer } from '@/components/copilot/CreateExpenseRenderer'
import { BankTransferQrRenderer } from '@/components/copilot/BankTransferQrRenderer'
import { ListExpensesRenderer } from '@/components/copilot/ListExpensesRenderer'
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
    name: 'get_debts',
    description: "View simplified debt report",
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
    render: (props) => (
      <BaseToolRenderer
        status={props.status}
        title={
          props.status === "executing"
            ? "Settling expense..."
            : "Expense Settled"
        }
      >
        <div className="text-xs p-2 bg-muted rounded my-1 italic">
          {props.status === 'executing'
            ? 'Settling expense...'
            : (typeof props.result === 'string' ? props.result : JSON.stringify(props.result))}
        </div>
      </BaseToolRenderer>
    ),
  },
  {
    name: 'generate_bank_transfer_qr',
    description: 'Generate a Bank QR for a pending settlement transfer',
    available: 'remote',
    parameters: [
      {
        name: 'transfer_id',
        type: 'string',
        description: 'The ID of the transfer',
        required: true,
      },
      {
        name: 'bank_config_id',
        type: 'string',
        description: 'Optional bank configuration ID',
        required: false,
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
    render: (props) => <ReportRenderer title="Payment Review Requested" {...props} />,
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
    render: (props) => <ReportRenderer title="Payment Approved" {...props} />,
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
    render: (props) => <ReportRenderer title="Payment Rejected" {...props} />,
  },
]
