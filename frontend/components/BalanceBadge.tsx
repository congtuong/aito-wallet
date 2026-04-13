import { Badge } from '@/components/ui/badge'
import { formatVnd } from '@/lib/api'

interface BalanceBadgeProps {
  balance: number
}

export function BalanceBadge({ balance }: BalanceBadgeProps) {
  const getColor = () => {
    if (balance > 0) return 'bg-green-500/10 text-green-700 hover:bg-green-500/20'
    if (balance < 0) return 'bg-red-500/10 text-red-700 hover:bg-red-500/20'
    return 'bg-gray-500/10 text-gray-700 hover:bg-gray-500/20'
  }

  return (
    <Badge className={getColor()} variant="secondary">
      {formatVnd(balance)}
    </Badge>
  )
}
