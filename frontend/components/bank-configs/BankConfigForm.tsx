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
      toast.error("Please fill in all required fields")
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
      toast.error("Failed to save configuration")
    } finally {
      setLoading(false)
    }
  }


  return (
    <Card>
      <CardHeader>
        <CardTitle>{initialData ? "Update bank account" : "Add bank account"}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Bank selector */}
          <BankSelector
            value={bankBin}
            bankList={bankList}
            onChange={handleBankSelect}
            required
            label="Bank"
          />

          <div className="space-y-2">
            <Label htmlFor="accountNumber">Account number *</Label>
            <Input
              id="accountNumber"
              value={accountNumber}
              onChange={(e) => setAccountNumber(e.target.value)}
              placeholder="Enter account number"
              required
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="accountName">Account name *</Label>
            <Input
              id="accountName"
              value={accountName}
              onChange={(e) => setAccountName(e.target.value)}
              placeholder="Enter account name"
              required
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="label">Label</Label>
            <Input
              id="label"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="e.g. Primary account"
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
            <Label htmlFor="isDefault">Set as default</Label>
          </div>

          <div className="flex gap-2">
            <Button type="submit" className="flex-1" disabled={loading || !bankBin || !accountNumber || !accountName}>
              {loading ? "Saving..." : initialData ? "Update" : "Add account"}
            </Button>
            {onCancel && (
              <Button type="button" variant="outline" onClick={onCancel} disabled={loading}>
                Cancel
              </Button>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
