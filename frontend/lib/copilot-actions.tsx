'use client'

import React from 'react'
import { CreateExpenseRenderer } from '@/components/copilot/CreateExpenseRenderer'
import { ListExpensesRenderer } from '@/components/copilot/ListExpensesRenderer'
import { ReportRenderer } from '@/components/copilot/ReportRenderer'

/**
 * Interface for Copilot actions handled in the frontend.
 * This registry allows for easy addition of new tool renderers and callbacks.
 */
export interface CentralizedCopilotAction {
  name: string
  description: string
  parameters?: unknown[]
  available?: 'remote' | 'disabled'
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  render: (props: any) => React.JSX.Element
}

export const COPILOT_ACTIONS: CentralizedCopilotAction[] = [
  {
    name: 'create_expense',
    description: 'Tạo một chi phí chia sẻ mới',
    available: 'remote',
    render: (props) => <CreateExpenseRenderer {...props} />,
  },
  {
    name: 'create_multi_line_expense',
    description: 'Tạo chi phí nhiều dòng (ví dụ: tiền sân + tiền cầu)',
    available: 'remote',
    render: (props) => <CreateExpenseRenderer {...props} />, // Reusing CreateExpenseRenderer
  },
  {
    name: 'list_expenses',
    description: 'Liệt kê danh sách các chi phí',
    available: 'remote',
    render: (props) => <ListExpensesRenderer {...props} />,
  },
  {
    name: 'get_summary',
    description: 'Xem báo cáo tổng quan',
    available: 'remote',
    render: (props) => <ReportRenderer title="Báo cáo tổng quan" {...props} />,
  },
  {
    name: 'get_debts',
    description: 'Xem báo cáo nợ (đã đơn giản hóa)',
    available: 'remote',
    render: (props) => <ReportRenderer title="Báo cáo nợ" {...props} />,
  },
  {
    name: 'get_monthly_report',
    description: 'Xem báo cáo theo tháng',
    available: 'remote',
    render: (props) => <ReportRenderer title="Báo cáo tháng" {...props} />,
  },
  {
    name: 'list_members',
    description: 'Liệt kê danh sách thành viên và số dư',
    available: 'remote',
    render: (props) => <ReportRenderer title="Danh sách thành viên" {...props} />,
  },
  {
    name: 'close_expense',
    description: 'Đóng một khoản chi phí để cập nhật số dư',
    available: 'remote',
    render: (props) => (
      <div className="text-xs p-2 bg-muted rounded my-1 italic">
        {props.status === 'executing'
          ? 'Đang thực hiện đóng chi phí...'
          : (typeof props.result === 'string' ? props.result : JSON.stringify(props.result))}
      </div>
    ),
  },
]
