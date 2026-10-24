"use client";

import { Archive as ArchiveIcon, Loader2 } from "lucide-react";
import { EmptyState } from "@/components/members/ui/empty-state";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface ArchiveLoadingStateProps {
  t: Translate;
}

export function ArchiveLoadingState({ t }: ArchiveLoadingStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 gap-3">
      <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      <p className="text-sm text-muted-foreground">
        {t("common.loading") || "Loading..."}
      </p>
    </div>
  );
}

interface ArchiveEmptyStateProps {
  t: Translate;
  hasAnyArchived: boolean;
}

export function ArchiveEmptyState({ t, hasAnyArchived }: ArchiveEmptyStateProps) {
  return (
    <EmptyState
      title={
        hasAnyArchived
          ? t("members.archive.noMatch") || "No matches."
          : t("members.archive.empty") || "No archived members."
      }
      icon={<ArchiveIcon className="h-10 w-10" />}
    />
  );
}
