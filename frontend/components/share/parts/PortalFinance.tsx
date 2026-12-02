"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Loader2, QrCode } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Input } from "@/components/settings/ui/input";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberMeResponse } from "@/components/members/types/member";
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { parseAmountInput } from "@/components/transactions/parts/settlement-amount";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { toIntlLocale } from "@/lib/i18n";
import { formatVnd, paymentApi, settlementApi } from "@/lib/api";
import { newIdempotencyKey } from "@/lib/api/http";

import { buildFinanceModel, type FinanceRow } from "./portal-finance-model";

interface PortalFinanceProps {
  tenantId: string;
  member: MemberMeResponse;
  /** False while an earlier balance request failed; never render "settled". */
  debtsReady: boolean;
  /** False when the transfer rows behind the balances could not be read. */
  transfersReady: boolean;
  simplified: NetDebtPair[];
  transfers: TransferResponse[];
  /** Bumped by the portal after any mutation, so batches are re-read too. */
  refreshKey: number;
  onChanged: () => void;
  onRetry: () => void;
}

/**
 * The member's finance page.
 *
 * One number per counterparty (the pairwise net), one explicit state, and
 * only actions the backend accepts for a plain member:
 * - debtor: show the QR, then the receiver confirms receipt;
 * - receiver: confirm the pending settlement request or the reported payment.
 *
 * The admin `SettleTab` is not used here: its metric strip is tenant-wide and
 * its QR footer lets a debtor press "mark paid", which the API answers 403.
 */
export function PortalFinance({
  tenantId,
  member,
  debtsReady,
  transfersReady,
  simplified,
  transfers,
  refreshKey,
  onChanged,
  onRetry,
}: PortalFinanceProps) {
  const { t, locale } = useLocale();
  const [batches, setBatches] = useState<SettlementBatchResponse[]>([]);
  const [batchesStatus, setBatchesStatus] = useState<
    "loading" | "ready" | "error"
  >("loading");
  const [qrRow, setQrRow] = useState<FinanceRow | null>(null);
  const [receiptRow, setReceiptRow] = useState<FinanceRow | null>(null);

  useEffect(() => {
    let cancelled = false;
    settlementApi
      .list(tenantId, undefined, "participant")
      .then((rows) => {
        if (!cancelled) {
          setBatches(rows);
          setBatchesStatus("ready");
        }
      })
      .catch(() => {
        if (!cancelled) setBatchesStatus("error");
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshKey]);

  const model = useMemo(
    () =>
      buildFinanceModel({
        memberId: member.id,
        simplified,
        transfers,
        batches,
      }),
    [member.id, simplified, transfers, batches],
  );

  const detailsReady = transfersReady && batchesStatus === "ready";
  const detailsFailed =
    !transfersReady || batchesStatus === "error";
  const oweTotal = useMemo(
    () => model.owe.reduce((total, row) => total + row.amount, 0),
    [model.owe],
  );
  const receiveTotal = useMemo(
    () => model.receive.reduce((total, row) => total + row.amount, 0),
    [model.receive],
  );
  const intlLocale = toIntlLocale(locale);
  const history = useMemo(
    () =>
      transfers
        .filter(
          (transfer) =>
            Boolean(transfer.from_member_id) &&
            transfer.status === "completed" &&
            (transfer.from_member_id === member.id ||
              transfer.to_member_id === member.id),
        )
        .slice(0, 5),
    [transfers, member.id],
  );

  const oweStatus = (row: FinanceRow) => {
    if (detailsFailed && !row.batch) {
      return t("share.portal.finance.detailsUnavailable");
    }
    if (row.batch) {
      return t("share.portal.finance.batchSent", {
        amount: formatVnd(row.batch.remaining_amount),
      });
    }
    if (row.claimedTransferIds.length > 0) {
      return t("share.portal.finance.claiming", {
        amount: formatVnd(row.claimedAmount),
        name: row.name,
      });
    }
    if (row.hasPartial) {
      return t("share.portal.finance.partial", {
        paid: formatVnd(row.paidAmount),
        remaining: formatVnd(row.remainingAmount),
      });
    }
    return t("share.portal.finance.due");
  };

  const receiveStatus = (row: FinanceRow) => {
    if (detailsFailed && !row.batch) {
      return t("share.portal.finance.detailsUnavailable");
    }
    if (row.batch) {
      return t("share.portal.finance.batchIncoming", {
        amount: formatVnd(row.batch.remaining_amount),
        name: row.name,
      });
    }
    if (row.confirmTransferIds.length > 0) {
      return t("share.portal.finance.claimedBy", {
        amount: formatVnd(row.claimedAmount),
        name: row.name,
      });
    }
    return t("share.portal.finance.waitingThem", { name: row.name });
  };

  return (
    <div className="space-y-4">
      {!debtsReady ? (
        <section className="duo-glass rounded-[var(--duo-radius)] p-4 md:p-5">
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
        <section className="duo-glass rounded-[var(--duo-radius)] p-4 md:p-5">
          <p className="text-xs font-medium text-muted-foreground">
            {t("share.portal.position")}
          </p>
          {oweTotal > 0 ? (
            <>
              <p className="mt-1 text-xs font-medium text-muted-foreground">
                {t("share.portal.home.toPay")}
              </p>
              <p className="text-2xl font-semibold tracking-tight tabular-nums text-destructive">
                {formatVnd(oweTotal)}
              </p>
            </>
          ) : receiveTotal > 0 ? (
            <>
              <p className="mt-1 text-xs font-medium text-muted-foreground">
                {t("share.portal.home.toReceive")}
              </p>
              <p className="text-2xl font-semibold tracking-tight tabular-nums text-accent">
                {formatVnd(receiveTotal)}
              </p>
            </>
          ) : (
            <p className="mt-1 text-lg font-semibold text-foreground">
              {t("share.portal.settled")}
            </p>
          )}
          {oweTotal > 0 && receiveTotal > 0 ? (
            <p className="mt-1 text-sm text-muted-foreground">
              {t("share.portal.home.toReceive")}: {formatVnd(receiveTotal)}
            </p>
          ) : null}
          <p className="mt-2 text-xs text-muted-foreground">
            {t("share.portal.finance.hint")}
          </p>
        </section>
      )}

      {debtsReady && detailsFailed ? (
        <section className="duo-glass rounded-[var(--duo-radius)] p-3">
          <p className="text-xs text-muted-foreground">
            {t("share.portal.finance.detailsUnavailable")}
          </p>
          <Button
            variant="outline"
            size="sm"
            className="mt-2 h-8 rounded-lg"
            onClick={onRetry}
          >
            {t("share.portal.home.retry")}
          </Button>
        </section>
      ) : null}

      {debtsReady ? (
        <>
      <FinanceSection
        title={t("share.portal.finance.oweTitle")}
        empty={t("share.portal.finance.emptyOwe")}
        rows={model.owe}
        status={oweStatus}
        renderActions={(row) => {
          if (row.batch) {
            return (
              <Button
                size="sm"
                variant="outline"
                className="h-8 rounded-lg"
                onClick={() => setQrRow(row)}
              >
                <QrCode className="mr-1.5 h-3.5 w-3.5" />
                {t("share.portal.finance.viewQr")}
              </Button>
            );
          }
          if (row.amount <= 0 || row.claimedTransferIds.length > 0) {
            return null;
          }
          // The row amount is the pairwise net. Paying it opens the net
          // settlement QR; never mark the gross transfer rows from here.
          return (
            <Button
              size="sm"
              className="h-8 rounded-lg"
              onClick={() => setQrRow(row)}
            >
              <QrCode className="mr-1.5 h-3.5 w-3.5" />
              {t("share.portal.finance.pay")}
            </Button>
          );
        }}
      />

      <FinanceSection
        title={t("share.portal.finance.receiveTitle")}
        empty={t("share.portal.finance.emptyReceive")}
        rows={model.receive}
        status={receiveStatus}
        renderActions={(row) => {
          const canConfirm =
            Boolean(row.batch) ||
            (detailsReady && row.confirmTransferIds.length > 0);
          if (!canConfirm) return null;
          return (
            <Button
              size="sm"
              className="h-8 rounded-lg"
              data-testid={`confirm-open-${row.counterpartyId}`}
              onClick={() => setReceiptRow(row)}
            >
              {t("share.portal.confirmReceived")}
            </Button>
          );
        }}
      />

        </>
      ) : null}

      {history.length > 0 ? (
        <details className="duo-glass rounded-[var(--duo-radius)] p-4 md:p-5">
          <summary className="cursor-pointer text-sm font-medium text-foreground">
            {t("share.portal.paymentHistory")}
          </summary>
          <ul className="mt-2 divide-y divide-border/40">
            {history.map((transfer) => {
              const outgoing = transfer.from_member_id === member.id;
              const name = outgoing
                ? transfer.to_member_name ?? "—"
                : transfer.from_member_name ?? "—";
              return (
                <li
                  key={transfer.id}
                  className="flex items-center justify-between gap-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-foreground">
                      {outgoing
                        ? t("share.portal.payTo", { name })
                        : t("share.portal.paysYou", { name })}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {new Date(
                        transfer.completed_at ?? transfer.created_at,
                      ).toLocaleDateString(intlLocale)}
                    </p>
                  </div>
                  <p className="shrink-0 text-sm font-semibold tabular-nums text-foreground">
                    {formatVnd(transfer.amount)}
                  </p>
                </li>
              );
            })}
          </ul>
        </details>
      ) : null}

      {receiptRow ? (
        <ReceiptDialog
          tenantId={tenantId}
          memberId={member.id}
          row={receiptRow}
          onClose={() => setReceiptRow(null)}
          onConfirmed={onChanged}
        />
      ) : null}

      {qrRow ? (
        <SettlementQrModal
          tenantId={tenantId}
          toMemberId={qrRow.counterpartyId}
          toMemberName={qrRow.name}
          totalAmount={qrRow.batch?.remaining_amount ?? qrRow.amount}
          transferCount={qrRow.batch?.transfer_count ?? 1}
          isCreditor={false}
          isDebtor={false}
          fromMemberId={member.id}
          netPair={!qrRow.batch}
          batchId={qrRow.batch?.id}
          scope="participant"
          onClose={() => {
            setQrRow(null);
            // Creating the QR also creates the pending request, so refresh
            // the row state even if the member only looked at it.
            onChanged();
          }}
          onSuccess={onChanged}
        />
      ) : null}
    </div>
  );
}

function ReceiptDialog({
  tenantId,
  memberId,
  row,
  onClose,
  onConfirmed,
}: {
  tenantId: string;
  memberId: string;
  row: FinanceRow;
  onClose: () => void;
  onConfirmed: () => void;
}) {
  const { t } = useLocale();
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  // Reused until the confirm succeeds: a retried submit replays instead of
  // recording the same money twice.
  const confirmKeyRef = useRef(newIdempotencyKey());
  const batch = row.batch;
  const requested = batch?.remaining_amount ?? 0;
  // A batch may be confirmed partially. A single reported transfer has no
  // partial endpoint, so an amount below the claim is recorded against the
  // pair through a net batch.
  const maxAmount = batch ? requested : row.claimedAmount;
  const parsed = parseAmountInput(amount);
  const canSubmit = parsed > 0 && parsed <= maxAmount;

  const submit = async () => {
    if (!canSubmit) return;
    setBusy(true);
    try {
      if (batch) {
        await settlementApi.confirm(
          tenantId,
          batch.id,
          parsed,
          undefined,
          confirmKeyRef.current,
        );
      } else if (parsed >= row.claimedAmount) {
        for (const transferId of row.confirmTransferIds) {
          await paymentApi.approvePayment(tenantId, transferId);
        }
      } else {
        const created = await settlementApi.createNet(tenantId, {
          from_member_id: row.counterpartyId,
          to_member_id: memberId,
        });
        if (parsed > created.batch.remaining_amount) {
          throw new Error("amount changed");
        }
        await settlementApi.confirm(
          tenantId,
          created.batch.id,
          parsed,
          undefined,
          confirmKeyRef.current,
        );
      }
      confirmKeyRef.current = newIdempotencyKey();
      toast.success(t("share.portal.finance.confirmed"));
      onConfirmed();
      onClose();
    } catch {
      toast.error(t("share.portal.actionFailed"));
    } finally {
      setBusy(false);
    }
  };

  const reject = async () => {
    if (batch || row.confirmTransferIds.length === 0) return;
    setBusy(true);
    try {
      for (const transferId of row.confirmTransferIds) {
        await paymentApi.rejectPayment(tenantId, transferId);
      }
      toast.success(t("share.portal.finance.rejected"));
      onConfirmed();
      onClose();
    } catch {
      toast.error(t("share.portal.actionFailed"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent className="sm:max-w-md rounded-2xl">
        <DialogHeader>
          <DialogTitle>{t("share.portal.finance.confirmTitle")}</DialogTitle>
          <DialogDescription>
            {t("share.portal.finance.confirmDesc", { name: row.name })}
          </DialogDescription>
        </DialogHeader>

        <div data-testid="receipt-dialog" className="space-y-4">
          <div className="space-y-1">
            {batch ? (
              <p
                data-testid="receipt-requested"
                data-amount={requested}
                className="text-xs text-muted-foreground"
              >
                {t("share.portal.finance.requestedAmount", {
                  amount: formatVnd(requested),
                })}
              </p>
            ) : null}
            {row.claimedAmount > 0 ? (
              <p
                data-testid="receipt-claimed"
                data-amount={row.claimedAmount}
                className="text-xs text-muted-foreground"
              >
                {t("share.portal.finance.claimedAmount", {
                  amount: formatVnd(row.claimedAmount),
                })}
              </p>
            ) : null}
          </div>

          <div className="space-y-2">
            <label
              htmlFor="receipt-amount"
              className="block text-xs font-medium text-muted-foreground"
            >
              {t("share.portal.finance.amountReceived")}
            </label>
            <Input
              id="receipt-amount"
              inputMode="numeric"
              value={amount}
              onChange={(event) =>
                setAmount(event.target.value.replace(/[^\d]/g, ""))
              }
              placeholder={formatVnd(maxAmount)}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 rounded-lg"
              onClick={() => setAmount(String(maxAmount))}
            >
              {t("share.portal.finance.useFull", {
                amount: formatVnd(maxAmount),
              })}
            </Button>
          </div>

          <div className="flex flex-wrap justify-end gap-2">
            {!batch && row.confirmTransferIds.length > 0 ? (
              <Button
                variant="destructive"
                size="sm"
                className="h-9 rounded-lg"
                onClick={() => void reject()}
                disabled={busy}
              >
                {t("share.portal.reject")}
              </Button>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              className="h-9 rounded-lg"
              onClick={onClose}
              disabled={busy}
            >
              {t("share.portal.close")}
            </Button>
            <Button
              size="sm"
              className="h-9 rounded-lg"
              onClick={() => void submit()}
              disabled={busy || !canSubmit}
            >
              {busy ? (
                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
              ) : null}
              {t("share.portal.confirmReceived")}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function FinanceSection({
  title,
  empty,
  rows,
  status,
  renderActions,
}: {
  title: string;
  empty: string;
  rows: FinanceRow[];
  status: (row: FinanceRow) => string;
  renderActions: (row: FinanceRow) => ReactNode;
}) {
  return (
    <section className="duo-glass rounded-[var(--duo-radius)] p-4 md:p-5">
      <h2 className="text-sm font-semibold text-foreground">{title}</h2>
      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul className="mt-2 divide-y divide-border/40">
          {rows.map((row) => (
            <li
              key={row.counterpartyId}
              data-testid={`finance-row-${row.counterpartyId}`}
              className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-foreground">
                  {row.name}
                </p>
                <p className="text-xs text-muted-foreground">
                  {status(row)}
                </p>
              </div>
              <div className="flex items-center justify-between gap-3 sm:justify-end">
                <span className="text-sm font-semibold tabular-nums text-foreground">
                  {formatVnd(row.amount)}
                </span>
                {renderActions(row)}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
