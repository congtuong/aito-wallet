"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { ShieldAlert } from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/lib/auth";
import { useLocale } from "@/lib/locale-context";
import { joinApi } from "@/lib/api";
import type { JoinGhostMatch } from "@/lib/types";

import { QrPhoneStep } from "@/components/join/qr/QrPhoneStep";
import { QrTenantPickerStep } from "@/components/join/qr/QrTenantPickerStep";
import { QrPinStep } from "@/components/join/qr/QrPinStep";
import { QrConfirmStep } from "@/components/join/qr/QrConfirmStep";
import { QrEmailStep } from "@/components/join/qr/QrEmailStep";

type Step = "phone" | "tenant" | "pin" | "confirm" | "email";

export default function QrJoinPage() {
  const router = useRouter();
  const params = useSearchParams();
  const { t } = useLocale();
  const { saveSession } = useAuth();

  const shareToken = params.get("t");
  const tenantId = params.get("tid");

  const [step, setStep] = useState<Step>("phone");
  const [matches, setMatches] = useState<JoinGhostMatch[]>([]);
  const [selected, setSelected] = useState<JoinGhostMatch | null>(null);
  const [pinVerified, setPinVerified] = useState(false);

  if (!shareToken || !tenantId) {
    return (
      <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
        <Card className="max-w-md w-full border-destructive/40">
          <CardHeader className="text-center space-y-2">
            <div className="mx-auto w-12 h-12 rounded-full bg-destructive/10 flex items-center justify-center text-destructive">
              <ShieldAlert size={28} />
            </div>
            <CardTitle>{t("join.qr.invalidLink")}</CardTitle>
            <CardDescription>
              {t("join.qr.invalidLinkHelp")}
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  function resetFromConfirm() {
    setSelected(null);
    setPinVerified(false);
    setStep("phone");
  }

  async function handleClaimSuccess(res: Awaited<ReturnType<typeof joinApi.claim>>) {
    try {
      await saveSession(res);
    } catch (err) {
      console.error("saveSession failed", err);
    }
    toast.success(t("join.qr.success"));
    router.push(`/t/${tenantId}`);
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
      <Card className="w-full max-w-md shadow-lg">
        <CardHeader>
          <CardTitle className="text-2xl font-bold text-center">
            {t("join.qr.title")}
          </CardTitle>
          <CardDescription className="text-center">
            {t("join.qr.subtitle")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {step === "phone" && (
            <QrPhoneStep
              shareToken={shareToken}
              tenantId={tenantId}
              onMatches={(m) => {
                setMatches(m);
                if (m.length === 0) {
                  router.push(`/register?return=/t/${tenantId}`);
                  return;
                }
                if (m.length === 1) {
                  setSelected(m[0]);
                  setStep(m[0].has_pin ? "pin" : "confirm");
                  return;
                }
                setStep("tenant");
              }}
              onError={(msg) => toast.error(msg)}
            />
          )}

          {step === "tenant" && (
            <QrTenantPickerStep
              matches={matches}
              onPick={(m) => {
                setSelected(m);
                setStep(m.has_pin ? "pin" : "confirm");
              }}
              onBack={() => setStep("phone")}
            />
          )}

          {step === "pin" && selected && (
            <QrPinStep
              shareToken={shareToken}
              tenantId={tenantId}
              memberId={selected.member_id}
              onVerified={() => {
                setPinVerified(true);
                setStep("confirm");
              }}
              onError={(msg) => toast.error(msg)}
              onBack={() => setStep(matches.length > 1 ? "tenant" : "phone")}
            />
          )}

          {step === "confirm" && selected && (
            <QrConfirmStep
              match={selected}
              onConfirm={() => setStep("email")}
              onCancel={resetFromConfirm}
            />
          )}

          {step === "email" && selected && (
            <QrEmailStep
              shareToken={shareToken}
              tenantId={tenantId}
              memberId={selected.member_id}
              requiresPin={selected.has_pin}
              pinVerified={pinVerified}
              onSuccess={handleClaimSuccess}
              onError={(msg) => toast.error(msg)}
              onBack={() => setStep("confirm")}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}