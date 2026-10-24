'use client'

import { History, MessageSquareText } from 'lucide-react'
import { Button } from '@/components/members/ui/button'

interface CopilotHistoryToggleProps {
  showHistory: boolean
  title?: string
  onToggle: () => void
}

export function CopilotHistoryToggle({
  showHistory,
  title,
  onToggle,
}: CopilotHistoryToggleProps) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      onClick={onToggle}
      className={`h-11 w-11 rounded-full border border-primary/20 bg-card shadow-md backdrop-blur transition-colors ${
        showHistory ? 'text-primary bg-primary/10' : 'text-muted-foreground'
      }`}
      title={title}
    >
      {showHistory ? <MessageSquareText className="h-4 w-4" /> : <History className="h-4 w-4" />}
    </Button>
  )
}
