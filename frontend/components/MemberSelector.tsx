'use client'

import { useEffect, useState } from 'react'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { memberApi } from '@/lib/api'
import type { MemberResponse } from '@/lib/types'

interface MemberSelectorProps {
  tenantId: string
  value?: string
  onChange: (memberId: string) => void
  label?: string
}

export function MemberSelector({
  tenantId,
  value,
  onChange,
  label,
}: MemberSelectorProps) {
  const [members, setMembers] = useState<MemberResponse[]>([])
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    memberApi
      .list(tenantId)
      .then((data) => setMembers(data.items))
      .catch(() => {
        // Handle error silently or show toast
      })
      .finally(() => setIsLoading(false))
  }, [tenantId])

  if (isLoading) {
    return (
      <div className="space-y-2">
        {label && <label className="text-sm font-medium">{label}</label>}
        <Select disabled>
          <SelectTrigger>
            <SelectValue placeholder="Loading members..." />
          </SelectTrigger>
        </Select>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {label && <label className="text-sm font-medium">{label}</label>}
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger>
          <SelectValue placeholder="Select a member" />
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
  )
}
