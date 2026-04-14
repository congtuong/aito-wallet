'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Plus, Trash2 } from 'lucide-react'
import { formatVnd, calculateLineItemsTotal } from '@/lib/api'
import type { CashOutLineItemCreate } from '@/lib/types'

interface LineItemsFormProps {
  items: CashOutLineItemCreate[]
  onChange: (items: CashOutLineItemCreate[]) => void
}

export function LineItemsForm({ items, onChange }: LineItemsFormProps) {
  const total = calculateLineItemsTotal(items)

  const updateItem = (index: number, field: keyof CashOutLineItemCreate, value: string | number) => {
    const updated = items.map((item, i) =>
      i === index ? { ...item, [field]: value } : item
    )
    onChange(updated)
  }

  const addItem = () => {
    onChange([...items, { description: '', quantity: 1, unit_price: 0 }])
  }

  const removeItem = (index: number) => {
    if (items.length <= 1) return
    onChange(items.filter((_, i) => i !== index))
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Chi tiết hóa đơn</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {items.map((item, index) => {
          const lineAmount = item.quantity * item.unit_price
          return (
            <div key={index} className="grid grid-cols-[1fr_80px_120px_120px_40px] gap-2 items-end">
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
                  onChange={(e) => updateItem(index, 'quantity', parseInt(e.target.value) || 1)}
                />
              </div>
              <div className="space-y-1">
                {index === 0 && <Label className="text-xs">Đơn giá (VND)</Label>}
                <Input
                  type="number"
                  min={0}
                  step={1000}
                  value={item.unit_price || ''}
                  onChange={(e) => updateItem(index, 'unit_price', parseInt(e.target.value) || 0)}
                />
              </div>
              <div className="space-y-1">
                {index === 0 && <Label className="text-xs">Thành tiền</Label>}
                <div className="h-9 flex items-center text-sm font-medium">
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
  )
}
