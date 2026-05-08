import { Badge } from '@/components/ui/badge'
import { formatVnd } from '@/lib/api'

interface BalanceBadgeProps {
  balance: number
}

export function BalanceBadge({ balance }: BalanceBadgeProps) {
  const getColor = () => {
    if (balance > 0) return 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/20'
    if (balance < 0) return 'bg-destructive/10 text-destructive dark:text-rose-400 hover:bg-destructive/20'
    return 'bg-muted text-muted-foreground hover:bg-muted/80'
  }

  return (
    <Badge className={getColor()} variant="secondary">
      {formatVnd(balance)}
    </Badge>
  )
}
