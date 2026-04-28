"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import { toast } from "sonner";
import QRCode from "qrcode";
import { formatVnd, paymentApi } from "@/lib/api";
import type { BankTransferQRResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Loader2, Send, CheckCircle2 } from "lucide-react";

interface SimpleTransferQrModalProps {
  tenantId: string;
  transferId: string;
  amount: number;
  receiverName: string;
  onSuccess?: () => void;
}

export function SimpleTransferQrModal({
  tenantId,
  transferId,
  amount,
  receiverName,
  onSuccess,
}: SimpleTransferQrModalProps) {
  const [isGenerating, setIsGenerating] = useState(true);
  const [isProcessing, setIsProcessing] = useState(false);
  const [qrResponse, setQrResponse] = useState<BankTransferQRResponse | null>(null);
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);
  const [status, setStatus] = useState<string>("pending");

  useEffect(() => {
    async function init() {
      setIsGenerating(true);
      try {
        const response = await paymentApi.createBankTransferRequest(tenantId, {
          transfer_id: transferId,
        });
        setQrResponse(response);
        setStatus(response.status);

        if (response.qr_payload) {
          const dataUrl = await QRCode.toDataURL(response.qr_payload, {
            width: 400,
            margin: 2,
            color: {
              dark: "#0f172a",
              light: "#ffffff",
            },
          });
          setQrDataUrl(dataUrl);
        }
      } catch (error) {
        console.error(error);
        toast.error("Failed to generate QR code");
      } finally {
        setIsGenerating(false);
      }
    }
    init();
  }, [tenantId, transferId]);

  const handleRequestReview = async () => {
    setIsProcessing(true);
    try {
      await paymentApi.requestReview(tenantId, transferId);
      toast.success("Approval request sent to " + receiverName);
      setStatus("progressing");
      onSuccess?.();
    } catch (error) {
      console.error(error);
      toast.error("Failed to send approval request");
    } finally {
      setIsProcessing(false);
    }
  };

  if (isGenerating) {
    return (
      <div className="flex flex-col items-center justify-center p-12 space-y-4">
        <Loader2 className="h-12 w-12 animate-spin text-primary opacity-20" />
        <p className="text-sm font-medium text-muted-foreground animate-pulse">Generating Secure VietQR...</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center p-8 space-y-8 bg-white rounded-[2.5rem]">
      <div className="text-center space-y-2">
        <h2 className="text-2xl font-black tracking-tight">Scan to Pay</h2>
        <p className="text-sm text-muted-foreground font-medium">
          Transfer <span className="text-foreground font-bold">{formatVnd(amount)}</span> to <span className="text-foreground font-bold">{receiverName}</span>
        </p>
      </div>

      <div className="relative group">
        <div className="absolute -inset-4 bg-gradient-to-tr from-primary/20 via-primary/5 to-primary/20 rounded-[3rem] blur-2xl group-hover:opacity-100 opacity-50 transition-opacity" />
        <div className="relative bg-white p-6 rounded-[2rem] shadow-2xl border border-slate-100">
          {qrDataUrl ? (
            <Image
              src={qrDataUrl}
              alt="VietQR"
              width={300}
              height={300}
              className="rounded-xl"
              unoptimized
            />
          ) : (
            <div className="w-[300px] h-[300px] flex items-center justify-center bg-slate-50 rounded-xl">
              <p className="text-xs text-muted-foreground">QR Payload Missing</p>
            </div>
          )}
        </div>
      </div>

      <div className="w-full space-y-4">
        {status === "pending" ? (
          <Button
            className="w-full h-14 rounded-2xl bg-primary text-primary-foreground font-bold text-lg shadow-xl shadow-primary/20 hover:scale-[1.02] active:scale-95 transition-all"
            onClick={handleRequestReview}
            disabled={isProcessing}
          >
            {isProcessing ? (
              <Loader2 className="mr-2 h-5 w-5 animate-spin" />
            ) : (
              <Send className="mr-2 h-5 w-5" />
            )}
            Send Approval Request
          </Button>
        ) : (
          <div className="flex items-center justify-center gap-2 p-4 rounded-2xl bg-emerald-50 text-emerald-700 border border-emerald-100">
            <CheckCircle2 className="h-5 w-5" />
            <span className="font-bold">Approval Request Sent</span>
          </div>
        )}

        <p className="text-[10px] text-center text-muted-foreground font-black uppercase tracking-[0.2em] px-4">
          The receiver will be notified to verify your payment.
        </p>
      </div>
    </div>
  );
}
