import {
  SheetHeader,
  SheetTitle,
  SheetDescription,
} from "@/components/cash-out/ui/sheet";
import { Badge } from "@/components/members/ui/badge";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import {
  getCashOutStatusColor,
  getCashOutStatusVariant,
} from "./cash-out-detail-helpers";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutDetailHeaderProps {
  cashOut: CashOutResponse;
  t: Translate;
}

/** Sheet header — title, category/creation meta and the status pill. */
export function CashOutDetailHeader({
  cashOut,
  t,
}: CashOutDetailHeaderProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    <SheetHeader className="p-0">
      <div className="animate-header flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <SheetTitle className="truncate text-2xl font-semibold tracking-tight text-foreground">
            {cashOut.title}
          </SheetTitle>
          <SheetDescription>
            {cashOut.category.charAt(0).toUpperCase() +
              cashOut.category.slice(1)}{" "}
            • {t("cashOut.detail.createdOn")}{" "}
            {new Date(cashOut.created_at).toLocaleDateString(intlLocale)}
          </SheetDescription>
        </div>
        <Badge
          className={`rounded-md ${getCashOutStatusColor(cashOut.status)}`}
          variant={getCashOutStatusVariant(cashOut.status)}
        >
          {cashOut.status.charAt(0).toUpperCase() + cashOut.status.slice(1)}
        </Badge>
      </div>
    </SheetHeader>
  );
}
