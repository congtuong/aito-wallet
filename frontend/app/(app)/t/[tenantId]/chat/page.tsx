'use client'

import { use, useEffect, useRef } from 'react'
import { CopilotChat } from '@/components/CopilotChat'
import { Card, CardContent } from '@/components/ui/card'
import gsap from 'gsap'

export default function ChatPage({
  params,
}: {
  params: Promise<{ tenantId: string }>
}) {
  const { tenantId } = use(params)
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (containerRef.current) {
      gsap.from(containerRef.current, {
        opacity: 0,
        y: 20,
        duration: 0.5,
        ease: 'power2.out',
      })
    }
  }, [])

  return (
    <div ref={containerRef} className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Trợ lý AI</h1>
        <p className="text-muted-foreground">
          Chat với trợ lý AI để được hỗ trợ quản lý chi phí cầu lông
        </p>
      </div>

      <Card className="min-h-[600px]">
        <CardContent className="p-6">
          <div className="flex items-center justify-center min-h-[550px]">
            <div className="text-center">
              <p className="text-lg font-medium mb-2">Nhấn vào biểu tượng chat</p>
              <p className="text-sm text-muted-foreground">
                Biểu tượng trợ lý AI ở góc dưới bên phải màn hình
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      <CopilotChat tenantId={tenantId} />
    </div>
  )
}
