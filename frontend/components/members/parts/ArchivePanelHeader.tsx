"use client";

import { Archive as ArchiveIcon } from "lucide-react";
import {
  SidePanelHeader,
  SidePanelTitle,
  SidePanelDescription,
} from "@/components/members/ui/side-panel";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface ArchivePanelHeaderProps {
  t: Translate;
}

export function ArchivePanelHeader({ t }: ArchivePanelHeaderProps) {
  return (
    <SidePanelHeader className="p-6">
      <SidePanelTitle className="text-xl font-semibold flex items-center gap-2">
        <ArchiveIcon className="h-5 w-5 text-primary" />
        {t("members.archive.title") || "Archived members"}
      </SidePanelTitle>
      <SidePanelDescription>
        {t("members.archive.subtitle") ||
          "Soft-deleted members. Restoring brings their history back."}
      </SidePanelDescription>
    </SidePanelHeader>
  );
}
