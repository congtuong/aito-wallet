"use client";

import { useLocale } from "@/components/members/context/locale-context";

export interface FinanceTab {
  value: string;
  label: string;
}

interface Props {
  activeTab: string;
  tabs: readonly FinanceTab[];
  onTabChange: (value: string) => void;
}

// Tab pill switcher. Stays presentational; navigation + state live in the
// parent page (URL-sync via router.replace).
export function FinanceTabs({ activeTab, tabs, onTabChange }: Props) {
  const { t } = useLocale();
  return (
    <div className="mb-4">
      <div className="w-full overflow-x-auto pb-2">
        <div className="bg-muted p-1 rounded-lg h-auto flex w-max md:w-auto">
          {tabs.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              onClick={() => onTabChange(value)}
              className={`rounded-md px-4 py-1.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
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
    </div>
  );
}
