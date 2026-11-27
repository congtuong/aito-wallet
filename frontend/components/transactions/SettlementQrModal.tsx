"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { QrModal } from "@/components/transactions/ui/qr-modal";
import { PaymentLinks } from "@/components/transactions/parts/PaymentLinks";
import { usePreferredBankApp } from "@/lib/hooks/use-preferred-bank-app";
import { formatVnd, settlementApi } from "@/lib/api";
import { newIdempotencyKey } from "@/lib/api/http";
import type { SettlementQrResponse, SettlementScope } from "@/components/members/types/settlement";
import { useLocale } from "@/components/members/context/locale-context";
import {
  SettlementQrBankMissingState,
  SettlementQrLoadingState,
  SettlementQrPaidState,
} from "./parts/SettlementQrStates";
import {
  SettlementQrActionFooter,
  SettlementQrFooterNote,
} from "./parts/SettlementQrActions";
import { SettlementRequestEmailAction } from "./parts/SettlementRequestEmailAction";

function getSettlementQrState(qrResponse: SettlementQrResponse | null) {
  const batch = qrResponse?.batch;
  const bankDetails = qrResponse?.bank_details;
  return {
    batch,
    bankDetails,
    isMissingBankConfig: !qrResponse?.qr_payload && !bankDetails,
    isPaid:
      batch?.status === "paid" ||
      (batch?.remaining_amount !== undefined && batch.remaining_amount <= 0),
  };
}

export interface SettlementQrModalProps {
  tenantId: string;
  toMemberId: string;
  toMemberName: string;
  totalAmount: number;
  transferCount: number;
  isCreditor: boolean;
  isDebtor?: boolean;
  onClose: () => void;
  onSuccess: () => void;
  batchId?: string;
  scope?: SettlementScope;
  fromMemberId?: string;
  /** Collapse opposite transfers between the pair before creating the batch. */
  netPair?: boolean;
  /** Creditor or staff may email the debtor the QR; debtors cannot. */
  canRequestPayment?: boolean;
}

export function SettlementQrModal({
  tenantId,
  toMemberId,
  toMemberName,
  totalAmount,
  transferCount,
  isCreditor,
  isDebtor = false,
  onClose,
  onSuccess,
  batchId,
  scope = "participant",
  fromMemberId,
  netPair = false,
  canRequestPayment = false,
}: SettlementQrModalProps) {
  const { t } = useLocale();
  const { preferredBankApp, save: savePreferredApp } = usePreferredBankApp();
  const [isCreating, setIsCreating] = useState(true);
  const [isConfirming, setIsConfirming] = useState(false);
  const [qrResponse, setQrResponse] = useState<SettlementQrResponse | null>(null);
  const [customAmount, setCustomAmount] = useState("");
  const [showCustomInput, setShowCustomInput] = useState(false);
  // One key per dialog: a retried confirm must replay, not pay twice.
  const confirmKeyRef = useRef(newIdempotencyKey());

  useEffect(() => {
    async function init() {
      confirmKeyRef.current = newIdempotencyKey();
      setIsCreating(true);
      try {
        let response: SettlementQrResponse;
        if (batchId) {
          response = await settlementApi.get(tenantId, batchId, scope);
        } else {
          const payload = {
            to_member_id: toMemberId,
            from_member_id: fromMemberId || undefined,
          };
          response = netPair
            ? await settlementApi.createNet(tenantId, payload)
            : await settlementApi.create(tenantId, payload);
        }
        setQrResponse(response);
      } catch (error) {
        console.error(error);
        toast.error(t("settlement.qr.toast.createFailed"));
      } finally {
        setIsCreating(false);
      }
    }
    init();
  }, [tenantId, toMemberId, batchId, scope, t, fromMemberId, netPair]);

  const handleConfirm = async (amount: number) => {
    if (!qrResponse || amount <= 0) return;
    setIsConfirming(true);
    try {
      await settlementApi.confirm(
        tenantId,
        qrResponse.batch.id,
        amount,
        undefined,
        confirmKeyRef.current,
      );
      confirmKeyRef.current = newIdempotencyKey();
      toast.success(t("settlement.qr.toast.confirmed"));
      onSuccess();
      onClose();
    } catch (error) {
      console.error(error);
      toast.error(t("settlement.qr.toast.confirmFailed"));
    } finally {
      setIsConfirming(false);
    }
  };

  if (isCreating) {
    return <SettlementQrLoadingState label={t("settlement.qr.creating")} />;
  }

  const { batch, bankDetails, isMissingBankConfig, isPaid } =
    getSettlementQrState(qrResponse);

  if (isPaid) {
    return (
      <SettlementQrPaidState
        title={t("settlement.qr.title")}
        onClose={onClose}
        paidLabel={t("settlement.qr.paid")}
        footerLabel={t("settlement.qr.footer")}
      />
    );
  }

  if (isMissingBankConfig) {
    return (
      <SettlementQrBankMissingState
        title={t("settlement.qr.title")}
        onClose={onClose}
        summary={t("settlement.qr.summary", {
          count: transferCount,
          name: toMemberName,
        })}
        amountLabel={formatVnd(batch?.remaining_amount ?? totalAmount)}
        notConfiguredLabel={t("settlement.qr.bankNotConfigured")}
        notConfiguredHelp={t("settlement.qr.bankNotConfiguredHelp")}
        footerLabel={t("settlement.qr.bankNotConfiguredHelp")}
      />
    );
  }

  const remainingAmount = batch?.remaining_amount ?? totalAmount;

  const emailAction =
    canRequestPayment && batch ? (
      <SettlementRequestEmailAction
        tenantId={tenantId}
        batchId={batch.id}
        debtorEmail={qrResponse?.debtor_email ?? null}
        reason={qrResponse?.debtor_email_reason ?? null}
        t={t}
      />
    ) : null;

  const actionsFooter = (isCreditor || isDebtor) ? (
    <SettlementQrActionFooter
      isDebtor={isDebtor}
      isConfirming={isConfirming}
      showCustomInput={showCustomInput}
      customAmount={customAmount}
      remainingAmount={remainingAmount}
      onConfirmFull={() => handleConfirm(remainingAmount)}
      onShowCustomInput={() => setShowCustomInput(true)}
      onCustomAmountChange={setCustomAmount}
      onConfirmCustom={handleConfirm}
      t={t}
      footerLabel={t("settlement.qr.footer")}
    />
  ) : (
    <SettlementQrFooterNote label={t("settlement.qr.footer")} />
  );

  const footer = emailAction ? (
    <>
      {emailAction}
      {actionsFooter}
    </>
  ) : (
    actionsFooter
  );

  return (
    <QrModal
      open
      onOpenChange={(next) => {
        if (!next) onClose();
      }}
      title={t("settlement.qr.title")}
      description={t("settlement.qr.summary", {
        count: transferCount,
        name: toMemberName,
      })}
      amount={batch?.remaining_amount ?? totalAmount}
      recipient={{ name: toMemberName }}
      qrPayload={qrResponse?.qr_payload ?? ""}
      qrSaveLabel={t("transfer.qr.saveQr")}
      paymentLinks={
        <PaymentLinks
          amount={remainingAmount}
          momoLink={bankDetails?.momo_link}
          defaultAppId={preferredBankApp}
          onAppSelected={savePreferredApp}
          bank={
            bankDetails?.bank_code
              ? {
                  bankCode: bankDetails.bank_code,
                  accountNumber: bankDetails.bank_account_number,
                  accountName: bankDetails.bank_account_name,
                  content: qrResponse?.transfer_content ?? "",
                }
              : null
          }
        />
      }
      bankInfo={
        bankDetails
          ? {
              accountHolder: bankDetails.bank_account_name,
              accountNumber: bankDetails.bank_account_number,
              bankName: bankDetails.bank_bin,
            }
          : null
      }
      footer={footer}
    />
  );
}
