"use client";

import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { useLocale } from "@/lib/locale-context";

export interface FinanceTab {
  value: string;
  label: string;
}

interface Props {
  activeTab: string;
  primary: readonly FinanceTab[];
  tools?: readonly FinanceTab[];
  onTabChange: (value: string) => void;
}

// Tab pill switcher + search input. Stays presentational; navigation + state
// live in the parent page (URL-sync via router.replace).
//
// Primary tabs are the main data views; `tools` are demoted workflows (recurring,
// settle) shown to the right with a visual divider + "Tools" label so the
// primary row stays scannable.
export function FinanceTabs({ activeTab, primary, tools, onTabChange }: Props) {
  const { t } = useLocale();
  const renderPill = ({ value, label }: FinanceTab) => (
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
  );

  return (
    <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-4 gap-4">
      <div className="w-full overflow-x-auto pb-2 md:pb-0">
        <div className="flex items-center gap-2">
          <div className="bg-muted p-1 rounded-lg h-auto flex w-max md:w-auto">
            {primary.map(renderPill)}
          </div>
          {tools && tools.length > 0 && (
            <>
              <span className="hidden md:inline-block h-5 w-px bg-border" />
              <div className="bg-muted/60 p-1 rounded-lg h-auto flex w-max md:w-auto">
                {tools.map(renderPill)}
              </div>
              <span className="hidden md:inline-block text-[10px] uppercase tracking-wider text-muted-foreground">
                {t("finance.tabs.tools")}
              </span>
            </>
          )}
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
