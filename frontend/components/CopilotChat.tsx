'use client'

import { useMemo } from 'react'
import { CopilotPopup } from '@copilotkit/react-ui'
import { useCoAgent, useCopilotAction, useDefaultTool } from '@copilotkit/react-core'
import { CentralizedCopilotAction, COPILOT_ACTIONS } from '@/lib/copilot-actions'
import { BaseToolRenderer } from '@/components/copilot/BaseToolRenderer'
import '@copilotkit/react-ui/styles.css'

interface CopilotChatProps {
  tenantId?: string
  memberId?: string
}

function ActionRegister({ action }: { action: CentralizedCopilotAction }) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  useCopilotAction(action as any)
  return null
}

export function CopilotChat({ tenantId, memberId }: CopilotChatProps) {
  const agentState = useMemo(() => ({
    tenant_id: tenantId || '',
    member_id: memberId || '',
  }), [tenantId, memberId])

  useCoAgent({
    name: 'badminton-assistant',
    initialState: agentState,
  })

  // Catch-all fallback for tools not in the registry
  useDefaultTool({
    render: (props) => <BaseToolRenderer {...props} />,
  })

  return (
    <>
      {COPILOT_ACTIONS.map((action, i) => (
        <ActionRegister key={i} action={action} />
      ))}
      <CopilotPopup
        instructions="Bạn là một trợ lý AI quản lý chi phí cầu lông. Giúp người dùng theo dõi chi phí, thanh toán, và quản lý nhóm cầu lông của họ. Bạn có thể trả lời các câu hỏi về: lịch sử thanh toán, số dư nợ, báo cáo chi phí, và hướng dẫn sử dụng ứng dụng. Luôn trả lời bằng tiếng Việt."
        labels={{
          title: 'Trợ lý AI Cầu Lông',
          initial: 'Tôi có thể giúp gì cho bạn hôm nay?',
          placeholder: 'Hỏi về chi phí, thanh toán, hoặc báo cáo...',
        }}
        defaultOpen={false}
      />
    </>
  )
}
