'use client'

import { useEffect, useRef } from 'react'
import { gsap } from 'gsap'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Plus, Trash2 } from 'lucide-react'
import { formatVnd } from '@/lib/api'
import { digitsOnly } from '@/lib/numeric-input'
import { calculateLineItemsTotal, createEmptyLineItem } from '@/lib/cash-out-helpers'
import type { CashOutLineItemCreate, MemberResponse, SplitType } from '@/lib/types'
import { useLocale } from '@/lib/locale-context'
import { cn } from '@/lib/utils'
import { E } from '@/lib/motion/tokens'

export interface LineItemFieldErrors {
  description?: boolean
  unitPrice?: boolean
  participants?: boolean
  splitType?: boolean
}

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
  const defaultParticipantIds = members.map((member) => member.id)

  useEffect(() => {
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
  }, [items.length])

  const updateItem = (index: number, field: keyof CashOutLineItemCreate, value: string | number) => {
    const updated = items.map((item, i) =>
      i === index ? { ...item, [field]: value } : item
    )
    onChange(updated)
  }

  const updateSplitValue = (
    index: number,
    splitField: 'custom_amounts' | 'percentages',
    memberId: string,
    value: number,
  ) => {
    const updated = items.map((item, itemIndex) => {
      if (itemIndex !== index) {
        return item
      }

      return {
        ...item,
        [splitField]: {
          ...(item[splitField] ?? {}),
          [memberId]: value,
        },
      }
    })

    onChange(updated)
  }

  const updateSplitType = (index: number, splitType: SplitType) => {
    const updated = items.map((item, itemIndex) => {
      if (itemIndex !== index) {
        return item
      }

      return {
        ...item,
        split_type: splitType,
        ...(splitType !== 'custom' ? { custom_amounts: undefined } : {}),
        ...(splitType !== 'percentage' ? { percentages: undefined } : {}),
      }
    })

    onChange(updated)
  }

  const toggleParticipant = (index: number, memberId: string) => {
    const updated = items.map((item, itemIndex) => {
      if (itemIndex !== index) {
        return item
      }

      const participant_ids = item.participant_ids.includes(memberId)
        ? item.participant_ids.filter((id) => id !== memberId)
        : [...item.participant_ids, memberId]

      return { ...item, participant_ids }
    })

    onChange(updated)
  }

  const addItem = () => {
    onChange([...items, createEmptyLineItem(defaultParticipantIds)])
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
        {items.map((item, index) => {
          const lineSubtotal = item.quantity * item.unit_price
          const lineDiscount = item.discount_amount ?? 0
          const lineAmount = lineSubtotal - lineDiscount
          const participantCount = item.participant_ids.length
          const fieldErrors = itemErrors?.[index]
          const fieldMessage = itemMessages?.[index]
          const hasError = Boolean(fieldErrors && Object.values(fieldErrors).some(Boolean)) || Boolean(fieldMessage)

          return (
            <div
              key={index}
              className={cn(
                'space-y-4 rounded-xl border p-4 bg-muted/10',
                hasError ? 'border-destructive ring-1 ring-destructive/30' : 'border-border',
              )}
              data-line-item-card
            >
              {fieldMessage && (
                <p className="text-xs font-medium text-destructive" role="alert">
                  {fieldMessage}
                </p>
              )}
              <div className="grid gap-3 md:grid-cols-[1.4fr_100px_160px_160px_120px_40px] md:items-end">
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs text-foreground">{t('cashOut.form.lineItems.description')}</Label>}
                  <Input
                    placeholder={t('cashOut.form.lineItems.descriptionPlaceholder')}
                    value={item.description}
                    onChange={(e) => updateItem(index, 'description', e.target.value)}
                    className={cn(
                      'bg-background',
                      fieldErrors?.description &&
                        'border-destructive ring-1 ring-destructive/40 focus-visible:ring-destructive',
                    )}
                    aria-invalid={fieldErrors?.description ? true : undefined}
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs text-foreground">{t('cashOut.form.lineItems.quantity')}</Label>}
                  <Input
                    type="number"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    min={1}
                    value={item.quantity}
                    onChange={(e) => updateItem(index, 'quantity', parseInt(digitsOnly(e.target.value), 10) || 1)}
                    className="bg-background"
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs text-foreground">{t('cashOut.form.lineItems.unitPrice')}</Label>}
                  <Input
                    type="number"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    min={0}
                    step={1000}
                    value={item.unit_price || ''}
                    onChange={(e) => updateItem(index, 'unit_price', parseInt(digitsOnly(e.target.value), 10) || 0)}
                    className={cn(
                      'bg-background',
                      fieldErrors?.unitPrice &&
                        'border-destructive ring-1 ring-destructive/40 focus-visible:ring-destructive',
                    )}
                    aria-invalid={fieldErrors?.unitPrice ? true : undefined}
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs text-foreground">Discount</Label>}
                  <Input
                    type="number"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    min={0}
                    step={1000}
                    value={item.discount_amount}
                    placeholder="0"
                    onChange={(e) => {
                      const parsed = parseInt(digitsOnly(e.target.value), 10);
                      updateItem(index, 'discount_amount', Number.isNaN(parsed) ? 0 : parsed);
                    }}
                    className="bg-background"
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs text-foreground">{t('cashOut.form.lineItems.amount')}</Label>}
                  <div className="flex h-9 items-center text-sm font-medium text-foreground">
                    {formatVnd(lineAmount)}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Subtotal {formatVnd(lineSubtotal)}
                  </p>
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs">&nbsp;</Label>}
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => removeItem(index)}
                    disabled={items.length <= 1}
                    className="h-9 w-9 hover:bg-destructive/10 hover:text-destructive"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-[220px_1fr] md:items-end">
                <div className="space-y-1">
                  <Label className="text-xs text-foreground">{t('cashOut.form.lineItems.splitType')}</Label>
                  <Select
                    value={item.split_type}
                    onValueChange={(value) => updateSplitType(index, value as SplitType)}
                  >
                    <SelectTrigger className="bg-background">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="equal">{t('cashOut.split.equal')}</SelectItem>
                      <SelectItem value="custom">{t('cashOut.split.custom')}</SelectItem>
                      <SelectItem value="percentage">{t('cashOut.split.percentage')}</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="rounded-lg border border-border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
                  {item.split_type === "equal" && t('cashOut.split.desc.equal')}
                  {item.split_type === "custom" && t('cashOut.split.desc.custom')}
                  {item.split_type === "percentage" && t('cashOut.split.desc.percentage')}
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label className="text-xs text-foreground">{t('cashOut.form.lineItems.splitAmong')}</Label>
                  <span
                    className={cn(
                      'text-xs',
                      fieldErrors?.participants ? 'text-destructive font-medium' : 'text-muted-foreground',
                    )}
                  >
                    {participantCount === 0
                      ? t('cashOut.form.lineItems.noParticipants')
                      : t('cashOut.form.lineItems.membersCount', { count: participantCount })}
                  </span>
                </div>
                <div
                  className={cn(
                    'grid gap-2 sm:grid-cols-2 rounded-lg p-1',
                    fieldErrors?.participants && 'ring-1 ring-destructive/40',
                  )}
                >
                  {members.map((member) => (
                    <label
                      key={`${item.description}-${member.id}-${index}`}
                      className="flex items-center gap-2 rounded-md border border-border px-3 py-2 text-sm bg-background/50 hover:bg-background transition-colors cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={item.participant_ids.includes(member.id)}
                        onChange={() => toggleParticipant(index, member.id)}
                        className="h-4 w-4 rounded border-border bg-background text-primary focus:ring-primary"
                      />
                      <span className="min-w-0 flex-1 truncate text-foreground">{member.name}</span>
                      {item.split_type === 'custom' && item.participant_ids.includes(member.id) && (
                        <Input
                          type="number"
                          inputMode="numeric"
                          pattern="[0-9]*"
                          min={0}
                          step={1000}
                          value={item.custom_amounts?.[member.id] ?? 0}
                          onClick={(event) => event.stopPropagation()}
                          onChange={(event) =>
                            updateSplitValue(
                              index,
                              'custom_amounts',
                              member.id,
                              parseInt(digitsOnly(event.target.value), 10) || 0,
                            )
                          }
                          className="w-28 bg-background h-8 text-xs"
                        />
                      )}
                      {item.split_type === 'percentage' && item.participant_ids.includes(member.id) && (
                        <Input
                          type="number"
                          inputMode="numeric"
                          pattern="[0-9]*"
                          min={0}
                          max={100}
                          step={1}
                          value={item.percentages?.[member.id] ?? 0}
                          onClick={(event) => event.stopPropagation()}
                          onChange={(event) =>
                            updateSplitValue(
                              index,
                              'percentages',
                              member.id,
                              parseInt(digitsOnly(event.target.value), 10) || 0,
                            )
                          }
                          className="w-24 bg-background h-8 text-xs"
                        />
                      )}
                    </label>
                  ))}
                </div>
                {item.split_type === 'custom' && (
                  <p className="text-xs text-muted-foreground">
                    {t('cashOut.form.lineItems.allocated')}: {formatVnd(item.participant_ids.reduce((sum, participantId) => sum + (item.custom_amounts?.[participantId] ?? 0), 0))}
                  </p>
                )}
                {item.split_type === 'percentage' && (
                  <p className="text-xs text-muted-foreground">
                    {t('cashOut.form.lineItems.totalPercentage')}: {item.participant_ids.reduce((sum, participantId) => sum + (item.percentages?.[participantId] ?? 0), 0)}%
                  </p>
                )}
              </div>
            </div>
          )
        })}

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
