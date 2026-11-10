"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";

export const PORTAL_PAGE_SIZE = 6;

export function paginate<T>(
  items: T[],
  page: number,
  pageSize: number = PORTAL_PAGE_SIZE,
): { items: T[]; page: number; pages: number } {
  const pages = Math.max(1, Math.ceil(items.length / pageSize));
  const current = Math.min(Math.max(1, page), pages);
  const start = (current - 1) * pageSize;
  return {
    items: items.slice(start, start + pageSize),
    page: current,
    pages,
  };
}

export function PortalPager({
  page,
  pages,
  onPageChange,
}: {
  page: number;
  pages: number;
  onPageChange: (page: number) => void;
}) {
  const { t } = useLocale();
  if (pages <= 1) return null;

  return (
    <div className="flex items-center gap-1">
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="h-7 w-7 rounded-lg p-0"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
        aria-label={t("share.portal.previousPage")}
      >
        <ChevronLeft className="h-4 w-4" />
      </Button>
      <span className="min-w-12 text-center text-[11px] font-medium tabular-nums text-muted-foreground">
        {page} / {pages}
      </span>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="h-7 w-7 rounded-lg p-0"
        disabled={page >= pages}
        onClick={() => onPageChange(page + 1)}
        aria-label={t("share.portal.nextPage")}
      >
        <ChevronRight className="h-4 w-4" />
      </Button>
    </div>
  );
}
