"use client";

import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Loader2,
  LogOut,
  MapPin,
  RefreshCw,
  UserCheck,
  Users,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ghostApi, ghostEventApi } from "@/lib/api";
import {
  captureShareTokenFromUrl,
  getShareToken,
  clearShareToken,
} from "@/lib/share-token";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import type { AppLocale } from "@/lib/i18n";
import type { EventPublicView, MemberResponse } from "@/lib/types";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { MemberInitialAvatar } from "@/components/ui/member-initial-avatar";
import { StaggerReveal } from "@/components/motion/StaggerReveal";

function GhostEventInner({
  tenantId,
  eventId,
}: {
  tenantId: string;
  eventId: string;
}) {
  const router = useRouter();
  const { t, locale } = useLocale() as {
    t: (k: string, opts?: Record<string, unknown>) => string;
    locale: AppLocale;
  };
  const intlLocale = toIntlLocale(locale);

  const [me, setMe] = useState<MemberResponse | null>(null);
  const [view, setView] = useState<EventPublicView | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const shareToken = getShareToken(tenantId);
    setLoading(true);
    try {
      const [meRes, ev] = await Promise.all([
        ghostApi.getMe(tenantId, shareToken),
        ghostEventApi.get(eventId, shareToken),
      ]);
      setMe(meRes);
      setView(ev);
    } catch (err: unknown) {
      console.error(err);
      const error = err as { status?: number };
      if (error?.status === 401) {
        // Ghost JWT expired or revoked. Wipe the JWT only — NOT the
        // share_token (the share link itself is still valid; the user
        // just needs to re-authenticate via PIN).
        localStorage.removeItem("accessToken");
        toast.error(t("events.subscribe.invalidLink"));
      } else {
        toast.error(t("events.ghost.loadFailed"));
      }
      router.push(`/t/${tenantId}/share`);
    } finally {
      setLoading(false);
    }
  }, [eventId, tenantId, router, t]);

  useEffect(() => {
    captureShareTokenFromUrl(tenantId);
    refresh();
  }, [refresh]);

  const handleLogout = () => {
    if (typeof window !== "undefined") {
      // Single JWT slot — same key the rest of the app uses. The legacy
      // keys below were no-ops in the current build but kept defensive
      // in case other code reads them.
      localStorage.removeItem("accessToken");
      localStorage.removeItem("ghost_token");
      localStorage.removeItem("ghost_member_id");
      localStorage.removeItem("ghost_tenant_id");
    }
    router.push(`/t/${tenantId}/share`);
  };

  const castVote = async () => {
    setBusy(true);
    try {
      await ghostEventApi.vote(eventId, getShareToken(tenantId));
      toast.success(t("events.ghost.joinedCta"));
      await refresh();
    } catch (err: unknown) {
      console.error(err);
      const error = err as { status?: number };
      if (error?.status === 401) {
        clearShareToken(tenantId);
        toast.error(t("events.subscribe.invalidLink"));
        router.push(`/t/${tenantId}/share`);
      } else {
        toast.error(t("events.ghost.joinFailed"));
      }
    } finally {
      setBusy(false);
    }
  };

  const retractVote = async () => {
    setBusy(true);
    try {
      await ghostEventApi.unvote(eventId, getShareToken(tenantId));
      toast.success(t("events.ghost.retractCta"));
      await refresh();
    } catch (err: unknown) {
      console.error(err);
      const error = err as { status?: number };
      if (error?.status === 401) {
        clearShareToken(tenantId);
        toast.error(t("events.subscribe.invalidLink"));
        router.push(`/t/${tenantId}/share`);
      } else {
        toast.error(t("events.ghost.leaveFailed"));
      }
    } finally {
      setBusy(false);
    }
  };

  if (loading || !view) {
    return (
      <div className="flex items-center justify-center min-h-[40vh] text-sm text-muted-foreground">
        <Loader2 className="h-6 w-6 animate-spin mr-2" />
        {t("events.ghost.loadingEvent")}
      </div>
    );
  }

  const closed = view.status !== "open";
  const showStickyCta = !closed && !view.my_vote;

  return (
    <StaggerReveal>
      <div className="max-w-2xl mx-auto p-4 space-y-4 pb-32">
        {/* Sticky header — back button + role chip + avatar dropdown. */}
        <div className="sticky top-0 z-10 bg-background/95 backdrop-blur -mx-4 px-4 py-3 border-b border-border flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <Link href={`/t/${tenantId}/share`} aria-label={t("common.goBack")}>
              <Button
                variant="ghost"
                size="icon"
                className="h-9 w-9 rounded-lg"
              >
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <span className="font-medium truncate">{me?.name}</span>
            {me?.role && (
              <Badge variant="secondary" className="capitalize text-[10px]">
                {me.role}
              </Badge>
            )}
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                aria-label={t("ghost.portal.menuAria")}
                className="rounded-full outline-none ring-offset-background focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
              >
                <MemberInitialAvatar name={me?.name} size="sm" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="min-w-[180px]">
              <DropdownMenuItem onSelect={() => void refresh()}>
                <RefreshCw className="h-4 w-4" />
                {t("ghost.portal.refresh")}
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={handleLogout}>
                <LogOut className="h-4 w-4" />
                {t("ghost.portal.signOut")}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>

        {/* Hero card — display-serif title + EventStatusPill aligned right. */}
        <div>
          <Card className="bg-card">
            <CardContent className="p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <h1 className="text-2xl lg:text-3xl font-serif font-black tracking-tighter min-w-0 leading-tight">
                  {view.title}
                </h1>
                <EventStatusPill status={view.status} />
              </div>

              {view.description && (
                <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                  {view.description}
                </p>
              )}

              {(view.start_time || view.end_time) && (
                <div className="flex items-start gap-2 text-sm text-muted-foreground">
                  <CalendarDays className="h-4 w-4 shrink-0 mt-0.5" />
                  <div className="space-y-0.5 font-mono tabular-nums">
                    {view.start_time && (
                      <span>
                        {new Date(view.start_time).toLocaleString(intlLocale, {
                          dateStyle: "medium",
                          timeStyle: "short",
                        })}
                      </span>
                    )}
                    {view.end_time && (
                      <span className="block text-xs">
                        →{" "}
                        {new Date(view.end_time).toLocaleString(intlLocale, {
                          dateStyle: "medium",
                          timeStyle: "short",
                        })}
                      </span>
                    )}
                  </div>
                </div>
              )}

              {view.location && (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <MapPin className="h-4 w-4 shrink-0" />
                  <span>{view.location}</span>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Voters — avatar stack + count chip; fallback to Users icon at 0. */}
        <div>
          <Card className="bg-card">
            <CardContent className="p-4 flex items-center gap-3">
              {view.vote_count > 0 ? (
                <div className="flex -space-x-2">
                  {view.my_vote && (
                    <MemberInitialAvatar
                      name={view.my_vote.voter_name_snapshot}
                      size="sm"
                      className="ring-2 ring-card"
                    />
                  )}
                  <span className="h-8 px-2 inline-flex items-center justify-center rounded-full bg-primary/10 border border-primary/15 text-primary text-xs font-bold tabular-nums ring-2 ring-card">
                    +{view.vote_count}
                  </span>
                </div>
              ) : (
                <div className="h-10 w-10 rounded-md bg-primary/10 text-primary flex items-center justify-center">
                  <Users className="h-5 w-5" />
                </div>
              )}
              <div>
                <p className="text-sm font-medium">
                  {t("events.detail.voters")}
                </p>
                <p className="text-2xl font-semibold tabular-nums">
                  {view.vote_count}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Actions — in-flow on desktop, sticky bottom on mobile when eligible. */}
        <div
          className={`space-y-2 ${showStickyCta ? "sm:static fixed bottom-0 inset-x-0 bg-background/95 backdrop-blur-md border-t border-border p-4 z-20" : ""}`}
        >
          {closed ? (
            <div className="rounded-md border border-border bg-muted/30 px-4 py-3 text-sm text-muted-foreground text-center">
              {t("events.status.votingClosed")}
            </div>
          ) : view.my_vote ? (
            <div className="space-y-2">
              <div className="rounded-md border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-accent flex items-center gap-2 dark:bg-accent/10 dark:border-emerald-500/30 dark:text-emerald-300">
                <CheckCircle2 className="h-4 w-4" />
                {t("events.ghost.joinedCta")}
              </div>
              <Button
                variant="outline"
                onClick={retractVote}
                disabled={busy}
                className="w-full"
              >
                {busy ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <XCircle className="mr-2 h-4 w-4" />
                )}
                {t("events.ghost.retractCta")}
              </Button>
            </div>
          ) : (
            <Button
              onClick={castVote}
              disabled={busy}
              variant="primary-glow"
              className="w-full h-14 text-base font-bold rounded-xl"
            >
              {busy ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <UserCheck className="mr-2 h-5 w-5" />
              )}
              {t("events.ghost.joinCta")}
            </Button>
          )}
        </div>
      </div>
    </StaggerReveal>
  );
}

export default function GhostEventPage({
  params,
}: {
  params: Promise<{ tenantId: string; id: string }>;
}) {
  const { tenantId, id } = use(params);
  return <GhostEventInner tenantId={tenantId} eventId={id} />;
}
