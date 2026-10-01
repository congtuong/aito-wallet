"use client";

/**
 * Unified onboarding wizard. Replaces three legacy entry points:
 *   - /join            → invite-code join (was /join/page.tsx)
 *   - /join/qr         → QR share-token join (was /join/qr/page.tsx)
 *   - /register?return → register a brand-new account then join
 *
 * Entry mode is determined by URL params:
 *   ?code=ABC123             → invite-code flow
 *   ?t=<shareToken>&tid=<id> → QR share-token flow
 *   (no params)              → show "enter invite code or scan QR"
 *
 * On successful join/claim, the wizard appends the optional LinkTelegramStep
 * so the user can opt to link their Telegram account (1837-plan).
 */

import { useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { ShieldAlert, KeyRound } from "lucide-react";
import gsap from "gsap";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

import { LinkTelegramStep } from "@/components/onboarding/LinkTelegramStep";
import { QrConfirmStep } from "@/components/join/qr/QrConfirmStep";
import { QrEmailStep } from "@/components/join/qr/QrEmailStep";
import { QrPhoneStep } from "@/components/join/qr/QrPhoneStep";
import { QrPinStep } from "@/components/join/qr/QrPinStep";
import { QrTenantPickerStep } from "@/components/join/qr/QrTenantPickerStep";

import { joinApi, tenantApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useLocale } from "@/lib/locale-context";
import type { JoinGhostMatch } from "@/lib/types";

type InviteStep = "code" | "pin";
type QrStep = "phone" | "tenant" | "pin" | "confirm" | "email" | "linked";

function isSafeReturnUrl(returnUrl: string | null, tenantId: string): boolean {
  // Reject anything that isn't a same-origin /t/<id>/share/* path. Prevents
  // open-redirect to phishing hosts. Owner controls tenantId so this is fine.
  if (!returnUrl) return false;
  if (!returnUrl.startsWith("/")) return false;
  return returnUrl.startsWith(`/t/${tenantId}/share/`);
}

function classifyMode(
  code: string | null,
  shareToken: string | null,
): "invite" | "qr" | "idle" {
  if (shareToken) return "qr";
  if (code) return "invite";
  return "idle";
}

export default function OnboardPage() {
  const router = useRouter();
  const params = useSearchParams();
  const { t } = useLocale();
  const { saveSession } = useAuth();

  const code = params.get("code");
  const shareToken = params.get("t");
  const tenantIdParam = params.get("tid");
  const returnParam = params.get("return");
  const mode = classifyMode(code, shareToken);

  // ---- Invite-code state ----
  const [inviteCode, setInviteCode] = useState(code ?? "");
  const [invitePin, setInvitePin] = useState("");
  const [inviteStep, setInviteStep] = useState<InviteStep>("code");
  const [inviteLoading, setInviteLoading] = useState(false);
  const [lockedOut, setLockedOut] = useState(false);
  const [lockoutMsg, setLockoutMsg] = useState("");

  // ---- QR-share state ----
  const [qrStep, setQrStep] = useState<QrStep>("phone");
  const [matches, setMatches] = useState<JoinGhostMatch[]>([]);
  const [selected, setSelected] = useState<JoinGhostMatch | null>(null);
  const [pinVerified, setPinVerified] = useState(false);

  // ---- Telegram terminal step ----
  const [joinedTenantId, setJoinedTenantId] = useState<string | null>(null);

  const cardRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (cardRef.current) {
      gsap.from(cardRef.current, { opacity: 0, y: 30, duration: 0.5 });
    }
  }, []);

  // ---- Invite handlers ----
  async function handleInviteSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!inviteCode.trim()) {
      toast.error(t("home.enterInviteCode"));
      return;
    }
    if (
      inviteStep === "pin" &&
      (!invitePin.trim() || invitePin.length !== 6 || !/^\d+$/.test(invitePin))
    ) {
      toast.error(t("home.pinHelp"));
      return;
    }
    setInviteLoading(true);
    try {
      const tenant = await tenantApi.join({
        invite_code: inviteCode.trim(),
        pin: inviteStep === "pin" ? invitePin : undefined,
      });
      setJoinedTenantId(tenant.id);
      const target =
        returnParam && isSafeReturnUrl(returnParam, tenant.id)
          ? returnParam
          : `/t/${tenant.id}`;
      void target;
      toast.success(t("home.toast.groupJoined"));
    } catch (err: unknown) {
      const e = err as { status?: number; message?: string };
      if (e.status === 429) {
        setLockedOut(true);
        setLockoutMsg(e.message || t("home.toast.lockout"));
        toast.error(t("home.toast.lockout"));
      } else if (e.status === 400 && e.message?.includes("PIN is required")) {
        setInviteStep("pin");
      } else if (e.message?.includes("Invalid PIN")) {
        toast.error(t("home.toast.invalidPin"));
      } else {
        toast.error(e.message || t("home.toast.invalidInviteCode"));
      }
    } finally {
      setInviteLoading(false);
    }
  }

  // ---- QR handlers ----
  async function handleQrClaim(res: Awaited<ReturnType<typeof joinApi.claim>>) {
    try {
      await saveSession(res);
    } catch (err) {
      console.error("saveSession failed", err);
    }
    if (tenantIdParam) setJoinedTenantId(tenantIdParam);
    toast.success(t("join.qr.success"));
  }

  function postJoinTarget(tenantId: string): string {
    return returnParam && isSafeReturnUrl(returnParam, tenantId)
      ? returnParam
      : `/t/${tenantId}`;
  }

  // ---- Shared render: error card ----
  if (mode === "qr" && (!shareToken || !tenantIdParam)) {
    return (
      <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
        <Card className="max-w-md w-full border-destructive/40">
          <CardHeader className="text-center space-y-2">
            <div className="mx-auto w-12 h-12 rounded-full bg-destructive/10 flex items-center justify-center text-destructive">
              <ShieldAlert size={28} />
            </div>
            <CardTitle>{t("join.qr.invalidLink")}</CardTitle>
            <CardDescription>{t("join.qr.invalidLinkHelp")}</CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  if (lockedOut) {
    return (
      <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
        <Card className="max-w-md w-full border-destructive/55 shadow-lg shadow-destructive/5">
          <CardHeader className="space-y-2 text-center">
            <div className="mx-auto w-12 h-12 rounded-full bg-destructive/10 flex items-center justify-center text-destructive mb-2 animate-pulse">
              <ShieldAlert size={28} />
            </div>
            <CardTitle className="text-2xl font-bold text-destructive">
              Access Locked
            </CardTitle>
            <CardDescription className="font-medium px-4">
              {lockoutMsg}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button className="w-full" onClick={() => router.push("/init")}>
              {t("home.backToHome")}
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
      <div ref={cardRef} className="w-full max-w-md">
        <Card className="shadow-lg">
          <CardHeader>
            <CardTitle className="text-2xl font-bold text-center">
              {mode === "qr"
                ? t("join.qr.title")
                : joinedTenantId
                  ? t("onboard.telegramTitle")
                  : t("home.joinGroup")}
            </CardTitle>
            <CardDescription className="text-center">
              {mode === "qr"
                ? t("join.qr.subtitle")
                : joinedTenantId
                  ? t("onboard.telegramSubtitle")
                  : t("home.joinDesc")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {joinedTenantId ? (
              <LinkTelegramStep
                tenantId={joinedTenantId}
                onLinked={() => router.push(postJoinTarget(joinedTenantId))}
                onSkip={() => router.push(postJoinTarget(joinedTenantId))}
              />
            ) : mode === "qr" ? (
              <QrWizard
                shareToken={shareToken!}
                tenantId={tenantIdParam!}
                qrStep={qrStep}
                setQrStep={setQrStep}
                matches={matches}
                setMatches={setMatches}
                selected={selected}
                setSelected={setSelected}
                pinVerified={pinVerified}
                setPinVerified={setPinVerified}
                onClaim={handleQrClaim}
              />
            ) : (
              <InviteWizard
                inviteStep={inviteStep}
                setInviteStep={setInviteStep}
                inviteCode={inviteCode}
                setInviteCode={setInviteCode}
                invitePin={invitePin}
                setInvitePin={setInvitePin}
                inviteLoading={inviteLoading}
                onSubmit={handleInviteSubmit}
              />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

interface InviteWizardProps {
  inviteStep: InviteStep;
  setInviteStep: (s: InviteStep) => void;
  inviteCode: string;
  setInviteCode: (v: string) => void;
  invitePin: string;
  setInvitePin: (v: string) => void;
  inviteLoading: boolean;
  onSubmit: (e: React.FormEvent) => void;
}

function InviteWizard({
  inviteStep,
  setInviteStep,
  inviteCode,
  setInviteCode,
  invitePin,
  setInvitePin,
  inviteLoading,
  onSubmit,
}: InviteWizardProps) {
  const { t } = useLocale();
  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {inviteStep === "code" ? (
        <div className="space-y-2">
          <label htmlFor="inviteCode" className="text-sm font-medium">
            {t("home.inviteCodeLabel")}
          </label>
          <Input
            id="inviteCode"
            value={inviteCode}
            onChange={(e) => setInviteCode(e.target.value)}
            placeholder={t("home.enterInviteCode")}
            className="font-mono text-center tracking-wider text-base h-11"
            autoFocus
          />
          <p className="text-xs text-muted-foreground">
            {t("home.inviteCodeHelp")}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <label
            htmlFor="pin"
            className="text-sm font-medium flex justify-between"
          >
            <span className="flex items-center gap-1">
              <KeyRound size={14} /> {t("home.pinLabel")}
            </span>
            <span className="text-xs text-muted-foreground font-mono">
              {invitePin.length}/6
            </span>
          </label>
          <Input
            id="pin"
            type="password"
            inputMode="numeric"
            pattern="[0-9]*"
            maxLength={6}
            value={invitePin}
            onChange={(e) =>
              setInvitePin(e.target.value.replace(/\D/g, "").slice(0, 6))
            }
            placeholder={t("home.pinPlaceholder")}
            className="font-mono text-center text-2xl tracking-[1em] pl-[1em] h-12"
            autoFocus
          />
        </div>
      )}

      <div className="flex gap-2">
        {inviteStep === "pin" && (
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              setInviteStep("code");
              setInvitePin("");
            }}
            className="flex-1"
          >
            Back
          </Button>
        )}
        <Button
          type="submit"
          className="flex-1 h-11"
          disabled={
            inviteLoading || (inviteStep === "pin" && invitePin.length !== 6)
          }
        >
          {inviteLoading
            ? t("home.joining")
            : inviteStep === "pin"
              ? t("home.verifyAndJoin")
              : t("home.joinGroup")}
        </Button>
      </div>
    </form>
  );
}

interface QrWizardProps {
  shareToken: string;
  tenantId: string;
  qrStep: QrStep;
  setQrStep: (s: QrStep) => void;
  matches: JoinGhostMatch[];
  setMatches: (m: JoinGhostMatch[]) => void;
  selected: JoinGhostMatch | null;
  setSelected: (m: JoinGhostMatch | null) => void;
  pinVerified: boolean;
  setPinVerified: (v: boolean) => void;
  onClaim: (
    res: Awaited<ReturnType<typeof joinApi.claim>>,
  ) => Promise<void> | void;
}

function QrWizard({
  shareToken,
  tenantId,
  qrStep,
  setQrStep,
  matches,
  setMatches,
  selected,
  setSelected,
  pinVerified,
  setPinVerified,
  onClaim,
}: QrWizardProps) {
  const router = useRouter();
  return (
    <>
      {qrStep === "phone" && (
        <QrPhoneStep
          shareToken={shareToken}
          tenantId={tenantId}
          onMatches={(m) => {
            setMatches(m);
            // No record at all → route to register (user has never been
            // added to this tenant by anyone).
            if (m.length === 0) {
              router.push(
                `/register?return=/onboard?t=${shareToken}&tid=${tenantId}`,
              );
              return;
            }
            // All matches linked → already-registered users. Show the
            // "log in instead" CTA instead of looping them through
            // claim/confirm.
            const linkedOnly = m.every((x) => x.is_linked);
            if (linkedOnly) {
              setQrStep("linked");
              return;
            }
            if (m.length === 1) {
              setSelected(m[0]);
              setQrStep(m[0].has_pin ? "pin" : "confirm");
              return;
            }
            setQrStep("tenant");
          }}
          onError={(msg) => toast.error(msg)}
        />
      )}

      {qrStep === "tenant" && (
        <QrTenantPickerStep
          matches={matches}
          onPick={(m) => {
            setSelected(m);
            setQrStep(m.has_pin ? "pin" : "confirm");
          }}
          onBack={() => setQrStep("phone")}
        />
      )}

      {qrStep === "pin" && selected && (
        <QrPinStep
          shareToken={shareToken}
          tenantId={tenantId}
          memberId={selected.member_id}
          onVerified={() => {
            setPinVerified(true);
            setQrStep("confirm");
          }}
          onError={(msg) => toast.error(msg)}
          onBack={() => setQrStep(matches.length > 1 ? "tenant" : "phone")}
        />
      )}

      {qrStep === "linked" && (
        <Card className="border-primary/10 shadow-2xl shadow-primary/5 bg-card/80 backdrop-blur-xl rounded-3xl overflow-hidden">
          <CardContent className="p-6 lg:p-8 space-y-5 text-center">
            <div className="mx-auto w-12 h-12 rounded-full bg-primary/10 flex items-center justify-center text-primary">
              <ShieldAlert size={24} />
            </div>
            <div className="space-y-2">
              <h2 className="text-xl lg:text-2xl font-serif font-black tracking-tighter">
                {t("join.qr.linkedTitle")}
              </h2>
              <p className="text-sm text-muted-foreground leading-relaxed">
                {t("join.qr.linkedBody")}
              </p>
            </div>
            <div className="space-y-2">
              <Button
                type="button"
                className="w-full h-11 rounded-xl"
                onClick={() => {
                  const params = new URLSearchParams({});
                  if (tenantIdParam) params.set("tid", tenantIdParam);
                  if (shareToken) params.set("t", shareToken);
                  if (returnParam) params.set("return", returnParam);
                  router.push(`/login?${params.toString()}`);
                }}
              >
                {t("join.qr.linkedLogin")}
              </Button>
              <button
                type="button"
                onClick={() => {
                  setMatches([]);
                  setSelected(null);
                  setQrStep("phone");
                }}
                className="text-xs font-medium italic text-primary hover:underline underline-offset-4"
              >
                {t("join.qr.linkedDifferentPhone")}
              </button>
            </div>
          </CardContent>
        </Card>
      )}

      {qrStep === "confirm" && selected && (
        <QrConfirmStep
          match={selected}
          onConfirm={() => setQrStep("email")}
          onCancel={() => {
            setSelected(null);
            setPinVerified(false);
            setQrStep("phone");
          }}
        />
      )}

      {qrStep === "email" && selected && (
        <QrEmailStep
          shareToken={shareToken}
          tenantId={tenantId}
          memberId={selected.member_id}
          requiresPin={selected.has_pin}
          pinVerified={pinVerified}
          onSuccess={onClaim}
          onError={(msg) => toast.error(msg)}
          onBack={() => setQrStep("confirm")}
        />
      )}
    </>
  );
}
