"use client";

import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { useLocale } from "@/lib/locale-context";

interface Tab {
  value: string;
  label: string;
}

interface Props {
  activeTab: string;
  tabs: readonly Tab[];
  onTabChange: (value: string) => void;
}

// Tab pill switcher + search input. Stays presentational; navigation + state
// live in the parent page (URL-sync via router.replace).
export function FinanceTabs({ activeTab, tabs, onTabChange }: Props) {
  const { t } = useLocale();
  return (
    <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-4 gap-4">
      <div className="w-full overflow-x-auto pb-2 md:pb-0">
        <div className="bg-muted p-1 rounded-lg h-auto flex w-max md:w-auto">
          {tabs.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              onClick={() => onTabChange(value)}
              className={`rounded-md px-4 py-1.5 text-sm transition-colors ${
                activeTab === value
                  ? "bg-card text-foreground"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="relative w-full md:w-64">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder={t("finance.searchPlaceholder")}
          className="pl-9 h-9 rounded-lg border-border bg-card"
        />
      </div>
    </div>
  );
}
