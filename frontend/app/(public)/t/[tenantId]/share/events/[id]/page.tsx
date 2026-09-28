"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { toast } from "sonner";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Loader2,
  LogOut,
  MapPin,
  UserCheck,
  Users,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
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
        clearShareToken(tenantId);
        toast.error(t("events.subscribe.invalidLink"));
      } else {
        toast.error("Failed to load event");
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

  const containerRef = useRef<HTMLDivElement>(null);
  const headerRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const votersRef = useRef<HTMLDivElement>(null);
  const actionsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (loading) return;
    if (!containerRef.current) return;
    const ctx = gsap.context(() => {
      const tl = gsap.timeline();
      tl.fromTo(
        headerRef.current,
        { opacity: 0, y: 20 },
        { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" },
      )
        .fromTo(
          cardRef.current,
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" },
          "-=0.3",
        )
        .fromTo(
          votersRef.current,
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" },
          "-=0.3",
        )
        .fromTo(
          actionsRef.current,
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" },
          "-=0.3",
        );
    }, containerRef);
    return () => ctx.revert();
  }, [loading]);

  const handleLogout = () => {
    if (typeof window !== "undefined") {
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
        toast.error("Failed to join event");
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
        toast.error("Failed to leave event");
      }
    } finally {
      setBusy(false);
    }
  };

  if (loading || !view) {
    return (
      <div className="flex items-center justify-center min-h-[40vh] text-sm text-muted-foreground">
        <Loader2 className="h-6 w-6 animate-spin mr-2" />
        {t("common.loading")}
      </div>
    );
  }

  const closed = view.status !== "open";

  return (
    <div ref={containerRef} className="max-w-2xl mx-auto p-4 space-y-4 pb-20">
      <div
        ref={headerRef}
        className="sticky top-0 z-10 bg-background/95 backdrop-blur -mx-4 px-4 py-3 border-b border-border flex items-center justify-between gap-2"
      >
        <div className="flex items-center gap-2 min-w-0">
          <Link href={`/t/${tenantId}/share`}>
            <Button
              variant="ghost"
              size="icon"
              className="h-9 w-9 rounded-lg"
            >
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <span className="font-medium truncate">{me?.name}</span>
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={handleLogout}
          className="h-9 w-9"
          aria-label="logout"
        >
          <LogOut className="h-4 w-4" />
        </Button>
      </div>

      <div ref={cardRef}>
        <Card className="bg-card">
          <CardContent className="p-5 space-y-3">
            <div className="flex items-start justify-between gap-3">
              <h1 className="text-xl font-semibold tracking-tight min-w-0">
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
                <div className="space-y-0.5">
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

      <div ref={votersRef}>
        <Card className="bg-card">
          <CardContent className="p-4 flex items-center gap-3">
            <div className="h-10 w-10 rounded-md bg-violet-500/10 text-violet-600 flex items-center justify-center">
              <Users className="h-5 w-5" />
            </div>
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

      <div ref={actionsRef} className="space-y-2">
        {closed ? (
          <div className="rounded-md border border-border bg-muted/30 px-4 py-3 text-sm text-muted-foreground text-center">
            {t("events.status.votingClosed")}
          </div>
        ) : view.my_vote ? (
          <div className="space-y-2">
            <div className="rounded-md border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-700 flex items-center gap-2 dark:bg-emerald-500/10 dark:border-emerald-500/30 dark:text-emerald-300">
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
          <Button onClick={castVote} disabled={busy} className="w-full">
            {busy ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <UserCheck className="mr-2 h-4 w-4" />
            )}
            {t("events.ghost.joinCta")}
          </Button>
        )}
      </div>
    </div>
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
