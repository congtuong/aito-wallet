'use client'

import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { calculateLineItemsTotal, createEmptyLineItem, getLineItemValidationError } from '@/components/cash-out/helpers/cash-out-helpers'
import { memberApi } from '@/lib/api'
import type { CashOutCategory } from '@/lib/types/enums';
import type { CashOutLineItemCreate } from '@/components/cash-out/types/cash-out';
import type { MemberResponse } from '@/components/members/types/member';
import type {
  RecurringCashOutCreate,
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
} from '@/components/finance/types/recurring';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/cash-out/ui/card'
import { Input } from '@/components/settings/ui/input'
import { Label } from '@/components/settings/ui/label'
import { Button } from '@/components/members/ui/button'
import { useLocale } from '@/components/members/context/locale-context'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/transactions/ui/select'
import { LineItemsForm } from '@/components/LineItemsForm'
import { Loader2 } from 'lucide-react'

const CATEGORIES: CashOutCategory[] = [
  'booking',
  'ministop',
  'coaching',
  'equipment',
  'other',
]

const CRON_OPTIONS = [
  { value: 'weekly:mon', labelKey: 'recurring.cron.weeklyMon' },
  { value: 'weekly:tue', labelKey: 'recurring.cron.weeklyTue' },
  { value: 'weekly:wed', labelKey: 'recurring.cron.weeklyWed' },
  { value: 'weekly:thu', labelKey: 'recurring.cron.weeklyThu' },
  { value: 'weekly:fri', labelKey: 'recurring.cron.weeklyFri' },
  { value: 'weekly:sat', labelKey: 'recurring.cron.weeklySat' },
  { value: 'weekly:sun', labelKey: 'recurring.cron.weeklySun' },
  { value: 'monthly:1', labelKey: 'recurring.cron.monthly1' },
  { value: 'monthly:15', labelKey: 'recurring.cron.monthly15' },
]

interface RecurringCashOutFormProps {
  tenantId: string
  initialData?: RecurringCashOutResponse
  onSubmit: (data: RecurringCashOutCreate | RecurringCashOutUpdate) => Promise<void>
  onCancel: () => void
  submitLabel?: string
}

export function RecurringCashOutForm({
  tenantId,
  initialData,
  onSubmit,
  onCancel,
  submitLabel,
}: RecurringCashOutFormProps) {
  const { t } = useLocale()
  const submitText =
    submitLabel ??
    (initialData ? t('recurring.form.save') : t('recurring.form.create'))
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [members, setMembers] = useState<MemberResponse[]>([])
  const [title, setTitle] = useState(initialData?.title ?? '')
  const [category, setCategory] = useState<CashOutCategory>((initialData?.category as CashOutCategory) ?? 'booking')
  const [paidById, setPaidById] = useState(initialData?.paid_by ?? '')
  const [cronPattern, setCronPattern] = useState(initialData?.cron_pattern ?? 'weekly:sat')
  const [discountAmount, setDiscountAmount] = useState(initialData?.discount_amount ?? 0)
  const [lineItems, setLineItems] = useState<CashOutLineItemCreate[]>(
    initialData?.line_items.map((item) => ({
      description: item.description,
      quantity: item.quantity,
      unit_price: item.unit_price,
      discount_amount: item.discount_amount,
      split_type: item.split_type,
      participant_ids: item.participant_ids,
      custom_amounts: item.custom_amounts,
      percentages: item.percentages,
    })) ?? [createEmptyLineItem()],
  )

  useEffect(() => {
    memberApi
      .listAll(tenantId)
      .then((allMembers) => {
        setMembers(allMembers)
        if (!initialData) {
          const defaultParticipantIds = allMembers.map((member) => member.id)
          setLineItems((items) =>
            items.map((item) =>
              item.participant_ids.length > 0
                ? item
                : { ...item, participant_ids: defaultParticipantIds },
            ),
          )
        }
      })
      .catch(() => toast.error('Failed to load members'))
      .finally(() => setIsLoading(false))
  }, [initialData, tenantId])

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    if (!title.trim() || !paidById) {
      toast.error('Please fill in all required fields')
      return
    }

    const validationError = lineItems
      .map(getLineItemValidationError)
      .find((error) => error !== null)

    if (validationError) {
      toast.error(validationError)
      return
    }

    const totalAmount = calculateLineItemsTotal(lineItems)
    if (discountAmount < 0) {
      toast.error('Recurring discount cannot be negative')
      return
    }
    if (discountAmount > totalAmount) {
      toast.error('Recurring discount cannot exceed remaining line total')
      return
    }
    if (totalAmount - discountAmount <= 0) {
      toast.error('Please enter a valid amount')
      return
    }

    setIsSubmitting(true)
    try {
      await onSubmit({
        paid_by: paidById,
        title,
        category,
        discount_amount: discountAmount,
        line_items: lineItems,
        cron_pattern: cronPattern,
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{t('recurring.form.details')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="title">{t('recurring.table.header.title')} *</Label>
            <Input id="title" value={title} onChange={(event) => setTitle(event.target.value)} required />
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="category">{t('recurring.table.header.category')} *</Label>
              <Select value={category} onValueChange={(value) => setCategory(value as CashOutCategory)}>
                <SelectTrigger id="category">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map((item) => (
                    <SelectItem key={item} value={item}>
                      {t(`cashOut.category.${item}`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="cronPattern">{t('recurring.table.header.schedule')} *</Label>
              <Select value={cronPattern} onValueChange={setCronPattern}>
                <SelectTrigger id="cronPattern">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CRON_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {t(option.labelKey)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="paidBy">{t('cashOut.form.paidBy')} *</Label>
            <Select value={paidById} onValueChange={setPaidById}>
              <SelectTrigger id="paidBy">
                <SelectValue placeholder={t('recurring.form.selectMember')} />
              </SelectTrigger>
              <SelectContent>
                {members.map((member) => (
                  <SelectItem key={member.id} value={member.id}>
                    {member.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="discountAmount">{t('recurring.form.discount')}</Label>
            <Input
              id="discountAmount"
              type="number"
              min={0}
              step={1000}
              value={discountAmount || ''}
              onChange={(event) => setDiscountAmount(parseInt(event.target.value, 10) || 0)}
            />
          </div>
        </CardContent>
      </Card>

      <LineItemsForm items={lineItems} members={members} onChange={setLineItems} />

      <div className="flex gap-4">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          {submitText}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
