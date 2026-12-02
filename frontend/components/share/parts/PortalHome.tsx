"use client";

import { useState } from "react";
import { ChevronRight, ClipboardCheck, QrCode } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import type { NetDebtPair } from "@/components/members/types/settlement";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { formatVnd } from "@/lib/api";

import {
  buildPairBreakdown,
  type DebtItem,
  type PairBreakdown,
} from "./portal-debt-breakdown";

interface PortalHomeProps {
  memberId: string;
  /** False while an earlier balance request failed; never render "settled". */
  debtsReady: boolean;
  /** False when the transfer rows behind the balances could not be read. */
  transfersReady: boolean;
  simplified: NetDebtPair[];
  transfers: TransferResponse[];
  expenseTitles: Record<string, string>;
  pendingApprovals: number;
  onOpenSettle: () => void;
  onOpenExpenses: () => void;
  onOpenExpense: (cashOutId: string) => void;
  onRetry: () => void;
}

/**
 * The member's home: what to pay, what to receive, and the charges behind
 * each balance. Everything else lives one tap deeper.
 */
export function PortalHome({
  memberId,
  debtsReady,
  transfersReady,
  simplified,
  transfers,
  expenseTitles,
  pendingApprovals,
  onOpenSettle,
  onOpenExpenses,
  onOpenExpense,
  onRetry,
}: PortalHomeProps) {
  const { t } = useLocale();
  const [expanded, setExpanded] = useState<string | null>(null);

  const owe = simplified.filter((pair) => pair.from_member_id === memberId);
  const receive = simplified.filter((pair) => pair.to_member_id === memberId);
  const totalOwe = owe.reduce((total, pair) => total + pair.net_amount, 0);
  const totalReceive = receive.reduce(
    (total, pair) => total + pair.net_amount,
    0,
  );

  const headline =
    totalOwe > 0
      ? {
          label: t("share.portal.home.toPay"),
          amount: totalOwe,
          tone: "text-destructive",
        }
      : totalReceive > 0
        ? {
            label: t("share.portal.home.toReceive"),
            amount: totalReceive,
            tone: "text-accent",
          }
        : null;

  const renderBreakdown = (pair: NetDebtPair, side: "owe" | "receive") => {
    const key = `${side}:${pair.from_member_id}:${pair.to_member_id}`;
    if (expanded !== key) return null;
    const breakdown = buildPairBreakdown(
      pair,
      transfers,
      expenseTitles,
      t("share.portal.home.unknownItem"),
    );
    return (
      <Breakdown
        breakdown={breakdown}
        detailsReady={transfersReady}
        onRetry={onRetry}
        onOpenExpense={onOpenExpense}
      />
    );
  };

  return (
    <div className="space-y-4">
      {!debtsReady ? (
        <section className="duo-glass rounded-[var(--duo-radius)] p-5">
          <p className="text-sm text-muted-foreground">
            {t("share.portal.home.debtsUnavailable")}
          </p>
          <Button
            variant="outline"
            size="sm"
            className="mt-3 h-9 rounded-lg"
            onClick={onRetry}
          >
            {t("share.portal.home.retry")}
          </Button>
        </section>
      ) : (
        <section className="duo-glass rounded-[var(--duo-radius)] p-5">
          <p className="text-xs font-medium text-muted-foreground">
            {t("share.portal.position")}
          </p>
          {headline ? (
            <>
              <p className="mt-1 text-xs font-medium text-muted-foreground">
                {headline.label}
              </p>
              <p
                className={`text-3xl font-semibold tracking-tight tabular-nums ${headline.tone}`}
              >
                {formatVnd(headline.amount)}
              </p>
            </>
          ) : (
            <p className="mt-1 text-lg font-semibold text-foreground">
              {t("share.portal.settled")}
            </p>
          )}
          {totalOwe > 0 && totalReceive > 0 ? (
            <p className="mt-1 text-sm text-muted-foreground">
              {t("share.portal.home.toReceive")}: {formatVnd(totalReceive)}
            </p>
          ) : null}
          <Button className="mt-4 h-10 rounded-lg" onClick={onOpenSettle}>
            <QrCode className="mr-2 h-4 w-4" />
            {t("share.portal.settleUp")}
          </Button>
        </section>
      )}

      {debtsReady && owe.length > 0 ? (
        <section className="duo-glass rounded-[var(--duo-radius)] p-4">
          <h2 className="text-sm font-semibold text-foreground">
            {t("share.portal.youOwe")}
          </h2>
          <ul className="mt-1 divide-y divide-border/40">
            {owe.map((pair) => {
              const key = `owe:${pair.from_member_id}:${pair.to_member_id}`;
              const open = expanded === key;
              return (
                <li key={pair.to_member_id} className="py-3">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setExpanded(open ? null : key)}
                      className="min-w-0 flex-1 text-left"
                      aria-expanded={open}
                    >
                      <span className="block truncate text-sm font-medium text-foreground">
                        {pair.to_member_name}
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        {open
                          ? t("share.portal.home.hideItems")
                          : t("share.portal.home.tapToSee")}
                      </span>
                    </button>
                    <span className="shrink-0 text-sm font-semibold tabular-nums text-destructive">
                      {formatVnd(pair.net_amount)}
                    </span>
                    <Button
                      size="sm"
                      className="h-8 rounded-lg"
                      onClick={onOpenSettle}
                    >
                      {t("share.portal.finance.pay")}
                      <ChevronRight className="ml-1 h-3.5 w-3.5" />
                    </Button>
                  </div>
                  {renderBreakdown(pair, "owe")}
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}

      {debtsReady && receive.length > 0 ? (
        <section className="duo-glass rounded-[var(--duo-radius)] p-4">
          <h2 className="text-sm font-semibold text-foreground">
            {t("share.portal.owedToYou")}
          </h2>
          <ul className="mt-1 divide-y divide-border/40">
            {receive.map((pair) => {
              const key = `receive:${pair.from_member_id}:${pair.to_member_id}`;
              const open = expanded === key;
              return (
                <li key={pair.from_member_id} className="py-3">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setExpanded(open ? null : key)}
                      className="min-w-0 flex-1 text-left"
                      aria-expanded={open}
                    >
                      <span className="block truncate text-sm font-medium text-foreground">
                        {pair.from_member_name}
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        {open
                          ? t("share.portal.home.hideItems")
                          : t("share.portal.home.tapToSee")}
                      </span>
                    </button>
                    <span className="shrink-0 text-sm font-semibold tabular-nums text-accent">
                      {formatVnd(pair.net_amount)}
                    </span>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-8 rounded-lg"
                      onClick={onOpenSettle}
                    >
                      {t("share.portal.home.view")}
                      <ChevronRight className="ml-1 h-3.5 w-3.5" />
                    </Button>
                  </div>
                  {renderBreakdown(pair, "receive")}
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}

      {pendingApprovals > 0 ? (
        <button
          type="button"
          onClick={onOpenExpenses}
          className="duo-glass flex w-full items-center gap-3 rounded-[var(--duo-radius)] p-4 text-left"
        >
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <ClipboardCheck className="h-4 w-4" />
          </span>
          <span className="min-w-0 flex-1 text-sm font-medium text-foreground">
            {t("share.portal.pendingApprovals")} · {pendingApprovals}
          </span>
          <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
        </button>
      ) : null}
    </div>
  );
}

function Breakdown({
  breakdown,
  detailsReady,
  onRetry,
  onOpenExpense,
}: {
  breakdown: PairBreakdown;
  detailsReady: boolean;
  onRetry: () => void;
  onOpenExpense: (cashOutId: string) => void;
}) {
  const { t } = useLocale();
  const empty = breakdown.debt.length === 0 && breakdown.offsets.length === 0;

  if (!detailsReady) {
    return (
      <div className="mt-2 rounded-xl bg-foreground/5 p-2.5">
        <p className="px-2 text-xs text-muted-foreground">
          {t("share.portal.home.detailsUnavailable")}
        </p>
        <Button
          variant="outline"
          size="sm"
          className="mt-2 h-8 rounded-lg"
          onClick={onRetry}
        >
          {t("share.portal.home.retry")}
        </Button>
      </div>
    );
  }

  return (
    <div className="mt-2 space-y-2 rounded-xl bg-foreground/5 p-2.5">
      {empty ? (
        <p className="px-2 text-xs text-muted-foreground">
          {t("share.portal.home.noItems")}
        </p>
      ) : null}
      {breakdown.debt.length > 0 ? (
        <div>
          <p className="px-2 pb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            {t("share.portal.home.debtItems")}
          </p>
          {breakdown.debt.map((item) => (
            <DebtLine
              key={item.transferId}
              item={item}
              offset={false}
              onOpenExpense={onOpenExpense}
            />
          ))}
        </div>
      ) : null}
      {breakdown.offsets.length > 0 ? (
        <div>
          <p className="px-2 pb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            {t("share.portal.home.offsetItems")}
          </p>
          {breakdown.offsets.map((item) => (
            <DebtLine
              key={item.transferId}
              item={item}
              offset
              onOpenExpense={onOpenExpense}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function DebtLine({
  item,
  offset,
  onOpenExpense,
}: {
  item: DebtItem;
  offset: boolean;
  onOpenExpense: (cashOutId: string) => void;
}) {
  const content = (
    <>
      <span className="min-w-0 flex-1 truncate text-xs text-foreground">
        {item.title}
      </span>
      <span
        className={`shrink-0 text-xs font-semibold tabular-nums ${
          offset ? "text-accent" : "text-muted-foreground"
        }`}
      >
        {offset ? "−" : ""}
        {formatVnd(item.amount)}
      </span>
    </>
  );

  if (!item.cashOutId) {
    return <div className="flex items-center gap-2 px-2 py-1.5">{content}</div>;
  }

  return (
    <button
      type="button"
      onClick={() => onOpenExpense(item.cashOutId as string)}
      className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left hover:bg-foreground/5"
    >
      {content}
    </button>
  );
}
