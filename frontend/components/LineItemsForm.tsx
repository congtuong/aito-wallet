'use client'

import { useEffect, useRef } from 'react'
import { gsap } from 'gsap'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/cash-out/ui/card'
import { Button } from '@/components/members/ui/button'
import { Plus } from 'lucide-react'
import { formatVnd } from '@/lib/api'
import { calculateLineItemsTotal, createEmptyLineItem } from '@/components/cash-out/helpers/cash-out-helpers'
import type { CashOutLineItemCreate, SplitType } from '@/components/cash-out/types/cash-out';
import type { MemberResponse } from '@/components/members/types/member';
import { useLocale } from '@/components/members/context/locale-context'
import { E } from '@/lib/motion/tokens'
import { whenMotionAllowed } from '@/components/motion/when-motion-allowed'
import { LineItemCard } from './forms/parts/LineItemCard'
import {
  toggleLineItemParticipant,
  updateLineItem,
  updateLineItemSlotCount,
  updateLineItemSplitType,
  updateLineItemSplitValue,
} from './forms/parts/line-items-updates'

import type { LineItemFieldErrors } from './forms/line-item-types'

export type { LineItemFieldErrors }

interface LineItemsFormProps {
  items: CashOutLineItemCreate[]
  members: MemberResponse[]
  onChange: (items: CashOutLineItemCreate[]) => void
  itemErrors?: Record<number, LineItemFieldErrors>
  itemMessages?: Record<number, string>
}

export function LineItemsForm({
  items,
  members,
  onChange,
  itemErrors,
  itemMessages,
}: LineItemsFormProps) {
  const { t } = useLocale()
  const rootRef = useRef<HTMLDivElement | null>(null)
  const total = calculateLineItemsTotal(items)

  useEffect(() => whenMotionAllowed(() => {
    if (!rootRef.current) {
      return
    }

    const cards = rootRef.current.querySelectorAll('[data-line-item-card]')
    if (cards.length === 0) {
      return
    }

    gsap.fromTo(
      cards,
      { opacity: 0, y: 10 },
      { opacity: 1, y: 0, duration: 0.28, stagger: 0.05, ease: E.quart, overwrite: 'auto' },
    )
  }), [items.length])

  const updateItem = (index: number, field: keyof CashOutLineItemCreate, value: string | number) => {
    onChange(updateLineItem(items, index, field, value))
  }

  const updateSplitValue = (
    index: number,
    splitField: 'custom_amounts' | 'percentages',
    memberId: string,
    value: number,
  ) => {
    onChange(updateLineItemSplitValue(items, index, splitField, memberId, value))
  }

  const updateSplitType = (index: number, splitType: SplitType) => {
    onChange(updateLineItemSplitType(items, index, splitType))
  }

  const toggleParticipant = (index: number, memberId: string) => {
    onChange(toggleLineItemParticipant(items, index, memberId))
  }

  const updateSlotCount = (index: number, memberId: string, count: number) => {
    onChange(updateLineItemSlotCount(items, index, memberId, count))
  }

  const addItem = () => {
    // A new line starts with nobody selected: the payer picks participants per
    // line instead of silently splitting across the whole tenant.
    onChange([...items, createEmptyLineItem()])
  }

  const removeItem = (index: number) => {
    if (items.length <= 1) return
    onChange(items.filter((_, i) => i !== index))
  }

  return (
    <div ref={rootRef}>
      <Card className="bg-card">
        <CardHeader>
          <CardTitle className="text-foreground">{t('cashOut.form.lineItems.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
        {items.map((item, index) => (
          <LineItemCard
            key={index}
            item={item}
            index={index}
            isFirst={index === 0}
            canRemove={items.length > 1}
            members={members}
            fieldErrors={itemErrors?.[index]}
            fieldMessage={itemMessages?.[index]}
            onUpdate={updateItem}
            onUpdateSplitType={updateSplitType}
            onToggleParticipant={toggleParticipant}
            onUpdateSplitValue={updateSplitValue}
            onUpdateSlotCount={updateSlotCount}
            onRemove={removeItem}
            t={t}
          />
        ))}

        <div className="flex items-center justify-between pt-4 border-t border-border">
          <Button type="button" variant="outline" size="sm" onClick={addItem} className="bg-background">
            <Plus className="mr-2 h-4 w-4" />
            {t('cashOut.form.lineItems.addLine')}
          </Button>
          <div className="text-sm font-semibold text-foreground">
            {t('cashOut.form.lineItems.total')}: <span className="text-primary">{formatVnd(total)}</span>
          </div>
        </div>
        </CardContent>
      </Card>
    </div>
  )
}
