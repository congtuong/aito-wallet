'use client'

import { useMemo } from 'react'
import { CopilotPopup } from '@copilotkit/react-ui'
import { useCoAgent } from '@copilotkit/react-core'
import '@copilotkit/react-ui/styles.css'
import { useAuth } from '@/lib/auth'

interface CopilotChatProps {
  tenantId?: string
  memberId?: string
}

export function CopilotChat({ tenantId, memberId }: CopilotChatProps) {
  const { token } = useAuth()

  const agentState = useMemo(() => ({
    tenant_id: tenantId || '',
    member_id: memberId || '',
  }), [tenantId, memberId])

  useCoAgent({
    name: 'badminton-assistant',
    initialState: agentState,
  })

  return (
    <CopilotPopup
      instructions="Bạn là một trợ lý AI quản lý chi phí cầu lông. Giúp người dùng theo dõi chi phí, thanh toán, và quản lý nhóm cầu lông của họ. Bạn có thể trả lời các câu hỏi về: lịch sử thanh toán, số dư nợ, báo cáo chi phí, và hướng dẫn sử dụng ứng dụng. Luôn trả lời bằng tiếng Việt."
      labels={{
        title: 'Trợ lý AI Cầu Lông',
        initial: 'Tôi có thể giúp gì cho bạn hôm nay?',
        placeholder: 'Hỏi về chi phí, thanh toán, hoặc báo cáo...',
      }}
      defaultOpen={false}
    />
  )
}
