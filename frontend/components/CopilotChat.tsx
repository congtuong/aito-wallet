'use client'

import { useMemo } from 'react'
import { CopilotChat as CopilotConversation } from '@copilotkit/react-ui'
import { useCoAgent, useCopilotAction, useDefaultTool } from '@copilotkit/react-core'
import { Sparkles, Waves, WalletCards } from 'lucide-react'
import { CentralizedCopilotAction, COPILOT_ACTIONS } from '@/lib/copilot-actions'
import { BaseToolRenderer } from '@/components/copilot/BaseToolRenderer'
import { Badge } from '@/components/ui/badge'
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

const LABELS = {
  title: 'Trợ lý AI Cầu Lông',
  initial: 'Tôi có thể giúp bạn chia chi phí, kiểm tra số dư, và xử lý các khoản thanh toán trong nhóm.',
  placeholder: 'Hỏi về chi phí, thanh toán, hoặc báo cáo...',
}

const SUGGESTIONS = [
  {
    icon: WalletCards,
    title: 'Tạo khoản chi nhiều dòng',
    description: 'Nhập một buổi chơi có sân, cầu, nước uống và để tôi giúp tách người tham gia theo từng dòng.',
  },
  {
    icon: Waves,
    title: 'Theo dõi số dư',
    description: 'Hỏi ai còn nợ, ai đang ứng tiền, hoặc xin báo cáo tóm tắt theo nhóm hiện tại.',
  },
  {
    icon: Sparkles,
    title: 'Xử lý tình huống rối',
    description: 'Kể lại câu chuyện thực tế, tôi sẽ giúp tách thành khoản chi, chuyển tiền và bước tiếp theo rõ ràng.',
  },
]

export function CopilotChat({ tenantId, memberId, variant = 'panel' }: CopilotChatProps) {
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

  useDefaultTool({
    render: (props) => <BaseToolRenderer {...props} />,
  })

  return (
    <div className={variant === 'page' ? 'flex h-full flex-col gap-6' : 'flex h-full flex-col gap-4'}>
      {COPILOT_ACTIONS.map((action, i) => (
        <ActionRegister key={i} action={action} />
      ))}

      <div className="flex items-center justify-between gap-4 rounded-2xl border border-white/10 bg-[linear-gradient(135deg,rgba(36,76,72,0.18),rgba(14,21,30,0.06))] px-4 py-3 shadow-[0_20px_60px_-40px_rgba(14,165,233,0.6)] backdrop-blur-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge variant="secondary" className="rounded-full bg-primary/10 text-primary hover:bg-primary/10">
              AI Assistant
            </Badge>
            <span className="text-xs text-muted-foreground">Tenant-aware</span>
          </div>
          <p className="text-sm text-muted-foreground">
            Đặt câu hỏi như đang nhắn với một trợ lý biết rõ nhóm, lịch sử chi phí, và cách chia tiền thực tế.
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

      <div className="min-h-0 flex-1 overflow-hidden rounded-[24px] border border-border/70 bg-card/90 shadow-[0_30px_90px_-50px_rgba(15,23,42,0.75)]">
        <CopilotConversation
          instructions="Bạn là một trợ lý AI quản lý chi phí cầu lông. Giúp người dùng theo dõi chi phí, thanh toán, và quản lý nhóm cầu lông của họ. Ưu tiên xác thực thông tin trước khi ghi nhận khoản chi, đặc biệt khi có thành viên mới hoặc dòng chi phức tạp. Luôn trả lời bằng tiếng Việt."
          labels={LABELS}
          className="h-full border-none bg-transparent"
        />
      </div>
    </div>
  )
}
