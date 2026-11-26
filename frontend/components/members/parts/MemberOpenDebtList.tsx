"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronRight, ExternalLink, Mail, Receipt } from "lucide-react";

import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { EmptyState } from "@/components/members/ui/empty-state";
import { formatVnd } from "@/lib/api/format";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { statusPresentation } from "@/components/finance/helpers/finance-status";
import { cashOutHref } from "@/components/members/helpers/expense-link";

import type { OpenDebtGroup } from "./member-overview";

interface MemberOpenDebtListProps {
  tenantId: string;
  groups: OpenDebtGroup[];
  /** True when the caller may act as the creditor for this debt. */
  canRequestPayment?: (group: OpenDebtGroup) => boolean;
  /** Opens the QR flow for this debt, which can email the debtor. */
  onRequestPayment?: (group: OpenDebtGroup) => void;
}

/**
 * Every unfinished transfer, grouped by counterparty and sorted by the
 * remaining amount. Each row names the expense it was split from (linked to
 * the finance page's detail sheet), its status, and exactly how much has
 * been paid — pending, partially paid, and in-review all read differently.
 */
export function MemberOpenDebtList({
  tenantId,
  groups,
  canRequestPayment,
  onRequestPayment,
}: MemberOpenDebtListProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  if (groups.length === 0) {
    return (
      <Card className="rounded-xl border-border bg-card">
        <CardContent className="p-3">
          <EmptyState
            title={t("members.detail.transfers.empty")}
            icon={<Receipt className="h-10 w-10" />}
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card
      className="rounded-xl border-border bg-card"
      data-testid="member-open-transfers"
    >
      <CardContent className="p-0 divide-y divide-border">
        {groups.map((group) => {
          const key = `${group.direction}:${group.counterpartyId}`;
          const isOpen = expanded[key] ?? true;
          const tone =
            group.direction === "owe"
              ? "text-destructive"
              : "text-emerald-600 dark:text-emerald-400";
          const sign = group.direction === "owe" ? "-" : "+";

          return (
            <div key={key}>
              <button
                type="button"
                className="flex w-full items-center justify-between gap-3 p-3 text-left hover:bg-muted/30"
                onClick={() =>
                  setExpanded((current) => ({ ...current, [key]: !isOpen }))
                }
                aria-expanded={isOpen}
              >
                <div className="flex min-w-0 items-center gap-2">
                  {isOpen ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                  )}
                  <div className="min-w-0">
                    <p className="truncate font-medium">{group.counterpartyName}</p>
                    <p className="text-xs text-muted-foreground">
                      {group.direction === "owe"
                        ? t("members.detail.kpi.owe")
                        : t("members.detail.kpi.receive")}
                      {" · "}
                      {t(
                        group.transfers.length === 1
                          ? "members.detail.transfers.countOne"
                          : "members.detail.transfers.count",
                        { count: group.transfers.length },
                      )}
                      {group.paid > 0 && (
                        <>
                          {" · "}
                          <span className="text-emerald-600 dark:text-emerald-400">
                            {t("members.detail.transfers.paidOf", {
                              paid: formatVnd(group.paid),
                              total: formatVnd(group.total),
                            })}
                          </span>
                        </>
                      )}
                    </p>
                  </div>
                </div>
                <p className={`shrink-0 font-semibold tabular-nums ${tone}`}>
                  {sign}
                  {formatVnd(group.remaining)}
                </p>
              </button>

              {isOpen && onRequestPayment && canRequestPayment?.(group) && (
                <div className="flex items-center justify-end border-t border-border/40 bg-muted/20 px-3 py-1.5">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 rounded-lg text-xs"
                    data-testid="request-payment-action"
                    onClick={() => onRequestPayment(group)}
                  >
                    <Mail className="mr-1.5 h-3.5 w-3.5" />
                    {t("settlement.request.action")}
                  </Button>
                </div>
              )}

              {isOpen && (
                <ul className="border-t border-border/40 bg-muted/20 px-3 py-1">
                  {group.transfers.map((transfer) => {
                    const status = statusPresentation(
                      transfer.status,
                      "transfer",
                      t,
                    );
                    const title =
                      transfer.cash_out_title ?? transfer.description;
                    const description =
                      transfer.cash_out_title && transfer.description
                        ? transfer.description
                        : null;
                    const paidRatio =
                      transfer.amount > 0
                        ? Math.min(
                            100,
                            Math.round(
                              (transfer.paid_amount / transfer.amount) * 100,
                            ),
                          )
                        : 0;

                    return (
                      <li
                        key={transfer.id}
                        className="flex items-start justify-between gap-3 border-b border-border/30 py-2 last:border-b-0"
                      >
                        <div className="min-w-0 flex-1">
                          {transfer.cash_out_id ? (
                            <Link
                              href={cashOutHref(
                                tenantId,
                                transfer.cash_out_id,
                              )}
                              className="group inline-flex max-w-full items-center gap-1 text-sm font-medium hover:underline"
                              title={t("members.detail.transfers.openExpense")}
                            >
                              <span className="truncate">{title}</span>
                              <ExternalLink className="h-3 w-3 shrink-0 text-muted-foreground group-hover:text-foreground" />
                            </Link>
                          ) : (
                            <p className="truncate text-sm">
                              {title || (
                                <span className="italic text-muted-foreground">
                                  {t("members.detail.transfers.noDescription")}
                                </span>
                              )}
                            </p>
                          )}
                          {description && (
                            <p className="truncate text-xs text-muted-foreground">
                              {description}
                            </p>
                          )}
                          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                            <Badge
                              variant="outline"
                              className={`rounded-md text-[10px] ${status.tone}`}
                            >
                              {status.label}
                            </Badge>
                            {new Date(transfer.created_at).toLocaleDateString(
                              intlLocale,
                            )}
                          </div>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className={`text-sm font-medium tabular-nums ${tone}`}>
                            {sign}
                            {formatVnd(transfer.remaining_amount)}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {t("members.detail.transfers.paidOf", {
                              paid: formatVnd(transfer.paid_amount),
                              total: formatVnd(transfer.amount),
                            })}
                          </p>
                          {transfer.paid_amount > 0 && (
                            <div
                              className="mt-1 ml-auto h-1 w-16 overflow-hidden rounded-full bg-border"
                              role="progressbar"
                              aria-valuenow={paidRatio}
                              aria-valuemin={0}
                              aria-valuemax={100}
                              aria-label={t(
                                "members.detail.transfers.paidProgress",
                                { percent: paidRatio },
                              )}
                            >
                              <div
                                className="h-full rounded-full bg-emerald-500"
                                style={{ width: `${paidRatio}%` }}
                              />
                            </div>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
