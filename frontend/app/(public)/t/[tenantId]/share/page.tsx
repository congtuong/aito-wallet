"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  ArrowLeft,
  ChevronRight,
  Loader2,
  Lock,
  Phone,
  Search,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  MemberInitialAvatar,
  type MemberInitialAvatarSize,
} from "@/components/ui/member-initial-avatar";
import { PinInput } from "@/components/ui/pin-input";
import { ghostApi, setTokens } from "@/lib/api";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { TabTransition } from "@/components/motion/TabTransition";
import { useLocale } from "@/lib/locale-context";
import {
  captureShareTokenFromUrl,
  clearShareToken,
  getShareToken,
} from "@/lib/share-token";
import type { PublicMemberResponse } from "@/lib/types";

type Step = "select" | "auth";

export default function TenantSharePage() {
  const params = useParams();
  const router = useRouter();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();

  const [members, setMembers] = useState<PublicMemberResponse[]>([]);
  const [tenantName, setTenantName] = useState<string | null>(null);
  const [inviteCode, setInviteCode] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [hasToken, setHasToken] = useState(true);
  const [search, setSearch] = useState("");
  const [selectedMember, setSelectedMember] =
    useState<PublicMemberResponse | null>(null);
  const [step, setStep] = useState<Step>("select");
  const [pin, setPin] = useState("");
  const [phone, setPhone] = useState("");
  const [isVerifyingPhone, setIsVerifyingPhone] = useState(false);
  const [isAuthLoading, setIsAuthLoading] = useState(false);

  useEffect(() => {
    const captured = captureShareTokenFromUrl(tenantId);
    const shareToken = captured ?? getShareToken(tenantId);
    setHasToken(shareToken !== null);
    if (shareToken === null) {
      setLoading(false);
      return;
    }
    // Brand panel — fetch the tenant name once. Non-blocking: if it fails
    // we keep the raw id as a fallback so the page still renders.
    ghostApi
      .getPublicTenant(tenantId, shareToken)
      .then((res) => {
        setTenantName(res.name);
        setInviteCode(res.invite_code);
      })
      .catch(() => {});
    loadMembers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId]);

  async function loadMembers() {
    const shareToken = getShareToken(tenantId);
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
    setPin("");
    setPhone("");
    setIsVerifyingPhone(!member.has_pin);
    setStep("auth");
  };

  const handleBackToSelect = () => {
    setStep("select");
    setSelectedMember(null);
    setIsVerifyingPhone(false);
    setPin("");
    setPhone("");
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

      setTokens(res.access_token, undefined, { skipEvent: true });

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
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-muted-foreground animate-pulse">
          {t("ghost.share.loadingData")}
        </p>
      </div>
    );
  }

  if (!hasToken) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-6">
        <EmptyState
          icon={<Lock className="h-10 w-10" />}
          title={t("ghost.share.missingLink")}
          body={t("ghost.share.missingLinkDesc")}
          primaryCta={{
            label: t("ghost.share.missingLinkCta"),
            href: "/",
          }}
        />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background selection:bg-primary/10">
      <div className="grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] min-h-screen">
        {/* Brand panel — full-height on lg+, collapses to a top band on mobile. */}
        <aside className="relative bg-primary/5 border-b lg:border-b-0 lg:border-r border-primary/10 px-6 py-8 lg:px-12 lg:py-16 flex flex-col justify-between gap-10">
          <div>
            <p className="inline-block px-3 py-1 rounded-full bg-primary/10 border border-primary/15 text-[11px] font-bold tracking-[0.18em] uppercase text-primary">
              {t("ghost.share.badmintonManagement")}
            </p>
            <h1 className="mt-6 text-4xl lg:text-6xl font-serif font-black tracking-tighter leading-[0.95]">
              {t("ghost.share.title")}
            </h1>
            <p className="mt-4 text-muted-foreground text-base lg:text-lg max-w-md leading-relaxed">
              {t("ghost.share.subtitle")}
            </p>
          </div>
          <p className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground truncate">
            {tenantName ?? tenantId}
          </p>
        </aside>

        {/* Auth panel — member list (collapsed) + PIN entry (inline). */}
        <main className="px-6 py-8 lg:px-12 lg:py-16 flex items-start lg:items-center justify-center">
          <div className="w-full max-w-md">
            <StaggerReveal>
              <TabTransition
                tabKey={step}
                direction={step === "auth" ? "forward" : "back"}
              >
                {step === "select" ? (
                  <Card className="border-primary/10 shadow-lg shadow-primary/[0.02] bg-card/80 backdrop-blur-xl rounded-3xl overflow-hidden">
                    <CardContent className="p-6 lg:p-8 space-y-6">
                      <div className="space-y-1">
                        <p className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground">
                          {t("ghost.portal.memberPortal")}
                        </p>
                        <h2 className="text-2xl lg:text-3xl font-serif font-black tracking-tighter">
                          {t("ghost.share.title")}
                        </h2>
                      </div>

                      <div className="relative">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-muted-foreground" />
                        <Input
                          placeholder={t("ghost.share.searchMember")}
                          aria-label={t("ghost.share.searchMember")}
                          className="pl-12 h-12 bg-background border-primary/10 rounded-xl"
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                        />
                      </div>

                      {inviteCode && (
                        <button
                          type="button"
                          onClick={() => {
                            const params = new URLSearchParams({
                              code: inviteCode,
                              t: getShareToken(tenantId) ?? "",
                              tid: tenantId,
                              return: `/t/${tenantId}/share/dashboard`,
                            });
                            router.push(`/onboard?${params.toString()}`);
                          }}
                          className="text-xs font-medium italic text-primary hover:underline underline-offset-4 self-start"
                        >
                          {t("ghost.share.onboardHelper")}
                        </button>
                      )}

                      {filteredMembers.length > 0 ? (
                        <ul className="space-y-2 max-h-[55vh] overflow-y-auto pr-1">
                          {filteredMembers.map((member) => (
                            <li key={member.id}>
                              <button
                                type="button"
                                onClick={() => handleSelectMember(member)}
                                className="w-full flex items-center gap-4 p-3 rounded-2xl bg-background border border-primary/5 hover:border-primary/30 hover:bg-primary/[0.02] transition-all text-left group"
                              >
                                <MemberInitialAvatar
                                  name={member.name}
                                  size="md"
                                />
                                <div className="min-w-0 flex-1">
                                  <span className="block text-base font-medium tracking-tight truncate">
                                    {member.name}
                                  </span>
                                  <span className="block text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground">
                                    {t("ghost.share.member")}
                                  </span>
                                </div>
                                <ChevronRight className="h-5 w-5 text-muted-foreground group-hover:text-primary group-hover:translate-x-0.5 transition-all" />
                              </button>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <div className="space-y-3">
                          <EmptyState
                            icon={<Search className="h-8 w-8" />}
                            title={t("ghost.share.noMatching")}
                          />
                          {search.trim().length > 0 && inviteCode && (
                            <button
                              type="button"
                              onClick={() => {
                                const params = new URLSearchParams({
                                  code: inviteCode,
                                  t: getShareToken(tenantId) ?? "",
                                  tid: tenantId,
                                  return: `/t/${tenantId}/share/dashboard`,
                                });
                                router.push(`/onboard?${params.toString()}`);
                              }}
                              className="text-xs font-medium italic text-primary hover:underline underline-offset-4 self-start block"
                            >
                              {t("ghost.share.notInList")}{" "}
                              {t("ghost.share.onboardCta").toLowerCase()}
                            </button>
                          )}
                        </div>
                      )}

                      {members.length === 0 && inviteCode && (
                        <div className="rounded-2xl border border-primary/10 bg-primary/[0.03] p-4 space-y-3">
                          <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-primary">
                            {t("ghost.share.onboardBadge")}
                          </p>
                          <p className="text-sm text-foreground leading-relaxed">
                            {t("ghost.share.onboardBody")}
                          </p>
                          <Button
                            type="button"
                            variant="primary-glow"
                            className="w-full h-11 rounded-xl"
                            onClick={() => {
                              const params = new URLSearchParams({
                                code: inviteCode,
                                t: getShareToken(tenantId) ?? "",
                                tid: tenantId,
                                return: `/t/${tenantId}/share/dashboard`,
                              });
                              router.push(`/onboard?${params.toString()}`);
                            }}
                          >
                            {t("ghost.share.onboardCta")}
                          </Button>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ) : (
                  <Card className="border-primary/10 shadow-2xl shadow-primary/5 bg-card/80 backdrop-blur-xl rounded-3xl overflow-hidden">
                    <CardContent className="p-6 lg:p-8 space-y-6">
                      <button
                        type="button"
                        onClick={handleBackToSelect}
                        aria-label={t("common.goBack")}
                        className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-muted-foreground hover:text-foreground transition-colors"
                      >
                        <ArrowLeft className="h-4 w-4" />
                        {t("common.goBack")}
                      </button>

                      <div className="flex items-center gap-3">
                        <MemberInitialAvatar
                          name={selectedMember?.name}
                          size="lg"
                        />
                        <div className="min-w-0">
                          <p className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground">
                            {t("ghost.share.accessingAccount")}
                          </p>
                          <p className="text-xl font-heading font-bold truncate">
                            {selectedMember?.name}
                          </p>
                        </div>
                      </div>

                      <form onSubmit={handleVerify} className="space-y-6">
                        {isVerifyingPhone && (
                          <div className="space-y-2">
                            <Label
                              htmlFor="share-phone"
                              className="text-xs font-bold uppercase tracking-[0.18em] text-muted-foreground flex items-center gap-2"
                            >
                              <Phone className="h-3.5 w-3.5" />
                              {t("ghost.share.registeredPhone")}
                            </Label>
                            <Input
                              id="share-phone"
                              type="tel"
                              placeholder={t("ghost.share.phonePlaceholder")}
                              aria-label={t("ghost.share.registeredPhone")}
                              value={phone}
                              onChange={(e) => setPhone(e.target.value)}
                              required
                              className="h-12 rounded-xl"
                            />
                            <p className="text-xs text-muted-foreground/80">
                              {t("ghost.share.phoneHint")}
                            </p>
                          </div>
                        )}

                        <div className="space-y-3">
                          <Label
                            htmlFor="share-pin"
                            className="text-xs font-bold uppercase tracking-[0.18em] text-muted-foreground flex items-center gap-2 justify-center"
                          >
                            <ShieldCheck className="h-3.5 w-3.5" />
                            {isVerifyingPhone
                              ? t("ghost.share.createPin")
                              : t("ghost.share.enterPin")}
                          </Label>
                          <div className="flex justify-center">
                            <PinInput
                              id="share-pin"
                              placeholder="••••••"
                              className="text-center text-4xl tracking-[0.6em] font-mono h-20 bg-transparent border border-primary/10 rounded-xl focus-visible:ring-2 focus-visible:ring-primary/40 w-full max-w-[280px] pl-[0.6em]"
                              value={pin}
                              autoFocus
                              onValueChange={setPin}
                              required
                              aria-label={
                                isVerifyingPhone
                                  ? t("ghost.share.createPin")
                                  : t("ghost.share.enterPin")
                              }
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
                          variant="primary-glow"
                          className="w-full h-14 text-base font-bold rounded-xl"
                          disabled={isAuthLoading || pin.length < 6}
                        >
                          {isAuthLoading ? (
                            <span className="inline-flex items-center gap-2">
                              <Loader2 className="h-4 w-4 animate-spin" />
                              {t("ghost.share.processing")}
                            </span>
                          ) : isVerifyingPhone ? (
                            t("ghost.share.setUpAndLogin")
                          ) : (
                            t("ghost.share.accessPortal")
                          )}
                        </Button>
                      </form>
                    </CardContent>
                  </Card>
                )}
              </TabTransition>
            </StaggerReveal>
          </div>
        </main>
      </div>
    </div>
  );
}

// MemberInitialAvatarSize is re-exported so other portal pages can reference
// the canonical size list without re-importing the primitive directly.
export type { MemberInitialAvatarSize };
