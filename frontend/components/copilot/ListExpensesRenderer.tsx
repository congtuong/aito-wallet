'use client'

import React from 'react'
import { BaseToolRenderer } from './BaseToolRenderer'
import { isDevEnv } from './helpers/env'
import { Search } from 'lucide-react'

interface ListExpensesRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  result?: string
}

/**
 * Read-only expense-list tool card.
 *
 * Same rule as the report card: the prose answer is the user-facing
 * surface, and the raw tool payload is debug noise. Development keeps it;
 * production renders nothing.
 */
export function ListExpensesRenderer({ status, result }: ListExpensesRendererProps) {
  if (!isDevEnv()) {
    return <></>
  }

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
