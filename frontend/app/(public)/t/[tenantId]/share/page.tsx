"use client";

import { useState, useEffect, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import { ghostApi, formatVnd, setTokens } from "@/lib/api";
import {
  captureShareTokenFromUrl,
  getShareToken,
  clearShareToken,
} from "@/lib/share-token";
import { PublicMemberResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PinInput } from "@/components/ui/pin-input";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { toast } from "sonner";
import {
  Search,
  Lock,
  User,
  Phone,
  ChevronRight,
  ArrowLeft,
} from "lucide-react";
import gsap from "gsap";
import { useLocale } from "@/lib/locale-context";
import { E } from "@/lib/motion/tokens";

export default function TenantSharePage() {
  const params = useParams();
  const router = useRouter();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();

  const [members, setMembers] = useState<PublicMemberResponse[]>([]);
  const [loading, setLoading] = useState(true);
  // True when neither the URL nor localStorage provided a share_token for this
  // tenant. Drives the dedicated "missing invite link" UI; prevents a 422 from
  // the ghost API (which requires `share_token` as a UUID query param).
  const [hasToken, setHasToken] = useState(true);
  const [search, setSearch] = useState("");
  const [selectedMember, setSelectedMember] =
    useState<PublicMemberResponse | null>(null);
  const [step, setStep] = useState<"select" | "auth">("select");
  const [pin, setPin] = useState("");
  const [phone, setPhone] = useState("");
  const [isVerifyingPhone, setIsVerifyingPhone] = useState(false);
  const [isAuthLoading, setIsAuthLoading] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const heroRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);

  // Capture ?share_token=... from the URL on mount so it's available for every
  // ghost API call on this page. The param is stripped from the URL after capture.
  useEffect(() => {
    const captured = captureShareTokenFromUrl(tenantId);
    // captured is null when URL had no ?share_token= AND localStorage is empty.
    // In that case, skip the API call entirely and surface the missing-link UI.
    setHasToken(captured !== null || getShareToken(tenantId) !== null);
    if (captured === null && getShareToken(tenantId) === null) {
      setLoading(false);
      return;
    }
    loadMembers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId]);

  useEffect(() => {
    if (!loading && step === "select" && containerRef.current) {
      const tl = gsap.timeline();
      tl.fromTo(
        heroRef.current,
        { opacity: 0, y: -20 },
        { opacity: 1, y: 0, duration: 0.6, ease: E.expo },
      ).fromTo(
        listRef.current,
        { opacity: 0, y: 20 },
        { opacity: 1, y: 0, duration: 0.6, ease: E.expo },
        "-=0.4",
      );
    }
  }, [loading, step]);

  useEffect(() => {
    if (step === "auth" && cardRef.current) {
      gsap.fromTo(
        cardRef.current,
        { opacity: 0, scale: 0.95 },
        { opacity: 1, scale: 1, duration: 0.5, ease: "back.out(1.7)" },
      );
    }
  }, [step]);

  async function loadMembers() {
    const shareToken = getShareToken(tenantId);
    // Guard: missing token would trigger a 422 (FastAPI UUID validation on
    // required query). Treat it as "no link" UX instead of a broken API call.
    if (!shareToken) {
      setLoading(false);
      return;
    }
    try {
      const data = await ghostApi.listMembers(tenantId, shareToken);
      setMembers(data);
    } catch (err: unknown) {
      const error = err as { status?: number };
      if (error?.status === 401 || error?.status === 422) {
        // 401: token revoked server-side (rotation).
        // 422: token missing or malformed (defensive — should be guarded above).
        clearShareToken(tenantId);
        toast.error(t("events.subscribe.invalidLink"));
      } else {
        toast.error(t("ghost.share.couldNotLoadMembers"));
      }
    } finally {
      setLoading(false);
    }
  }

  const filteredMembers = members.filter((m) =>
    m.name.toLowerCase().includes(search.toLowerCase()),
  );

  const handleSelectMember = (member: PublicMemberResponse) => {
    setSelectedMember(member);
    setStep("auth");
    if (!member.has_pin) {
      setIsVerifyingPhone(true);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedMember) return;

    const shareToken = getShareToken(tenantId);
    setIsAuthLoading(true);
    try {
      if (isVerifyingPhone) {
        await ghostApi.setPin(
          {
            member_id: selectedMember.id,
            phone,
            pin,
          },
          shareToken,
        );
        toast.success(t("ghost.share.pinSetSuccess"));
      }

      const res = await ghostApi.verify(
        {
          member_id: selectedMember.id,
          pin,
        },
        shareToken,
      );

      setTokens(res.access_token, undefined, { skipEvent: true, ghost: true });

      toast.success(t("ghost.share.loginSuccess"));
      window.location.href = `/t/${tenantId}/share/dashboard`;
    } catch (err: unknown) {
      const error = err as { status?: number; message?: string };
      if (error.status === 400 && error.message?.includes("PIN not set")) {
        setIsVerifyingPhone(true);
        toast.info(t("ghost.share.pinNotSet"));
      } else if (error.status === 401) {
        clearShareToken(tenantId);
        toast.error(t("events.subscribe.invalidLink"));
      } else {
        toast.error(t("ghost.share.invalidInfo"));
      }
    } finally {
      setIsAuthLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-background">
        <div className="h-8 w-8 animate-spin border-4 border-primary border-t-transparent rounded-full mb-4" />
        <p className="text-muted-foreground animate-pulse">
          {t("ghost.share.loadingData")}
        </p>
      </div>
    );
  }

  if (!hasToken) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-6">
        <div className="max-w-md w-full text-center space-y-6">
          <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/5 border border-primary/10 mx-auto">
            <Lock className="h-8 w-8 text-primary" />
          </div>
          <h1 className="text-3xl font-heading font-bold tracking-tight">
            {t("ghost.share.missingLink")}
          </h1>
          <p className="text-muted-foreground">
            {t("ghost.share.missingLinkDesc")}
          </p>
          <Button
            onClick={() => router.push("/")}
            className="h-12 px-6 rounded-xl"
          >
            {t("ghost.share.missingLinkCta")}
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="min-h-screen bg-background selection:bg-primary/10"
    >
      {/* Background Decor */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none -z-10">
        <div className="absolute -top-[10%] -left-[10%] w-[40%] h-[40%] bg-primary/5 rounded-full blur-[120px]" />
        <div className="absolute -bottom-[10%] -right-[10%] w-[40%] h-[40%] bg-primary/5 rounded-full blur-[120px]" />
      </div>

      <div className="max-w-2xl mx-auto px-6 py-12 lg:py-24 space-y-12">
        {step === "select" ? (
          <>
            <div ref={heroRef} className="text-center space-y-4">
              <div className="inline-block px-3 py-1 rounded-full bg-primary/5 border border-primary/10 text-xs font-medium tracking-wider uppercase mb-2">
                {t("ghost.share.badmintonManagement")}
              </div>
              <h1 className="text-4xl lg:text-6xl font-heading font-bold tracking-tight">
                {t("ghost.share.title")}
              </h1>
              <p className="text-muted-foreground text-lg max-w-md mx-auto">
                {t("ghost.share.subtitle")}
              </p>
            </div>

            <div ref={listRef} className="space-y-6">
              <div className="relative group">
                <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <Input
                  placeholder={t("ghost.share.searchMember")}
                  className="pl-12 h-14 bg-card/50 backdrop-blur-sm border-primary/10 rounded-2xl text-lg focus:ring-primary/20 transition-all shadow-sm group-hover:border-primary/20"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>

              <div className="grid gap-3">
                {filteredMembers.map((member) => (
                  <button
                    key={member.id}
                    onClick={() => handleSelectMember(member)}
                    className="flex items-center justify-between p-5 rounded-2xl bg-card border border-primary/5 hover:border-primary/20 hover:bg-primary/[0.02] hover:shadow-lg hover:shadow-primary/5 transition-all duration-300 text-left group"
                  >
                    <div className="flex items-center space-x-4">
                      <div className="h-12 w-12 rounded-xl bg-primary/5 border border-primary/10 flex items-center justify-center group-hover:bg-primary group-hover:text-primary-foreground transition-all duration-300">
                        <User className="h-6 w-6" />
                      </div>
                      <div>
                        <span className="text-lg font-medium tracking-tight block">
                          {member.name}
                        </span>
                        <span className="text-xs text-muted-foreground uppercase tracking-widest">
                          {t("ghost.share.member")}
                        </span>
                      </div>
                    </div>
                    <ChevronRight className="h-5 w-5 text-muted-foreground group-hover:text-primary group-hover:translate-x-1 transition-all" />
                  </button>
                ))}
                {filteredMembers.length === 0 && (
                  <div className="text-center py-12 space-y-4">
                    <div className="h-16 w-16 bg-muted rounded-full flex items-center justify-center mx-auto opacity-50">
                      <Search className="h-8 w-8 text-muted-foreground" />
                    </div>
                    <p className="text-muted-foreground font-medium">
                      {t("ghost.share.noMatching")}
                    </p>
                  </div>
                )}
              </div>
            </div>
          </>
        ) : (
          <div ref={cardRef} className="max-w-md mx-auto">
            <Card className="border-primary/10 shadow-2xl shadow-primary/5 bg-card/80 backdrop-blur-xl overflow-hidden rounded-3xl">
              <CardHeader className="space-y-6 pb-8">
                <button
                  onClick={() => {
                    setStep("select");
                    setIsVerifyingPhone(false);
                    setPin("");
                    setPhone("");
                  }}
                  className="w-10 h-10 rounded-full bg-primary/5 border border-primary/10 flex items-center justify-center hover:bg-primary hover:text-primary-foreground transition-all duration-300 group"
                >
                  <ArrowLeft className="h-5 w-5" />
                </button>
                <div className="space-y-2">
                  <CardTitle className="text-3xl font-heading font-bold tracking-tight flex items-center">
                    <Lock className="h-8 w-8 mr-3 text-primary" />
                    {isVerifyingPhone
                      ? t("ghost.share.verification")
                      : t("ghost.share.security")}
                  </CardTitle>
                  <p className="text-muted-foreground">
                    {t("ghost.share.accessingAccount")}{" "}
                    <span className="font-semibold text-foreground">
                      {selectedMember?.name}
                    </span>
                  </p>
                </div>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleVerify} className="space-y-8">
                  {isVerifyingPhone && (
                    <div className="space-y-3 animate-in fade-in slide-in-from-top-2 duration-500">
                      <label className="text-sm font-semibold uppercase tracking-wider text-muted-foreground flex items-center">
                        <Phone className="h-4 w-4 mr-2" />
                        {t("ghost.share.registeredPhone")}
                      </label>
                      <Input
                        type="tel"
                        placeholder={t("ghost.share.phonePlaceholder")}
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        required
                        className="h-14 bg-primary/5 border-none rounded-xl text-lg focus:ring-primary/20"
                      />
                      <p className="text-xs text-muted-foreground/60 italic">
                        {t("ghost.share.phoneHint")}
                      </p>
                    </div>
                  )}

                  <div className="space-y-4">
                    <label className="text-sm font-semibold uppercase tracking-wider text-muted-foreground block text-center">
                      {isVerifyingPhone
                        ? t("ghost.share.createPin")
                        : t("ghost.share.enterPin")}
                    </label>
                    <div className="flex justify-center items-center">
                      <PinInput
                        placeholder="••••"
                        className="text-center text-5xl tracking-[0.75em] font-mono h-24 bg-transparent border-none focus-visible:ring-0 w-full max-w-[320px] mx-auto pl-[0.75em] focus:placeholder-transparent transition-all"
                        value={pin}
                        autoFocus
                        onValueChange={setPin}
                        required
                      />
                    </div>
                    {!isVerifyingPhone && (
                      <p className="text-center text-xs text-muted-foreground">
                        {t("ghost.share.pinHint")}
                      </p>
                    )}
                  </div>

                  <Button
                    type="submit"
                    className="w-full h-16 text-lg font-bold rounded-2xl bg-primary text-primary-foreground hover:scale-[1.02] active:scale-[0.98] transition-all shadow-xl shadow-primary/20"
                    disabled={isAuthLoading || pin.length < 4}
                  >
                    {isAuthLoading ? (
                      <div className="flex items-center space-x-2">
                        <div className="h-4 w-4 animate-spin border-2 border-primary-foreground border-t-transparent rounded-full" />
                        <span>{t("ghost.share.processing")}</span>
                      </div>
                    ) : isVerifyingPhone ? (
                      t("ghost.share.setUpAndLogin")
                    ) : (
                      t("ghost.share.accessPortal")
                    )}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
