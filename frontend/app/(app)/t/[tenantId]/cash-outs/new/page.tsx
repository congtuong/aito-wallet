'use client'

import { useEffect, useState, use } from 'react'
import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { cashOutApi, memberApi } from '@/lib/api'
import type { MemberResponse, CashOutCategory, SplitType } from '@/lib/types'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { SplitForm } from '@/components/SplitForm'
import { MemberSelector } from '@/components/MemberSelector'
import { ArrowLeft, Loader2 } from 'lucide-react'

interface NewCashOutPageProps {
  params: Promise<{ tenantId: string }>
}

const CATEGORIES: CashOutCategory[] = ['booking', 'ministop', 'coaching', 'equipment', 'other']
const SPLIT_TYPES: SplitType[] = ['equal', 'custom', 'percentage']

export default function NewCashOutPage({ params }: NewCashOutPageProps) {
  const { tenantId } = use(params)
  const router = useRouter()
  const [members, setMembers] = useState<MemberResponse[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Form state
  const [title, setTitle] = useState('')
  const [category, setCategory] = useState<CashOutCategory>('booking')
  const [totalAmount, setTotalAmount] = useState('')
  const [paidById, setPaidById] = useState('')
  const [splitType, setSplitType] = useState<SplitType>('equal')
  const [participantIds, setParticipantIds] = useState<string[]>([])
  const [customSplits, setCustomSplits] = useState<Record<string, number>>({})
  const [notes, setNotes] = useState('')

  useEffect(() => {
    memberApi
      .list(tenantId)
      .then((data) => {
        setMembers(data)
        setParticipantIds(data.map((m) => m.id))
      })
      .catch(console.error)
      .finally(() => setIsLoading(false))
  }, [tenantId])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!title || !totalAmount || !paidById || participantIds.length === 0) {
      toast.error('Please fill in all required fields')
      return
    }

    const amount = parseFloat(totalAmount)
    if (isNaN(amount) || amount <= 0) {
      toast.error('Please enter a valid amount')
      return
    }

    setIsSubmitting(true)
    try {
      await cashOutApi.create(tenantId, paidById, {
        paid_by: paidById,
        title,
        category,
        total_amount: amount,
        split_type: splitType,
        participant_ids: participantIds,
        custom_splits: splitType !== 'equal' ? customSplits : null,
        notes: notes || null,
      })
      toast.success('Cash out created successfully')
      router.push(`/t/${tenantId}/cash-outs`)
    } catch (error) {
      toast.error('Failed to create cash out')
      console.error(error)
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
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => router.back()}
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div>
          <h1 className="text-3xl font-bold tracking-tight">New Cash Out</h1>
          <p className="text-muted-foreground">
            Create a new group expense
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} noValidate className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Basic Information</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="title">Title *</Label>
              <Input
                id="title"
                placeholder="e.g., Saturday court booking"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="category">Category *</Label>
              <Select value={category} onValueChange={(v) => setCategory(v as CashOutCategory)}>
                <SelectTrigger id="category">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map((cat) => (
                    <SelectItem key={cat} value={cat}>
                      {cat.charAt(0).toUpperCase() + cat.slice(1)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="amount">Total Amount (VND) *</Label>
              <Input
                id="amount"
                type="number"
                min="0"
                step="1000"
                placeholder="0"
                value={totalAmount}
                onChange={(e) => setTotalAmount(e.target.value)}
                required
              />
            </div>

            <MemberSelector
              tenantId={tenantId}
              value={paidById}
              onChange={setPaidById}
              label="Paid By *"
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Split Configuration</CardTitle>
          </CardHeader>
          <CardContent>
            <SplitForm
              splitType={splitType}
              totalAmount={parseFloat(totalAmount) || 0}
              members={members}
              customSplits={customSplits}
              onChange={(data) => {
                setSplitType(data.splitType)
                setParticipantIds(data.participantIds)
                setCustomSplits(data.customSplits || {})
              }}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Additional Notes</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              <Label htmlFor="notes">Notes (Optional)</Label>
              <Textarea
                id="notes"
                placeholder="Add any additional details..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                rows={3}
              />
            </div>
          </CardContent>
        </Card>

        <div className="flex gap-4">
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            Create Cash Out
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => router.back()}
            disabled={isSubmitting}
          >
            Cancel
          </Button>
        </div>
      </form>
    </div>
  )
}
