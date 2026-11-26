"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { CheckCircle2, ChevronDown, ChevronUp, ExternalLink } from "lucide-react";

import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { formatVnd } from "@/lib/api/format";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { cashOutHref } from "@/components/members/helpers/expense-link";
import type { MemberResponse } from "@/components/members/types/member";
import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import type { DebtPair } from "@/components/members/types/settlement";
import type { TransferResponse } from "@/components/transactions/types/transfer";

import { MemberCashflowChart } from "./MemberCashflowChart";
import { MemberDebtShareChart } from "./MemberDebtShareChart";
import { MemberKpiTiles } from "./MemberKpiTiles";
import { MemberOpenBalanceChart } from "./MemberOpenBalanceChart";
import { MemberOpenDebtList } from "./MemberOpenDebtList";
import {
  canRequestPaymentFor,
  buildDebtShare,
  buildMonthlyFlow,
  buildOutstandingAge,
  buildOpenDebtGroups,
  completedSettlements,
  summarizeOpenDebts,
} from "./member-overview";
import type { OpenDebtGroup, ViewerIdentity } from "./member-overview";

const SETTLED_PREVIEW = 5;

interface MemberOverviewTabProps {
  tenantId: string;
  member: MemberResponse;
  transfers: TransferResponse[];
  owed: DebtPair[];
  owedBy: DebtPair[];
  /** The caller's identity, when the surface already knows it. */
  viewer?: ViewerIdentity | null;
}

/**
 * The member dashboard: position, cash flow over time, and every unfinished
 * transfer. Replaces the old "Transfers" and "Settle" tabs, which showed the
 * first page of the tenant-wide feed and a per-creditor total with no drill
 * down.
 */
export function MemberOverviewTab({
  tenantId,
  member,
  transfers,
  owed,
  owedBy,
  viewer,
}: MemberOverviewTabProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const groups = useMemo(
    () => buildOpenDebtGroups(owed, owedBy),
    [owed, owedBy],
  );
  const totals = useMemo(
    () => summarizeOpenDebts(groups, member.id, transfers),
    [groups, member.id, transfers],
  );
  const flow = useMemo(
    () => buildMonthlyFlow(transfers, member.id),
    [transfers, member.id],
  );
  const ageProfile = useMemo(
    () => buildOutstandingAge(transfers, member.id),
    [transfers, member.id],
  );
  const share = useMemo(() => buildDebtShare(groups), [groups]);
  const settled = useMemo(
    () => completedSettlements(transfers, member.id),
    [transfers, member.id],
  );
  const [showAllSettled, setShowAllSettled] = useState(false);
  const fetchedViewer = useCurrentTenantMember(viewer ? null : tenantId);
  const viewerMember = viewer ?? fetchedViewer;
  const [requestGroup, setRequestGroup] = useState<OpenDebtGroup | null>(null);

  /** Creditor of a group: the displayed member when they are owed the money. */
  const creditorId = (group: OpenDebtGroup) =>
    group.direction === "receive" ? member.id : group.counterpartyId;
  const canRequestPayment = (group: OpenDebtGroup) =>
    canRequestPaymentFor(viewerMember, member.id, group);
  const visibleSettled = showAllSettled
    ? settled
    : settled.slice(0, SETTLED_PREVIEW);

  return (
    <div className="space-y-4" data-testid="member-overview">
      <MemberKpiTiles totals={totals} />

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <MemberCashflowChart data={flow} />
        </div>
        <MemberDebtShareChart share={share} />
      </div>

      <MemberOpenBalanceChart data={ageProfile} />

      <section className="space-y-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-medium">
            {t("members.detail.transfers.title")}
          </h2>
          <Badge variant="secondary" className="rounded-md text-xs">
            {totals.openCount}
          </Badge>
        </div>
        <MemberOpenDebtList
          tenantId={tenantId}
          groups={groups}
          canRequestPayment={canRequestPayment}
          onRequestPayment={setRequestGroup}
        />
      </section>

      {requestGroup && (
        <SettlementQrModal
          tenantId={tenantId}
          toMemberId={creditorId(requestGroup)}
          toMemberName={
            requestGroup.direction === "receive"
              ? member.name
              : requestGroup.counterpartyName
          }
          fromMemberId={
            requestGroup.direction === "receive"
              ? requestGroup.counterpartyId
              : member.id
          }
          totalAmount={requestGroup.remaining}
          transferCount={requestGroup.transfers.length}
          isCreditor
          canRequestPayment={canRequestPayment(requestGroup)}
          onClose={() => setRequestGroup(null)}
          onSuccess={() => setRequestGroup(null)}
        />
      )}

      {settled.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm font-medium">
            {t("members.detail.transfers.settledTitle")}
          </h2>
          <Card className="rounded-xl border-border bg-card">
            <CardContent className="p-0 divide-y divide-border">
              {visibleSettled.map(({ transfer, direction, counterpartyName }) => {
                const title =
                  transfer.cash_out_title ??
                  transfer.description ??
                  counterpartyName;
                const meta =
                  direction === "paid"
                    ? t("members.detail.transfers.paidTo", {
                        name: counterpartyName,
                      })
                    : t("members.detail.transfers.receivedFrom", {
                        name: counterpartyName,
                      });
                const sign = direction === "paid" ? "-" : "+";
                const tone =
                  direction === "paid"
                    ? "text-muted-foreground"
                    : "text-emerald-600 dark:text-emerald-400";

                return (
                  <div
                    key={transfer.id}
                    className="flex items-center justify-between gap-3 px-3 py-2"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                      <div className="min-w-0">
                        {transfer.cash_out_id ? (
                          <Link
                            href={cashOutHref(tenantId, transfer.cash_out_id)}
                            className="group inline-flex max-w-full items-center gap-1 text-sm hover:underline"
                            title={t("members.detail.transfers.openExpense")}
                          >
                            <span className="truncate">{title}</span>
                            <ExternalLink className="h-3 w-3 shrink-0 text-muted-foreground group-hover:text-foreground" />
                          </Link>
                        ) : (
                          <p className="truncate text-sm">{title}</p>
                        )}
                        <p className="truncate text-xs text-muted-foreground">
                          {meta}
                          {" · "}
                          {new Date(
                            transfer.completed_at ?? transfer.created_at,
                          ).toLocaleDateString(intlLocale)}
                        </p>
                      </div>
                    </div>
                    <p
                      className={`shrink-0 text-sm font-medium tabular-nums ${tone}`}
                    >
                      {sign}
                      {formatVnd(transfer.amount)}
                    </p>
                  </div>
                );
              })}
            </CardContent>
            {settled.length > SETTLED_PREVIEW && (
              <div className="border-t border-border p-2">
                <Button
                  variant="ghost"
                  size="sm"
                  className="w-full justify-center rounded-md text-xs"
                  onClick={() => setShowAllSettled((value) => !value)}
                  aria-expanded={showAllSettled}
                  data-testid="member-settled-toggle"
                >
                  {showAllSettled ? (
                    <>
                      <ChevronUp className="mr-1 h-3.5 w-3.5" />
                      {t("members.detail.transfers.showLess")}
                    </>
                  ) : (
                    <>
                      <ChevronDown className="mr-1 h-3.5 w-3.5" />
                      {t("members.detail.transfers.showMore", {
                        count: settled.length - SETTLED_PREVIEW,
                      })}
                    </>
                  )}
                </Button>
              </div>
            )}
          </Card>
        </section>
      )}
    </div>
  );
}
