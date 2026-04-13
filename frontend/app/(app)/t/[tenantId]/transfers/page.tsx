'use client'

import { use, useEffect, useState } from 'react'
import { toast } from 'sonner'
import { transferApi, memberApi, formatVnd } from '@/lib/api'
import type { TransferResponse, MemberResponse } from '@/lib/types'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Loader2, Trash2 } from 'lucide-react'

export default function TransfersPage({
  params,
}: {
  params: Promise<{ tenantId: string }>
}) {
  const { tenantId } = use(params)

  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [transfers, setTransfers] = useState<TransferResponse[]>([])
  const [members, setMembers] = useState<MemberResponse[]>([])
  const [memberMap, setMemberMap] = useState<Map<string, MemberResponse>>(new Map())

  // Form state
  const [fromMemberId, setFromMemberId] = useState('')
  const [toMemberId, setToMemberId] = useState('')
  const [amount, setAmount] = useState('')
  const [description, setDescription] = useState('')

  useEffect(() => {
    Promise.all([
      transferApi.list(tenantId),
      memberApi.list(tenantId),
    ])
      .then(([transfersData, membersData]) => {
        setTransfers(transfersData)
        setMembers(membersData)
        const map = new Map(membersData.map(m => [m.id, m]))
        setMemberMap(map)
      })
      .catch(() => {
        toast.error('Failed to load data')
      })
      .finally(() => setIsLoading(false))
  }, [tenantId])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!fromMemberId || !toMemberId || !amount) {
      toast.error('Please fill in all required fields')
      return
    }

    if (fromMemberId === toMemberId) {
      toast.error('From and To members cannot be the same')
      return
    }

    const amountNum = parseFloat(amount)
    if (isNaN(amountNum) || amountNum <= 0) {
      toast.error('Please enter a valid amount')
      return
    }

    setIsSubmitting(true)
    try {
      const newTransfer = await transferApi.create(tenantId, {
        from_member_id: fromMemberId,
        to_member_id: toMemberId,
        amount: amountNum,
        description: description || null,
      })
      setTransfers([newTransfer, ...transfers])
      toast.success('Transfer created successfully')

      // Reset form
      setFromMemberId('')
      setToMemberId('')
      setAmount('')
      setDescription('')
    } catch (error) {
      toast.error('Failed to create transfer')
      console.error(error)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleDelete = async (transferId: string) => {
    if (!confirm('Are you sure you want to delete this transfer?')) return

    try {
      await transferApi.delete(tenantId, transferId)
      setTransfers(transfers.filter(t => t.id !== transferId))
      toast.success('Transfer deleted')
    } catch (error) {
      toast.error('Failed to delete transfer')
      console.error(error)
    }
  }

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Transfers</h1>
        <p className="text-muted-foreground">
          Manage transfers between members
        </p>
      </div>

      {/* Creation Form */}
      <Card>
        <CardHeader>
          <CardTitle>Create Transfer</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="from">From Member *</Label>
                <Select value={fromMemberId} onValueChange={setFromMemberId}>
                  <SelectTrigger id="from">
                    <SelectValue placeholder="Select member" />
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
                <Label htmlFor="to">To Member *</Label>
                <Select value={toMemberId} onValueChange={setToMemberId}>
                  <SelectTrigger id="to">
                    <SelectValue placeholder="Select member" />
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
            </div>

            <div className="space-y-2">
              <Label htmlFor="amount">Amount (VND) *</Label>
              <Input
                id="amount"
                type="number"
                min="0"
                step="1000"
                placeholder="0"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                required
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Input
                id="description"
                placeholder="Optional description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>

            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Create Transfer
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Transfers Table */}
      <Card>
        <CardHeader>
          <CardTitle>Transfer History</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>From</TableHead>
                <TableHead>To</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                <TableHead>Description</TableHead>
                <TableHead>Date</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {transfers.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6} className="h-24 text-center text-muted-foreground">
                    No transfers found
                  </TableCell>
                </TableRow>
              ) : (
                transfers.map((transfer) => {
                  const fromMember = memberMap.get(transfer.from_member_id)
                  const toMember = memberMap.get(transfer.to_member_id)
                  return (
                    <TableRow key={transfer.id}>
                      <TableCell>{fromMember?.name || transfer.from_member_id}</TableCell>
                      <TableCell>{toMember?.name || transfer.to_member_id}</TableCell>
                      <TableCell className="text-right">{formatVnd(transfer.amount)}</TableCell>
                      <TableCell>{transfer.description || '-'}</TableCell>
                      <TableCell>{new Date(transfer.created_at).toLocaleDateString()}</TableCell>
                      <TableCell className="text-right">
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => handleDelete(transfer.id)}
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  )
                })
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}
