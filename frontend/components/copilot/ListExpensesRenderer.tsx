'use client'

import React from 'react'
import { BaseToolRenderer } from './BaseToolRenderer'
import { Search } from 'lucide-react'

interface ListExpensesRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  result?: string
}

export function ListExpensesRenderer({ status, result }: ListExpensesRendererProps) {
  return (
    <BaseToolRenderer
      status={status}
      title={status === 'executing' ? 'Searching for expenses...' : 'Expense List'}
      icon={Search}
    >
      {status === 'executing' && (
        <p className="text-muted-foreground italic text-xs">
          Please wait a moment...
        </p>
      )}
      {result && (
        <div className="whitespace-pre-wrap font-mono text-[11px] bg-muted/30 p-2 rounded border border-dashed">
          {typeof result === 'string' ? result : JSON.stringify(result, null, 2)}
        </div>
      )}
    </BaseToolRenderer>
  )
}
