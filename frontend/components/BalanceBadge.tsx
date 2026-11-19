import { Badge } from '@/components/members/ui/badge'
import { formatVnd } from '@/lib/api'

interface BalanceBadgeProps {
  balance: number
  remainingDebt?: number
  credit?: number
}

export function BalanceBadge({ balance, remainingDebt, credit }: BalanceBadgeProps) {
  const effectiveRemaining = remainingDebt ?? (balance < 0 ? Math.abs(balance) : 0)
  const effectiveCredit = credit ?? (balance > 0 ? balance : 0)

  const isCredit = effectiveCredit > 0 && effectiveRemaining === 0
  const isDebt = effectiveRemaining > 0

  const getColor = () => {
    if (isCredit) return 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/20'
    if (isDebt) return 'bg-destructive/10 text-destructive dark:text-rose-400 hover:bg-destructive/20'
    return 'bg-muted text-muted-foreground hover:bg-muted/80'
  }

  const getLabel = () => {
    if (isCredit) return formatVnd(effectiveCredit)
    if (isDebt) return formatVnd(effectiveRemaining)
    return formatVnd(balance)
  }

  return (
    <Badge className={`shrink-0 tabular-nums ${getColor()}`} variant="secondary">
      {getLabel()}
    </Badge>
  )
}
