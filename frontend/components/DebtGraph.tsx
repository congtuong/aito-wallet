'use client'

import { useEffect, useRef } from 'react'
import { Card, CardContent } from '@/components/cash-out/ui/card'
import { Badge } from '@/components/members/ui/badge'
import { ArrowRight } from 'lucide-react'
import gsap from 'gsap'
import { useLocale } from '@/components/members/context/locale-context'
import type { DebtEntry } from '@/components/dashboard/types/report';
import { E } from '@/lib/motion/tokens'
import { whenMotionAllowed } from '@/components/motion/when-motion-allowed'

interface DebtGraphProps {
  debts: DebtEntry[]
}

export function DebtGraph({ debts }: DebtGraphProps) {
  const { t } = useLocale()
  const containerRef = useRef<HTMLDivElement>(null)
  const cardsRef = useRef<HTMLDivElement[]>([])

  useEffect(() => whenMotionAllowed(() => {
    if (!containerRef.current) return

    const tl = gsap.timeline({ defaults: { ease: E.expo } })

    tl.from(containerRef.current, {
      opacity: 0,
      y: 20,
      duration: 0.5,
    }).from(
      cardsRef.current,
      {
        opacity: 0,
        y: 20,
        stagger: 0.1,
        duration: 0.4,
      },
      '-=0.2'
    )
  }), [debts])

  if (debts.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <p>{t('debts.empty')}</p>
      </div>
    )
  }

  return (
    <div ref={containerRef} className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {debts.map((debt, index) => (
        <div
          key={`${debt.from_member_id}-${debt.to_member_id}`}
          ref={(el) => {
            if (el) cardsRef.current[index] = el
          }}
        >
          <Card className="overflow-hidden bg-card border-primary/5">
            <CardContent className="p-6">
              <div className="flex items-center justify-between mb-3">
                <Badge variant="outline" className="text-sm font-medium bg-primary/5 text-primary border-primary/10">
                  {t('debts.badge')}
                </Badge>
                <ArrowRight className="h-4 w-4 text-muted-foreground" />
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">{t('debts.from')}</span>
                  <span className="font-medium text-foreground">{debt.from_name}</span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">{t('debts.to')}</span>
                  <span className="font-medium text-foreground">{debt.to_name}</span>
                </div>

                <div className="pt-2 border-t border-border">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-foreground">{t('debts.amount')}</span>
                    <span className="text-lg font-bold text-primary">
                      {new Intl.NumberFormat('vi-VN', {
                        style: 'currency',
                        currency: 'VND',
                      }).format(debt.amount)}
                    </span>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      ))}
    </div>
  )
}
