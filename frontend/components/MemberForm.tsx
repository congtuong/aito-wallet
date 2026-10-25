'use client'

import { useState } from 'react'
import type { MemberCreate, MemberUpdate } from '@/components/members/types/member';
import type { MemberRole } from '@/lib/types/enums';
import { Button } from '@/components/members/ui/button'
import { Input } from '@/components/settings/ui/input'
import { Label } from '@/components/settings/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/transactions/ui/select'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/cash-out/ui/card'
import { Loader2 } from 'lucide-react'
import { useLocale } from '@/components/members/context/locale-context'

interface MemberFormProps {
  initialData: MemberCreate | MemberUpdate
  title: string
  submitLabel: string
  onSubmit: (data: MemberCreate | MemberUpdate) => Promise<void>
  onCancel: () => void
}

const ROLES: MemberRole[] = ['owner', 'admin', 'member', 'guest']

export function MemberForm({
  initialData,
  title,
  submitLabel,
  onSubmit,
  onCancel,
}: MemberFormProps) {
  const { t } = useLocale()
  const [isSubmitting, setIsSubmitting] = useState(false)
  // The phone is the member's identifier — what they type at the group's
  // portal link. A member without one cannot sign in at all, so the form
  // refuses to save without it.
  const [phoneError, setPhoneError] = useState(false)
  const [formData, setFormData] = useState<MemberCreate>({
    name: initialData.name ?? '',
    phone: initialData.phone ?? '',
    role: initialData.role ?? 'member',
  })

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    if (!formData.name.trim()) {
      return
    }

    const phone = formData.phone.trim()
    if (!phone) {
      setPhoneError(true)
      return
    }
    setPhoneError(false)

    setIsSubmitting(true)
    try {
      await onSubmit({
        ...formData,
        phone,
      })
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Card className="max-w-5xl bg-card">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="name">{t('members.form.name')} *</Label>
            <Input
              id="name"
              placeholder={t('members.form.namePlaceholder')}
              value={formData.name}
              onChange={(event) => setFormData({ ...formData, name: event.target.value })}
              disabled={isSubmitting}
              required
              className="bg-background"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="phone">{t('members.form.phone')} *</Label>
            <Input
              id="phone"
              type="tel"
              inputMode="tel"
              placeholder={t('members.form.phonePlaceholder')}
              value={formData.phone}
              onChange={(event) => {
                setFormData({ ...formData, phone: event.target.value })
                if (phoneError) setPhoneError(false)
              }}
              disabled={isSubmitting}
              required
              aria-invalid={phoneError}
              aria-describedby={phoneError ? 'member-phone-error' : undefined}
              className="bg-background"
            />
            {phoneError ? (
              <p id="member-phone-error" className="text-xs text-destructive">
                {t('members.form.phoneRequired')}
              </p>
            ) : null}
          </div>

          <div className="space-y-2">
            <Label htmlFor="role">{t('members.form.role')}</Label>
            <Select
              value={formData.role}
              onValueChange={(value) => setFormData({ ...formData, role: value as MemberRole })}
              disabled={isSubmitting}
            >
              <SelectTrigger id="role" className="bg-background">
                <SelectValue placeholder={t('members.form.rolePlaceholder')} />
              </SelectTrigger>
              <SelectContent>
                {ROLES.map((role) => (
                  <SelectItem key={role} value={role}>
                    {t(`members.role.${role}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center gap-4">
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  {t('members.form.saving')}
                </>
              ) : (
                submitLabel
              )}
            </Button>
            <Button type="button" variant="outline" onClick={onCancel} disabled={isSubmitting}>
              {t('members.form.cancel')}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
