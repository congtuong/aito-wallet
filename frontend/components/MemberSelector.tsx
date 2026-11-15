'use client'

import { useEffect, useId, useState } from 'react'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/transactions/ui/select'
import { memberApi } from '@/lib/api'
import type { MemberResponse } from '@/components/members/types/member';
import { useLocale } from '@/components/members/context/locale-context'
import { cn } from '@/components/parts/helpers/utils'

interface MemberSelectorProps {
  tenantId: string
  value?: string
  onChange: (memberId: string) => void
  label?: string
  error?: string
}

export function MemberSelector({
  tenantId,
  value,
  onChange,
  label,
  error,
}: MemberSelectorProps) {
  const { t } = useLocale()
  const [members, setMembers] = useState<MemberResponse[]>([])
  const [isLoading, setIsLoading] = useState(true)
  // Ties the visible label to the select trigger so the control has an
  // accessible name instead of being announced as a bare combobox.
  const triggerId = useId()

  useEffect(() => {
    memberApi
      .listAll(tenantId, { archived: false })
      .then((data) => setMembers(data))
      .catch(() => {
        // Handle error silently or show toast
      })
      .finally(() => setIsLoading(false))
  }, [tenantId])

  if (isLoading) {
    return (
      <div className="space-y-2">
        {label && (
          <label htmlFor={triggerId} className="text-sm font-medium text-foreground">
            {label}
          </label>
        )}
        <Select disabled>
          <SelectTrigger id={triggerId} className="bg-background">
            <SelectValue placeholder={t('members.selector.loading')} />
          </SelectTrigger>
        </Select>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {label && (
        <label htmlFor={triggerId} className="text-sm font-medium text-foreground">
          {label}
        </label>
      )}
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger
          id={triggerId}
          className={cn(
            'bg-background',
            error && 'border-destructive ring-1 ring-destructive/40 focus:ring-destructive',
          )}
          aria-invalid={error ? true : undefined}
        >
          <SelectValue placeholder={t('members.selector.placeholder')} />
        </SelectTrigger>
        <SelectContent>
          {members.map((member) => (
            <SelectItem key={member.id} value={member.id}>
              {member.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {error && (
        <p className="text-xs font-medium text-destructive" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
