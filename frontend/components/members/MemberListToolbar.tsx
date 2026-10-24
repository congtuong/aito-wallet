"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useLocale } from "@/components/members/context/locale-context";

export type MemberFilter = "all" | "members" | "archived";

interface ChipDef {
  key: MemberFilter;
  i18nKey: string;
}

const CHIPS: ChipDef[] = [
  { key: "all", i18nKey: "members.filter.all" },
  { key: "members", i18nKey: "members.filter.members" },
  { key: "archived", i18nKey: "members.filter.archived" },
];

interface Props {
  value: MemberFilter;
  onChange: (next: MemberFilter) => void;
}

// Filter chip row above the members table. Each chip:
//
// - mirrors the URL ?filter= query so the selection is shareable and survives
//   refresh,
// - reports the change up via onChange so the parent can refetch.
//
// When the user picks "all" the param is dropped (not set to "all") so the
// default state stays clean.
export function MemberListToolbar({ value, onChange }: Props) {
  const { t } = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const handleClick = (next: MemberFilter) => {
    onChange(next);
    const params = new URLSearchParams(searchParams?.toString() ?? "");
    if (next === "all") {
      params.delete("filter");
    } else {
      params.set("filter", next);
    }
    const qs = params.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  };

  return (
    <div
      role="group"
      aria-label={t("members.filter.aria")}
      className="flex flex-wrap items-center gap-1 rounded-lg border border-border bg-muted/30 p-1 w-fit"
    >
      {CHIPS.map((chip) => {
        const active = value === chip.key;
        return (
          <button
            key={chip.key}
            type="button"
            aria-pressed={active}
            data-active={active}
            onClick={() => handleClick(chip.key)}
            className={`px-3 h-7 rounded-md text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
              active
                ? "bg-background shadow-sm text-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            {t(chip.i18nKey)}
          </button>
        );
      })}
    </div>
  );
}
