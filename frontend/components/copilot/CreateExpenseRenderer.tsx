'use client'

import React from 'react'
import { BaseToolRenderer } from './BaseToolRenderer'
import { formatVnd } from '@/lib/api'
import { Receipt } from 'lucide-react'

interface CreateExpenseArgs {
  title?: string
  total_amount: number
  paid_by_name: string
  category: string
}

interface CreateExpenseRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  args: CreateExpenseArgs
  result?: string
}

export function CreateExpenseRenderer({ status, args, result }: CreateExpenseRendererProps) {
  return (
    <BaseToolRenderer
      status={status}
      title={status === 'executing' ? 'Đang tạo chi phí...' : 'Chi phí đã tạo'}
      icon={Receipt}
    >
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-x-4 gap-y-1">
          <span className="text-muted-foreground">Tiêu đề:</span>
          <span className="font-medium">{args.title || 'Không có tiêu đề'}</span>

          <span className="text-muted-foreground">Số tiền:</span>
          <span className="font-medium text-primary">{formatVnd(args.total_amount)}</span>

          <span className="text-muted-foreground">Người trả:</span>
          <span>{args.paid_by_name}</span>

          <span className="text-muted-foreground">Phân loại:</span>
          <span className="capitalize">{args.category}</span>
        </div>

        {result && (
          <div className="mt-3 pt-3 border-t text-[11px] text-muted-foreground whitespace-pre-wrap italic bg-muted/20 p-2 rounded">
            {typeof result === 'string' ? result : JSON.stringify(result, null, 2)}
          </div>
        )}
      </div>
    </BaseToolRenderer>
  )
}
