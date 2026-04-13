'use client'

import { useState, useMemo } from 'react'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { formatVnd } from '@/lib/api'
import type { MemberResponse, SplitType } from '@/lib/types'

interface SplitFormProps {
  splitType: SplitType
  totalAmount: number
  members: MemberResponse[]
  customSplits?: Record<string, number>
  onChange: (splits: {
    splitType: SplitType
    participantIds: string[]
    customSplits?: Record<string, number> | null
  }) => void
}

export function SplitForm({
  splitType,
  totalAmount,
  members,
  customSplits = {},
  onChange,
}: SplitFormProps) {
  const [selectedIds, setSelectedIds] = useState<string[]>(members.map((m) => m.id))
  const [customAmounts, setCustomAmounts] = useState<Record<string, string>>(() =>
    Object.fromEntries(members.map((m) => [m.id, customSplits[m.id]?.toString() || '']))
  )
  const [percentages, setPercentages] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      members.map((m) => [
        m.id,
        customSplits[m.id] ? ((customSplits[m.id]! / totalAmount) * 100).toFixed(1) : '',
      ])
    )
  )

  const selectedMembers = members.filter((m) => selectedIds.includes(m.id))
  const equalShare = selectedMembers.length > 0 ? totalAmount / selectedMembers.length : 0

  // Validate percentage sums to 100
  const percentageTotal = useMemo(() => {
    return selectedMembers.reduce((sum, member) => {
      const pct = parseFloat(percentages[member.id] || '0')
      return sum + (isNaN(pct) ? 0 : pct)
    }, 0)
  }, [percentages, selectedMembers])

  const isValidPercentage = Math.abs(percentageTotal - 100) < 0.01

  const handleSplitTypeChange = (newType: SplitType) => {
    let splits: Record<string, number> | null = null

    if (newType === 'custom') {
      splits = Object.fromEntries(
        selectedMembers.map((m) => [m.id, parseFloat(customAmounts[m.id] || '0') || 0])
      )
    } else if (newType === 'percentage') {
      splits = Object.fromEntries(
        selectedMembers.map((m) => [
          m.id,
          (parseFloat(percentages[m.id] || '0') / 100) * totalAmount,
        ])
      )
    }

    onChange({
      splitType: newType,
      participantIds: selectedIds,
      customSplits: splits,
    })
  }

  const handleCustomAmountChange = (memberId: string, value: string) => {
    setCustomAmounts((prev) => ({ ...prev, [memberId]: value }))
  }

  const handlePercentageChange = (memberId: string, value: string) => {
    setPercentages((prev) => ({ ...prev, [memberId]: value }))
  }

  const handleMemberToggle = (memberId: string) => {
    const newSelectedIds = selectedIds.includes(memberId)
      ? selectedIds.filter((id) => id !== memberId)
      : [...selectedIds, memberId]

    setSelectedIds(newSelectedIds)

    // Recalculate for equal split
    if (splitType === 'equal') {
      onChange({
        splitType,
        participantIds: newSelectedIds,
      })
    }
  }

  return (
    <div className="space-y-4">
      <Tabs value={splitType} onValueChange={(v) => handleSplitTypeChange(v as SplitType)}>
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="equal">Equal Split</TabsTrigger>
          <TabsTrigger value="custom">Custom Amount</TabsTrigger>
          <TabsTrigger value="percentage">Percentage</TabsTrigger>
        </TabsList>

        <TabsContent value="equal" className="space-y-4">
          <div className="text-sm text-muted-foreground">
            <p>Total: {formatVnd(totalAmount)}</p>
            <p>Each person pays: {formatVnd(equalShare)}</p>
          </div>

          <div className="space-y-2">
            <Label>Participants</Label>
            {members.map((member) => (
              <div key={member.id} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id={`equal-${member.id}`}
                  checked={selectedIds.includes(member.id)}
                  onChange={() => handleMemberToggle(member.id)}
                  className="h-4 w-4"
                />
                <label htmlFor={`equal-${member.id}`} className="text-sm flex-1">
                  {member.name}
                </label>
                {selectedIds.includes(member.id) && (
                  <span className="text-sm font-medium">{formatVnd(equalShare)}</span>
                )}
              </div>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="custom" className="space-y-4">
          <div className="text-sm text-muted-foreground">
            <p>Total: {formatVnd(totalAmount)}</p>
          </div>

          <div className="space-y-2">
            <Label>Custom Amounts</Label>
            {members.map((member) => {
              const amount = parseFloat(customAmounts[member.id] || '0') || 0
              return (
                <div key={member.id} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id={`custom-${member.id}`}
                    checked={selectedIds.includes(member.id)}
                    onChange={() => handleMemberToggle(member.id)}
                    className="h-4 w-4"
                  />
                  <label htmlFor={`custom-${member.id}`} className="text-sm flex-1">
                    {member.name}
                  </label>
                  <Input
                    type="number"
                    placeholder="Amount"
                    value={customAmounts[member.id]}
                    onChange={(e) => handleCustomAmountChange(member.id, e.target.value)}
                    disabled={!selectedIds.includes(member.id)}
                    className="w-32"
                  />
                  {selectedIds.includes(member.id) && amount > 0 && (
                    <span className="text-sm font-medium">{formatVnd(amount)}</span>
                  )}
                </div>
              )
            })}
          </div>

          <div className="text-sm">
            <span className={selectedIds.length > 0 ? 'text-foreground' : 'text-muted-foreground'}>
              Sum: {formatVnd(
                selectedMembers.reduce(
                  (sum, m) => sum + (parseFloat(customAmounts[m.id] || '0') || 0),
                  0
                )
              )}
            </span>
            {Math.abs(
              selectedMembers.reduce((sum, m) => sum + (parseFloat(customAmounts[m.id] || '0') || 0), 0) -
                totalAmount
            ) > 1 && (
              <span className="text-destructive ml-2">
                (should equal {formatVnd(totalAmount)})
              </span>
            )}
          </div>
        </TabsContent>

        <TabsContent value="percentage" className="space-y-4">
          <div className="text-sm text-muted-foreground">
            <p>Total: {formatVnd(totalAmount)}</p>
          </div>

          <div className="space-y-2">
            <Label>Percentages (must sum to 100%)</Label>
            {members.map((member) => {
              const pct = parseFloat(percentages[member.id] || '0') || 0
              const amount = (pct / 100) * totalAmount
              return (
                <div key={member.id} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id={`pct-${member.id}`}
                    checked={selectedIds.includes(member.id)}
                    onChange={() => handleMemberToggle(member.id)}
                    className="h-4 w-4"
                  />
                  <label htmlFor={`pct-${member.id}`} className="text-sm flex-1">
                    {member.name}
                  </label>
                  <div className="flex items-center gap-2">
                    <Input
                      type="number"
                      step="0.1"
                      placeholder="0"
                      value={percentages[member.id]}
                      onChange={(e) => handlePercentageChange(member.id, e.target.value)}
                      disabled={!selectedIds.includes(member.id)}
                      className="w-20"
                    />
                    <span className="text-sm">%</span>
                  </div>
                  {selectedIds.includes(member.id) && pct > 0 && (
                    <span className="text-sm font-medium">{formatVnd(amount)}</span>
                  )}
                </div>
              )
            })}
          </div>

          <div className={`text-sm ${isValidPercentage ? 'text-green-600' : 'text-destructive'}`}>
            Total: {percentageTotal.toFixed(1)}%
            {!isValidPercentage && ' (must equal 100%)'}
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}
