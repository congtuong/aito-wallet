'use client'

import { useMemo } from 'react'
import { CopilotChat as CopilotConversation } from '@copilotkit/react-ui'
import { useCoAgent, useCopilotAction, useDefaultTool } from '@copilotkit/react-core'
import { Sparkles, Waves, WalletCards } from 'lucide-react'
import { CentralizedCopilotAction, COPILOT_ACTIONS } from '@/lib/copilot/copilot-actions'
import { getCopilotImageAttachmentsConfig } from '@/lib/copilot/copilot-chat-config'
import { BaseToolRenderer } from '@/components/copilot/BaseToolRenderer'
import { isDevEnv } from '@/components/copilot/helpers/env'
import { Badge } from '@/components/members/ui/badge'
import { useLocale } from '@/components/members/context/locale-context'
import '@copilotkit/react-ui/styles.css'

interface CopilotChatProps {
  tenantId?: string
  memberId?: string
  variant?: 'panel' | 'page'
}

function ActionRegister({ action }: { action: CentralizedCopilotAction }) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  useCopilotAction(action as any)
  return null
}

const SUGGESTIONS = [
  {
    icon: WalletCards,
    title: 'Create multi-line expenses',
    description: 'Enter a session with courts, shuttles, drinks and let me help separate participants by line.',
  },
  {
    icon: Waves,
    title: 'Track balances',
    description: 'Ask who owes, who advanced money, or get a summary report for the current group.',
  },
  {
    icon: Sparkles,
    title: 'Handle complex situations',
    description: "Tell a real story, I'll help split it into expenses, transfers and clear next steps.",
  },
]

export function CopilotChat({ tenantId, memberId, variant = 'panel' }: CopilotChatProps) {
  const { t } = useLocale()

  const agentState = useMemo(
    () => ({
      tenant_id: tenantId || '',
      member_id: memberId || '',
    }),
    [tenantId, memberId],
  )

  useCoAgent({
    name: 'badminton-assistant',
    initialState: agentState,
  })

  const showDebugInfo = isDevEnv()

  useDefaultTool({
    render: (props) => <BaseToolRenderer {...props} showDebugInfo={showDebugInfo} />,
  })

  return (
    <div className={variant === 'page' ? 'flex h-full flex-col gap-6' : 'flex h-full flex-col gap-4'}>
      {COPILOT_ACTIONS.map((action, i) => (
        <ActionRegister key={i} action={action} />
      ))}

      <div className="flex items-center justify-between gap-4 rounded-2xl border border-border/60 bg-card/80 px-4 py-3 shadow-sm backdrop-blur-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge variant="secondary" className="rounded-full bg-primary/10 text-primary hover:bg-primary/10">
              AI Assistant
            </Badge>
            <span className="text-xs text-muted-foreground">Tenant-aware</span>
          </div>
          <p className="text-sm text-muted-foreground">
            Ask questions as if you were messaging an assistant who knows the group, expense history, and practical money splitting.
          </p>
        </div>
      </div>

      {variant === 'page' && (
        <div className="grid gap-3 xl:grid-cols-3">
          {SUGGESTIONS.map((suggestion) => {
            const Icon = suggestion.icon
            return (
              <div
                key={suggestion.title}
                className="rounded-2xl border border-border/70 bg-card/80 px-4 py-4 shadow-sm"
              >
                <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-sm font-semibold">{suggestion.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{suggestion.description}</p>
              </div>
            )
          })}
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-hidden rounded-[24px] border border-border/60 bg-card/95 shadow-lg">
        <CopilotConversation
          instructions="You are an AI assistant managing badminton expenses. Help users track expenses, payments, and manage their badminton groups. Prioritize validating information before recording expenses, especially with new members or complex line items. When a user asks for a bank transfer QR, generate it with the dedicated tool instead of describing it manually. Always respond in English."
          labels={{
            title: t('copilot.title'),
            initial: t('copilot.initial'),
            placeholder: t('copilot.placeholder'),
          }}
          attachments={getCopilotImageAttachmentsConfig()}
          className="h-full border-none bg-transparent"
        />
      </div>
    </div>
  )
}
