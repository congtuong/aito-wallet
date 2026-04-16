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
import { calculateLineItemsTotal, createEmptyLineItem } from '@/lib/cash-out-helpers'
import type { CashOutLineItemCreate, MemberResponse, SplitType } from '@/lib/types'

interface LineItemsFormProps {
  items: CashOutLineItemCreate[]
  members: MemberResponse[]
  onChange: (items: CashOutLineItemCreate[]) => void
}

export function LineItemsForm({ items, members, onChange }: LineItemsFormProps) {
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
      { opacity: 1, y: 0, duration: 0.28, stagger: 0.05, ease: 'power2.out', overwrite: 'auto' },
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
      <Card>
        <CardHeader>
          <CardTitle>Chi tiết hóa đơn</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
        {items.map((item, index) => {
          const lineAmount = item.quantity * item.unit_price
          const participantCount = item.participant_ids.length

          return (
            <div key={index} className="space-y-4 rounded-xl border p-4" data-line-item-card>
              <div className="grid gap-3 md:grid-cols-[1.4fr_100px_160px_120px_40px] md:items-end">
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs">Mô tả</Label>}
                  <Input
                    placeholder="VD: Thuê sân..."
                    value={item.description}
                    onChange={(e) => updateItem(index, 'description', e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs">Số lượng</Label>}
                  <Input
                    type="number"
                    min={1}
                    value={item.quantity}
                    onChange={(e) => updateItem(index, 'quantity', parseInt(e.target.value, 10) || 1)}
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs">Đơn giá (VND)</Label>}
                  <Input
                    type="number"
                    min={0}
                    step={1000}
                    value={item.unit_price || ''}
                    onChange={(e) => updateItem(index, 'unit_price', parseInt(e.target.value, 10) || 0)}
                  />
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs">Thành tiền</Label>}
                  <div className="flex h-9 items-center text-sm font-medium">
                    {formatVnd(lineAmount)}
                  </div>
                </div>
                <div className="space-y-1">
                  {index === 0 && <Label className="text-xs">&nbsp;</Label>}
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => removeItem(index)}
                    disabled={items.length <= 1}
                    className="h-9 w-9"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-[220px_1fr] md:items-end">
                <div className="space-y-1">
                  <Label className="text-xs">Kiểu chia</Label>
                  <Select
                    value={item.split_type}
                    onValueChange={(value) => updateSplitType(index, value as SplitType)}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="equal">Chia đều</SelectItem>
                      <SelectItem value="custom">Số tiền tùy chỉnh</SelectItem>
                      <SelectItem value="percentage">Theo phần trăm</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="rounded-lg border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
                  {item.split_type === 'equal' && 'Mỗi người được chia đều phần tiền của dòng này.'}
                  {item.split_type === 'custom' && 'Nhập số tiền cụ thể cho từng người tham gia dòng này.'}
                  {item.split_type === 'percentage' && 'Nhập phần trăm của từng người. Tổng phải bằng 100%.'}
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label className="text-xs">Chia dòng này cho</Label>
                  <span className="text-xs text-muted-foreground">
                    {participantCount === 0
                      ? 'Chua chon nguoi chia'
                      : `${participantCount} thanh vien`}
                  </span>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {members.map((member) => (
                    <label
                      key={`${item.description}-${member.id}-${index}`}
                      className="flex items-center gap-2 rounded-md border px-3 py-2 text-sm"
                    >
                      <input
                        type="checkbox"
                        checked={item.participant_ids.includes(member.id)}
                        onChange={() => toggleParticipant(index, member.id)}
                        className="h-4 w-4"
                      />
                      <span className="min-w-0 flex-1 truncate">{member.name}</span>
                      {item.split_type === 'custom' && item.participant_ids.includes(member.id) && (
                        <Input
                          type="number"
                          min={0}
                          step={1000}
                          value={item.custom_amounts?.[member.id] ?? 0}
                          onClick={(event) => event.stopPropagation()}
                          onChange={(event) =>
                            updateSplitValue(
                              index,
                              'custom_amounts',
                              member.id,
                              parseInt(event.target.value, 10) || 0,
                            )
                          }
                          className="w-28"
                        />
                      )}
                      {item.split_type === 'percentage' && item.participant_ids.includes(member.id) && (
                        <Input
                          type="number"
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
                              parseInt(event.target.value, 10) || 0,
                            )
                          }
                          className="w-24"
                        />
                      )}
                    </label>
                  ))}
                </div>
                {item.split_type === 'custom' && (
                  <p className="text-xs text-muted-foreground">
                    Da phan bo: {formatVnd(item.participant_ids.reduce((sum, participantId) => sum + (item.custom_amounts?.[participantId] ?? 0), 0))}
                  </p>
                )}
                {item.split_type === 'percentage' && (
                  <p className="text-xs text-muted-foreground">
                    Tong phan tram: {item.participant_ids.reduce((sum, participantId) => sum + (item.percentages?.[participantId] ?? 0), 0)}%
                  </p>
                )}
              </div>
            </div>
          )
        })}

        <div className="flex items-center justify-between pt-4 border-t">
          <Button type="button" variant="outline" size="sm" onClick={addItem}>
            <Plus className="mr-2 h-4 w-4" />
            Thêm dòng
          </Button>
          <div className="text-lg font-semibold">
            Tổng cộng: <span className="text-primary">{formatVnd(total)}</span>
          </div>
        </div>
        </CardContent>
      </Card>
    </div>
  )
}
