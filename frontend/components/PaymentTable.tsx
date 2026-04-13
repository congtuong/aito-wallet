'use client'

import { formatVnd } from '@/lib/api'
import type { PaymentResponse, MemberResponse } from '@/lib/types'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'

interface PaymentTableProps {
  payments: PaymentResponse[]
  members: MemberResponse[]
  onVerify?: (paymentId: string) => void
}

export function PaymentTable({ payments, members, onVerify }: PaymentTableProps) {
  const getMemberName = (memberId: string) => {
    const member = members.find((m) => m.id === memberId)
    return member?.name || 'Unknown'
  }

  const getStatusVariant = (status: string) => {
    switch (status) {
      case 'verified':
        return 'default'
      case 'rejected':
        return 'destructive'
      case 'pending':
        return 'secondary'
      default:
        return 'outline'
    }
  }

  return (
    <div className="rounded-md border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Member</TableHead>
            <TableHead>Amount</TableHead>
            <TableHead>Source</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Date</TableHead>
            {onVerify && <TableHead className="text-right">Actions</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {payments.length === 0 ? (
            <TableRow>
              <TableCell colSpan={onVerify ? 6 : 5} className="text-center text-muted-foreground">
                No payments found
              </TableCell>
            </TableRow>
          ) : (
            payments.map((payment) => (
              <TableRow key={payment.id}>
                <TableCell className="font-medium">{getMemberName(payment.member_id)}</TableCell>
                <TableCell>{formatVnd(payment.amount)}</TableCell>
                <TableCell>{payment.source || '-'}</TableCell>
                <TableCell>
                  <Badge variant={getStatusVariant(payment.status)}>
                    {payment.status}
                  </Badge>
                </TableCell>
                <TableCell>
                  {new Date(payment.created_at).toLocaleDateString()}
                </TableCell>
                {onVerify && payment.status === 'pending' && (
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-2">
                      <Button size="sm" variant="default" onClick={() => onVerify(payment.id)}>
                        Verify
                      </Button>
                      <Button size="sm" variant="destructive" onClick={() => onVerify(payment.id)}>
                        Reject
                      </Button>
                    </div>
                  </TableCell>
                )}
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}
