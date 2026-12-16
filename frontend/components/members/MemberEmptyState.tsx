"use client";

import { Archive, Search, UserPlus, Users as UsersIcon } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/members/ui/button";
import { EmptyState } from "@/components/members/ui/empty-state";
import { useLocale } from "@/components/members/context/locale-context";

export type MemberEmptyVariant =
  /** Tenant has zero members (first-run). Surface the add-member CTA. */
  | "no-members"
  /** Search query or filter returned nothing. Hint to clear it. */
  | "no-matches"
  /** Every member is archived. Surface the archive panel CTA. */
  | "all-archived";

interface Props {
  variant: MemberEmptyVariant;
  tenantId: string;
  /** Open the create panel in place instead of routing to /members/new. */
  onCreate?: () => void;
  onViewArchived?: () => void;
  /** Surfaces when the user is searching so we can offer a "clear search"
   *  CTA in addition to the default copy. */
  hasActiveFilter?: boolean;
  onClearFilter?: () => void;
}

// Differentiated empty states for the members list. The variant prop
// chooses the icon, copy, and primary CTA — the parent doesn't need to
// know about translation keys. Each variant's primary action is the
// most useful next step for that state so users never see a dead end.
export function MemberEmptyState({
  variant,
  tenantId,
  onCreate,
  onViewArchived,
  hasActiveFilter,
  onClearFilter,
}: Props) {
  const { t } = useLocale();

  // Variant → copy + icon. Kept inline (no i18n key per case) so the
  // empty-state stays a single, readable surface — every variant maps
  // to a concrete user intent and the copy doesn't drift from the icon.
  if (variant === "no-members") {
    return (
      <EmptyState
        icon={<UsersIcon className="h-10 w-10" />}
        title={t("members.empty.noMembers.title")}
        body={t("members.empty.noMembers.body")}
        primaryCta={
          onCreate
            ? { label: t("members.empty.noMembers.cta"), onClick: onCreate }
            : {
                label: t("members.empty.noMembers.cta"),
                href: `/t/${tenantId}/members/new`,
              }
        }
      />
    );
  }

  if (variant === "all-archived") {
    return (
      <div className="space-y-3" data-testid="member-empty-archived">
        <EmptyState
          icon={<Archive className="h-10 w-10" />}
          title={t("members.empty.allArchived.title")}
          body={t("members.empty.allArchived.body")}
        />
        {onViewArchived ? (
          <div className="flex justify-center">
            <Button
              variant="outline"
              size="sm"
              className="h-8 rounded-md"
              onClick={onViewArchived}
              data-testid="view-archived-button"
            >
              <Archive className="mr-1.5 h-3.5 w-3.5" />
              {t("members.viewArchived")}
            </Button>
          </div>
        ) : null}
      </div>
    );
  }

  // Default + "no-matches". When a filter is active, swap the primary
  // CTA to clear the filter — that's almost always the desired next
  // step. Otherwise, fall back to the standard search copy.
  return (
    <div className="space-y-3" data-testid="member-empty-search">
      <EmptyState
        icon={<Search className="h-10 w-10" />}
        title={
          hasActiveFilter
            ? t("members.empty.noMatches.title")
            : t("members.empty.search")
        }
        body={
          hasActiveFilter ? t("members.empty.noMatches.body") : undefined
        }
      />
      <div className="flex justify-center gap-2">
        {hasActiveFilter && onClearFilter ? (
          <Button
            variant="outline"
            size="sm"
            className="h-8 rounded-md"
            onClick={onClearFilter}
            data-testid="clear-filter-button"
          >
            {t("members.empty.noMatches.clearCta")}
          </Button>
        ) : null}
        {onCreate ? (
          <Button
            variant="ghost"
            size="sm"
            className="h-8 rounded-md"
            data-testid="add-member-from-empty"
            onClick={onCreate}
          >
            <UserPlus className="mr-1.5 h-3.5 w-3.5" />
            {t("members.addMember")}
          </Button>
        ) : (
          <Link href={`/t/${tenantId}/members/new`}>
            <Button
              variant="ghost"
              size="sm"
              className="h-8 rounded-md"
              data-testid="add-member-from-empty"
            >
              <UserPlus className="mr-1.5 h-3.5 w-3.5" />
              {t("members.addMember")}
            </Button>
          </Link>
        )}
      </div>
    </div>
  );
}
