'use client'

import React from 'react'
import { BaseToolRenderer } from './BaseToolRenderer'
import { FileText } from 'lucide-react'

interface ReportRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  title: string
  result?: string
}

export function ReportRenderer({ status, title, result }: ReportRendererProps) {
  return (
    <BaseToolRenderer
      status={status}
      title={title}
      icon={FileText}
      className="border-primary/20 bg-primary/5"
    >
      {status === 'executing' && (
        <p className="text-muted-foreground italic text-xs animate-pulse">
          Analyzing data...
        </p>
      )}
      {result && (
        <div className="whitespace-pre-wrap text-[11px] leading-relaxed">
          {typeof result === 'string' ? result : JSON.stringify(result, null, 2)}
        </div>
      )}
    </BaseToolRenderer>
  )
}
