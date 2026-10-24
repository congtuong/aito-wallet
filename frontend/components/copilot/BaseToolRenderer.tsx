'use client'

import React, { ReactNode } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/cash-out/ui/card'
import { CheckCircle2, AlertCircle, Loader2, LucideIcon, Wrench } from 'lucide-react'
import { cn } from '@/components/parts/helpers/utils'
import { isDevEnv } from '@/components/copilot/helpers/env'

export interface BaseToolRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  title?: string
  name?: string
  icon?: LucideIcon
  children?: ReactNode
  className?: string
  args?: unknown
  result?: unknown
  showDebugInfo?: boolean
}

export function BaseToolRenderer({
  status,
  title,
  name,
  icon: Icon = Wrench,
  children,
  className,
  args,
  result,
  showDebugInfo = isDevEnv(),
}: BaseToolRendererProps) {
  const displayTitle = title || (name ? `Tool: ${name}` : 'Tool Execution')

  return (
    <Card className={cn('my-2 border-primary/20 bg-card/50 shadow-sm transition-all', className)}>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-semibold flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Icon className="h-4 w-4 text-primary" />
            <span className="truncate">{displayTitle}</span>
          </div>
          <div className="flex items-center">
            {(status === 'executing' || status === 'inProgress') && (
              <Loader2 className="h-3 w-3 animate-spin text-primary" />
            )}
            {status === 'complete' && (
              <CheckCircle2 className="h-3 w-3 text-green-500" />
            )}
            {status === 'error' && (
              <AlertCircle className="h-3 w-3 text-destructive" />
            )}
          </div>
        </CardTitle>
      </CardHeader>
      <CardContent className="text-sm">
        <div className={cn((status === 'executing' || status === 'inProgress') && 'opacity-70 transition-opacity')}>
          {children || (showDebugInfo && (
            <div className="space-y-3">
              {!!args && (
                <div>
                  <p className="text-[10px] font-bold text-muted-foreground uppercase mb-1">Parameters</p>
                  <pre className="text-[10px] bg-muted/50 p-2 rounded border font-mono overflow-auto max-h-40">
                    {JSON.stringify(args, null, 2)}
                  </pre>
                </div>
              )}
              {!!result && (
                <div>
                  <p className="text-[10px] font-bold text-muted-foreground uppercase mb-1">Result</p>
                  <div className="text-[11px] bg-background p-2 rounded border whitespace-pre-wrap">
                    {typeof result === 'string' ? result : JSON.stringify(result, null, 2)}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
