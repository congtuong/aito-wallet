"use client"

import { useState, useEffect } from "react"
import { toast } from "sonner"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { BankConfigCreate, BankConfigResponse, BankOption } from "@/lib/types"
import { BankSelector } from "./BankSelector"

interface BankConfigFormProps {
  onSubmit: (data: BankConfigCreate) => Promise<void>
  initialData?: BankConfigResponse
  bankList: BankOption[]
  onCancel?: () => void
}

export function BankConfigForm({
  onSubmit,
  initialData,
  bankList,
  onCancel,
}: BankConfigFormProps) {
  const [bankBin, setBankBin] = useState(initialData?.bank_bin ?? "")
  const [accountNumber, setAccountNumber] = useState(initialData?.bank_account_number ?? "")
  const [accountName, setAccountName] = useState(initialData?.bank_account_name ?? "")
  const [label, setLabel] = useState(initialData?.label ?? "")
  const [isDefault, setIsDefault] = useState(initialData?.is_default ?? false)
  const [loading, setLoading] = useState(false)

  const handleBankSelect = (bank: BankOption) => {
    setBankBin(bank.bin)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!bankBin || !accountNumber || !accountName) {
      toast.error("Vui lòng điền đầy đủ thông tin bắt buộc")
      return
    }
    setLoading(true)
    try {
      await onSubmit({
        bank_bin: bankBin,
        bank_account_number: accountNumber,
        bank_account_name: accountName,
        label: label || undefined,
        is_default: isDefault,
      })
    } catch (error) {
      console.error(error)
      toast.error("Lưu cấu hình thất bại")
    } finally {
      setLoading(false)
    }
  }


  return (
    <Card>
      <CardHeader>
        <CardTitle>{initialData ? "Cập nhật tài khoản ngân hàng" : "Thêm tài khoản ngân hàng"}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Bank selector */}
          <BankSelector
            value={bankBin}
            bankList={bankList}
            onChange={handleBankSelect}
            required
            label="Ngân hàng *"
          />

          <div className="space-y-2">
            <Label>Số tài khoản *</Label>
            <Input
              value={accountNumber}
              onChange={(e) => setAccountNumber(e.target.value)}
              placeholder="Nhập số tài khoản"
              required
            />
          </div>

          <div className="space-y-2">
            <Label>Tên chủ tài khoản *</Label>
            <Input
              value={accountName}
              onChange={(e) => setAccountName(e.target.value)}
              placeholder="Nhập tên chủ tài khoản"
              required
            />
          </div>

          <div className="space-y-2">
            <Label>Nhãn</Label>
            <Input
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="VD: Tài khoản chính"
            />
          </div>

          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="isDefault"
              checked={isDefault}
              onChange={(e) => setIsDefault(e.target.checked)}
              className="rounded"
            />
            <Label htmlFor="isDefault">Đặt làm mặc định</Label>
          </div>

          <div className="flex gap-2">
            <Button type="submit" className="flex-1" disabled={loading || !bankBin || !accountNumber || !accountName}>
              {loading ? "Đang lưu..." : initialData ? "Cập nhật" : "Thêm tài khoản"}
            </Button>
            {onCancel && (
              <Button type="button" variant="outline" onClick={onCancel} disabled={loading}>
                Hủy
              </Button>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
