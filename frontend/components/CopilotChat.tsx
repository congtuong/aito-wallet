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
    titleKey: 'copilot.suggest.expense.title',
    descriptionKey: 'copilot.suggest.expense.desc',
  },
  {
    icon: Waves,
    titleKey: 'copilot.suggest.balance.title',
    descriptionKey: 'copilot.suggest.balance.desc',
  },
  {
    icon: Sparkles,
    titleKey: 'copilot.suggest.complex.title',
    descriptionKey: 'copilot.suggest.complex.desc',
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
    // In production the generic "Tool: <name>" card is pure noise — the
    // agent's answer is the user-facing surface. Custom renderers below
    // (expense preview, QR, report) still render their useful cards.
    render: (props) =>
      showDebugInfo ? <BaseToolRenderer {...props} showDebugInfo /> : <></>,
  })

  return (
    <div className={variant === 'page' ? 'flex flex-col gap-6 md:h-full' : 'flex h-full flex-col gap-4'}>
      {COPILOT_ACTIONS.map((action, i) => (
        <ActionRegister key={i} action={action} />
      ))}

      <div className="flex items-center justify-between gap-4 rounded-2xl border border-border/60 bg-card/80 px-4 py-3 shadow-sm backdrop-blur-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge variant="secondary" className="rounded-full bg-primary/10 text-primary hover:bg-primary/10">
              {t('copilot.chat.title')}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {t('copilot.chat.awareBadge')}
            </span>
          </div>
          <p className="text-sm text-muted-foreground">
            {t('copilot.chat.awareBody')}
          </p>
        </div>
      </div>

      {variant === 'page' && (
        // Phones: three stacked cards (or even one row of them) would eat a
        // 360px column and collapse the composer. They move below the
        // conversation and sit three-across from `sm`.
        <div className="order-last grid gap-3 sm:grid-cols-3 md:order-none">
          {SUGGESTIONS.map((suggestion) => {
            const Icon = suggestion.icon
            return (
              <div
                key={suggestion.titleKey}
                className="rounded-2xl border border-border/70 bg-card/80 px-4 py-4 shadow-sm"
              >
                <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-sm font-semibold">{t(suggestion.titleKey)}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{t(suggestion.descriptionKey)}</p>
              </div>
            )
          })}
        </div>
      )}

      <div className="h-[55dvh] min-h-[320px] overflow-hidden rounded-[24px] border border-border/60 bg-card/95 shadow-lg md:h-auto md:min-h-0 md:flex-1">
        <CopilotConversation
          instructions="You are an AI assistant managing badminton expenses. Help users track expenses, payments, and manage their badminton groups. Prioritize validating information before recording expenses, especially with new members or complex line items. When a user asks for a bank transfer QR, generate it with the dedicated tool instead of describing it manually. Reply in the user's language, in at most two sentences. Never narrate tool calls, list the steps you took, or add advice the user did not ask for."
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
