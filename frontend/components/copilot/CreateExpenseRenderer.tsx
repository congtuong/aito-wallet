'use client'

import React from 'react'
import { BaseToolRenderer } from './BaseToolRenderer'
import { isDevEnv } from './helpers/env'
import { formatVnd } from '@/lib/api'
import { Receipt } from 'lucide-react'

interface CreateExpenseArgs {
  title?: string
  total_amount: number
  paid_by_name: string
  category: string
  line_items?: Array<{
    description?: string
    amount?: number
  }>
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
      title={status === 'executing' ? 'Creating expense...' : 'Created Expense'}
      icon={Receipt}
    >
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-x-4 gap-y-1">
          <span className="text-muted-foreground">Title:</span>
          <span className="font-medium">
            {args.title || "No title"}
          </span>

          <span className="text-muted-foreground">Amount:</span>
          <span className="font-medium text-primary">{formatVnd(args.total_amount ?? 0)}</span>

          <span className="text-muted-foreground">Paid by:</span>
          <span>{args.paid_by_name}</span>

          <span className="text-muted-foreground">Category:</span>
          <span className="capitalize">{args.category}</span>
        </div>

        {args.line_items && args.line_items.length > 0 && (
          <div className="rounded border bg-muted/20 p-3 text-xs">
            <div className="mb-2 font-medium text-foreground">
              {args.line_items.length} dong chi phi
            </div>
            <div className="space-y-1">
              {args.line_items.map((item, index) => (
                <div key={`${item.description ?? 'line'}-${index}`} className="flex justify-between gap-4">
                  <span>{item.description || `Dong ${index + 1}`}</span>
                  <span>{typeof item.amount === 'number' ? formatVnd(item.amount) : '-'}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {isDevEnv() && result && (
          <div className="mt-3 pt-3 border-t text-[11px] text-muted-foreground whitespace-pre-wrap italic bg-muted/20 p-2 rounded">
            {typeof result === 'string' ? result : JSON.stringify(result, null, 2)}
          </div>
        )}
      </div>
    </BaseToolRenderer>
  )
}
