'use client'

import { useState } from 'react'
import { toast } from 'sonner'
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
import { Loader2, ShieldCheck } from 'lucide-react'
import { useLocale } from '@/components/members/context/locale-context'

interface MemberFormProps {
  initialData: MemberCreate | MemberUpdate
  title: string
  /** Optional line under the sheet title. */
  subtitle?: string
  /** Optional overline above the sheet title. */
  eyebrow?: string
  submitLabel: string
  onSubmit: (data: MemberCreate | MemberUpdate) => Promise<void>
  onCancel: () => void
  /** The caller's role in this tenant. Granting `owner` is owner-only, so
   *  the option is hidden unless the caller is an owner (the backend
   *  enforces the same rule). */
  actorRole?: string | null
}

const ROLES: MemberRole[] = ['owner', 'admin', 'member', 'guest']

/**
 * Member create/edit form, rendered inside the shared `SidePanel`.
 *
 * Layout mirrors the event sheet: a hero header, a scrollable body with the
 * fields (and a short sign-in explainer on wide screens), and a sticky
 * footer. The old version was a `Card` dropped into a plain `SlideOver`,
 * which left the submit buttons below the fold with no way to scroll to
 * them.
 */
export function MemberForm({
  initialData,
  title,
  subtitle,
  eyebrow,
  submitLabel,
  onSubmit,
  onCancel,
  actorRole,
}: MemberFormProps) {
  const { t } = useLocale()
  // `owner` is an ownership grant: only an owner may hand it out.
  const assignableRoles = ROLES.filter(
    (role) => role !== 'owner' || actorRole === 'owner',
  )
  const [isSubmitting, setIsSubmitting] = useState(false)
  // Phone OR email identifies the member at the group's portal link.
  // Either is enough; both are optional individually.
  const [contactError, setContactError] = useState(false)
  const [formData, setFormData] = useState<MemberCreate>({
    name: initialData.name ?? '',
    phone: initialData.phone ?? '',
    email: initialData.email ?? '',
    role: initialData.role ?? 'member',
  })

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    if (!formData.name.trim()) {
      return
    }

    const phone = formData.phone?.trim() ?? ''
    const email = formData.email?.trim() ?? ''
    if (!phone && !email) {
      setContactError(true)
      return
    }
    setContactError(false)

    setIsSubmitting(true)
    try {
      await onSubmit({
        ...formData,
        phone: phone || undefined,
        email: email || undefined,
      })
    } catch (error) {
      // The backend explains refusals (owner-only role, duplicate phone,
      // rate limits). Swallowing them left the panel stuck with no clue.
      toast.error(
        error instanceof Error && error.message
          ? error.message
          : t('members.form.saveFailed'),
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex h-full min-h-0 flex-col">
      {/* Hero */}
      <div className="shrink-0 border-b border-border bg-gradient-to-br from-muted/40 to-transparent p-5 pb-4">
        <p className="text-xs font-medium text-muted-foreground">
          {eyebrow ?? t('members.title')}
        </p>
        <h3 className="mt-1 font-heading text-xl font-semibold text-foreground">
          {title}
        </h3>
        {subtitle ? (
          <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>
        ) : null}
      </div>

      {/* Body */}
      <div className="min-h-0 flex-1 overflow-y-auto p-5 lg:p-6">
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            <div className="space-y-2">
              <Label htmlFor="name">{t('members.form.name')} *</Label>
              <Input
                id="name"
                placeholder={t('members.form.namePlaceholder')}
                value={formData.name}
                onChange={(event) =>
                  setFormData({ ...formData, name: event.target.value })
                }
                disabled={isSubmitting}
                required
                className="bg-background"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="phone">{t('members.form.phone')}</Label>
              <Input
                id="phone"
                type="tel"
                inputMode="tel"
                placeholder={t('members.form.phonePlaceholder')}
                value={formData.phone}
                onChange={(event) => {
                  setFormData({ ...formData, phone: event.target.value })
                  if (contactError) setContactError(false)
                }}
                disabled={isSubmitting}
                aria-invalid={contactError}
                aria-describedby={contactError ? 'member-contact-error' : undefined}
                className="bg-background"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="email">{t('members.form.email')}</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                placeholder={t('members.form.emailPlaceholder')}
                value={formData.email ?? ''}
                onChange={(event) => {
                  setFormData({ ...formData, email: event.target.value })
                  if (contactError) setContactError(false)
                }}
                disabled={isSubmitting}
                aria-invalid={contactError}
                aria-describedby={contactError ? 'member-contact-error' : undefined}
                className="bg-background"
              />
            </div>

            {contactError ? (
              <p id="member-contact-error" className="text-xs text-destructive">
                {t('members.form.identityRequired')}
              </p>
            ) : null}

            <div className="space-y-2">
              <Label htmlFor="role">{t('members.form.role')}</Label>
              <Select
                value={formData.role}
                onValueChange={(value) =>
                  setFormData({ ...formData, role: value as MemberRole })
                }
                disabled={isSubmitting}
              >
                <SelectTrigger id="role" className="bg-background">
                  <SelectValue placeholder={t('members.form.rolePlaceholder')} />
                </SelectTrigger>
                <SelectContent>
                  {assignableRoles.map((role) => (
                    <SelectItem key={role} value={role}>
                      {t(`members.role.${role}`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          {/* Sign-in explainer — mirrors the event sheet's side column. */}
          <aside className="lg:col-span-1">
            <div className="space-y-2 rounded-xl border border-dashed border-border bg-background/40 p-4">
              <div className="flex items-center gap-2 text-xs font-medium text-foreground/80">
                <ShieldCheck className="h-4 w-4 text-primary" />
                {t('members.form.helpTitle')}
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {t('members.form.helpBody')}
              </p>
            </div>
          </aside>
        </div>
      </div>

      {/* Sticky footer */}
      <div className="flex shrink-0 items-center justify-end gap-2 border-t border-border bg-card/95 px-5 py-3 supports-[backdrop-filter]:bg-card/70 supports-[backdrop-filter]:backdrop-blur-md">
        <Button
          type="button"
          variant="ghost"
          onClick={onCancel}
          disabled={isSubmitting}
          size="sm"
          className="h-9"
        >
          {t('members.form.cancel')}
        </Button>
        <Button
          type="submit"
          disabled={isSubmitting}
          size="sm"
          className="h-9 px-4"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              {t('members.form.saving')}
            </>
          ) : (
            submitLabel
          )}
        </Button>
      </div>
    </form>
  )
}
