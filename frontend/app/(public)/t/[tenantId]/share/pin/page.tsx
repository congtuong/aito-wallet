"use client";

import { Suspense, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { ChevronRight, Loader2, Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { tenantApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

function PinCaptureInner() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const tenantId = params.tenantId as string;
  const shareToken = searchParams.get("share_token");
  const inviteCode = searchParams.get("code") ?? undefined;
  const { t } = useLocale();

  const [pin, setPin] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!shareToken) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-6">
        <EmptyState
          icon={<Lock className="h-10 w-10" />}
          title={t("share.pin.missingLink")}
          body={t("share.missingLinkDesc")}
          primaryCta={{
            label: t("share.missingLinkCta"),
            href: "/",
          }}
        />
      </div>
    );
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pin.length < 4) {
      toast.error(t("share.pin.tooShort"));
      return;
    }
    setSubmitting(true);
    try {
      await tenantApi.join({
        tenant_id: tenantId,
        share_token: shareToken,
        invite_code: inviteCode,
        pin,
      });
      toast.success(t("share.pin.success"));
      router.refresh();
      router.push(`/t/${tenantId}/share/dashboard`);
    } catch (err: unknown) {
      const e = err as { status?: number; message?: string };
      if (e.status === 401 || e.status === 403) {
        toast.error(t("share.pin.expired"));
      } else {
        toast.error(
          e.message ?? t("share.pin.submitFailed"),
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex items-center justify-center px-6 py-12">
      <div className="w-full max-w-md">
        <Card className="border-primary/10 shadow-lg shadow-primary/[0.02] bg-card/80 backdrop-blur-xl rounded-3xl overflow-hidden">
          <CardContent className="p-6 lg:p-8 space-y-6">
            <div className="space-y-1">
              <p className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground">
                {t("share.eyebrow")}
              </p>
              <h1 className="text-2xl lg:text-3xl font-serif font-black tracking-tighter">
                {t("share.pin.title")}
              </h1>
              <p className="text-sm text-muted-foreground leading-relaxed">
                {t("share.pin.body")}
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <Input
                type="password"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]*"
                maxLength={6}
                minLength={4}
                value={pin}
                onChange={(e) =>
                  setPin(e.target.value.replace(/\D/g, "").slice(0, 6))
                }
                placeholder={t("share.pin.placeholder")}
                className="h-12 text-center text-lg tracking-[0.5em] font-mono rounded-xl"
                disabled={submitting}
                autoFocus
              />

              <Button
                type="submit"
                variant="primary-glow"
                className="w-full h-12 text-base font-bold rounded-xl"
                disabled={submitting || pin.length < 4}
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <>
                    {t("share.pin.submit")}
                    <ChevronRight className="ml-2 h-5 w-5" />
                  </>
                )}
              </Button>
            </form>

            <p className="text-center text-xs text-muted-foreground/80">
              {t("share.legal")}
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export default function TenantSharePinPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col items-center justify-center min-h-screen bg-background">
          <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        </div>
      }
    >
      <PinCaptureInner />
    </Suspense>
  );
}