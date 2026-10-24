"use client";

import { Search as SearchIcon } from "lucide-react";
import { Input } from "@/components/settings/ui/input";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface ArchiveSearchInputProps {
  t: Translate;
  value: string;
  onChange: (value: string) => void;
}

export function ArchiveSearchInput({
  t,
  value,
  onChange,
}: ArchiveSearchInputProps) {
  return (
    <div className="relative">
      <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
      <Input
        aria-label={t("members.archive.search") || "Search by name"}
        placeholder={t("members.archive.search") || "Search by name"}
        className="pl-9 h-9 rounded-md"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
