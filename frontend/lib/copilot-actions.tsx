'use client'

import React from 'react'
import { z } from 'zod'
import { CreateExpenseRenderer } from '@/components/copilot/CreateExpenseRenderer'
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
  parameters?: any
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
    parameters: z.object({}),
    render: (props) => <ReportRenderer title="Overview Report" {...props} />,
  },
  {
    name: 'get_debts',
    description: "View simplified debt report",
    parameters: z.object({}),
    render: (props) => <ReportRenderer title="Debt Report" {...props} />,
  },
  {
    name: 'get_monthly_report',
    description: "View monthly report",
    parameters: z.object({}),
    render: (props) => <ReportRenderer title="Monthly Report" {...props} />,
  },
  {
    name: 'list_members',
    description: "List members and their balances",
    parameters: z.object({}),
    render: (props) => <ReportRenderer title="Member List" {...props} />,
  },
  {
    name: 'close_expense',
    description: "Settle an expense to update balances",
    parameters: z.object({
      cash_out_id: z.string(),
    }),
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
]
