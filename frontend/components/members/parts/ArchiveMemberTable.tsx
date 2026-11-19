"use client";

import { RotateCcw } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/members/ui/table";
import type { MemberResponse } from "@/components/members/types/member";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface ArchiveMemberTableProps {
  t: Translate;
  members: MemberResponse[];
  onRestore: (member: MemberResponse) => void;
}

export function ArchiveMemberTable({
  t,
  members,
  onRestore,
}: ArchiveMemberTableProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    // Four columns (name, archived at, reason, restore) need ~560px; below
    // that the panel scrolls the table rather than crushing the date column.
    <div className="w-full overflow-x-auto">
      <Table className="min-w-[34rem]">
      <TableHeader className="bg-muted sticky top-0 z-10">
        <TableRow className="border-none">
          <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground">
            {t("members.archive.name") || "Name"}
          </TableHead>
          <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground">
            {t("members.archive.archivedAt") || "Archived at"}
          </TableHead>
          <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground">
            {t("members.archive.reason") || "Reason"}
          </TableHead>
          <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground text-right">
            {t("members.table.actions") || "Actions"}
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {members.map((m) => (
          <TableRow key={m.id} className="border-border/40">
            <TableCell className="px-4 py-2 font-medium">
              {m.name}
            </TableCell>
            <TableCell className="px-4 py-2 text-xs text-muted-foreground">
              {m.archived_at
                ? new Date(m.archived_at).toLocaleDateString(intlLocale)
                : "-"}
            </TableCell>
            <TableCell className="px-4 py-2 text-xs text-muted-foreground">
              {m.archived_reason || "-"}
            </TableCell>
            <TableCell className="px-4 py-2 text-right">
              <Button
                variant="outline"
                size="sm"
                className="h-7 rounded-md"
                onClick={() => onRestore(m)}
              >
                <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                {t("members.archive.restore") || "Restore"}
              </Button>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
      </Table>
    </div>
  );
}
