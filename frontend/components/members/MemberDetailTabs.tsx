"use client";

import { UserCircle, LayoutDashboard, History, Trophy } from "lucide-react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/members/ui/tabs";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { EmptyState } from "@/components/members/ui/empty-state";
import { MemberActivityTimeline } from "./MemberActivityTimeline";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { DebtPair } from "@/components/members/types/settlement";
import type { EventListResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { MemberOverviewTab } from "./parts/MemberOverviewTab";
import type { ViewerIdentity } from "./parts/member-overview";

function formatVnd(amount: number): string {
  return new Intl.NumberFormat("vi-VN", {
    style: "currency",
    currency: "VND",
  }).format(amount);
}

interface Props {
  tenantId: string;
  member: MemberResponse;
  activity: ActivityLogResponse[];
  /** Member-scoped transfer history (open + settled). */
  transfers: TransferResponse[];
  events: EventListResponse[];
  /** Open debts where the member pays. */
  owed: DebtPair[];
  /** Open debts where the member is the creditor. */
  owedBy: DebtPair[];
  defaultTab?: "overview" | "profile" | "activity" | "events";
  viewer?: ViewerIdentity | null;
}

export function MemberDetailTabs({
  tenantId,
  member,
  activity,
  transfers,
  events,
  owed,
  owedBy,
  defaultTab = "overview",
  viewer,
}: Props) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    <Tabs defaultValue={defaultTab} className="w-full">
      <TabsList className="flex flex-wrap h-auto p-1 rounded-lg bg-muted/40 border border-border">
        <TabsTrigger value="overview" className="gap-1.5">
          <LayoutDashboard className="h-3.5 w-3.5" />
          {t("members.detail.tab.overview")}
        </TabsTrigger>
        <TabsTrigger value="profile" className="gap-1.5">
          <UserCircle className="h-3.5 w-3.5" />
          {t("members.detail.tab.profile")}
        </TabsTrigger>
        <TabsTrigger value="activity" className="gap-1.5">
          <History className="h-3.5 w-3.5" />
          {t("members.detail.tab.activity")}
        </TabsTrigger>
        <TabsTrigger value="events" className="gap-1.5">
          <Trophy className="h-3.5 w-3.5" />
          {t("members.detail.tab.events")}
        </TabsTrigger>
      </TabsList>

      <TabsContent value="overview" className="mt-4 animate-page-in">
        <MemberOverviewTab
          tenantId={tenantId}
          member={member}
          transfers={transfers}
          owed={owed}
          owedBy={owedBy}
          viewer={viewer}
        />
      </TabsContent>

      <TabsContent value="profile" className="mt-4 animate-page-in" forceMount>
        <Card
          className="rounded-xl border-border bg-card"
          data-testid="detail-profile"
        >
          <CardContent className="p-5 space-y-4">
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-lg font-semibold">{member.name}</h2>
            </div>
            <dl className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
              <div className="space-y-1">
                <dt className="text-muted-foreground">Phone</dt>
                <dd>{member.phone || "—"}</dd>
              </div>
              <div className="space-y-1 md:col-span-2">
                <dt className="text-muted-foreground">
                  {t("members.form.email")}
                </dt>
                <dd className="break-all">{member.email || "—"}</dd>
              </div>
              <div className="space-y-1">
                <dt className="text-muted-foreground">Role</dt>
                <dd>
                  <Badge variant="outline" className="rounded-md">
                    {t(`members.role.${member.role}`)}
                  </Badge>
                </dd>
              </div>
              <div className="space-y-1">
                <dt className="text-muted-foreground">Joined</dt>
                <dd>
                  {member.joined_at
                    ? new Date(member.joined_at).toLocaleDateString(intlLocale)
                    : "—"}
                </dd>
              </div>
              <div className="space-y-1">
                <dt className="text-muted-foreground">Balance</dt>
                <dd>
                  <Badge
                    variant="secondary"
                    className={`rounded-md ${
                      member.remaining_debt > 0
                        ? "bg-destructive/10 text-destructive"
                        : member.credit > 0
                        ? "bg-accent/10 text-accent"
                        : "bg-muted text-muted-foreground"
                    }`}
                  >
                    {member.remaining_debt > 0
                      ? formatVnd(member.remaining_debt)
                      : member.credit > 0
                      ? formatVnd(member.credit)
                      : formatVnd(member.balance)}
                  </Badge>
                </dd>
              </div>
            </dl>
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="activity" className="mt-4 animate-page-in">
        <MemberActivityTimeline activity={activity} />
      </TabsContent>

      <TabsContent value="events" className="mt-4 animate-page-in">
        <Card
          className="rounded-xl border-border bg-card"
          data-testid="detail-events"
        >
          <CardContent className="p-3">
            {events.length === 0 ? (
              <EmptyState
                title={t("members.detail.events.empty")}
                icon={<Trophy className="h-10 w-10" />}
              />
            ) : (
              <ul className="divide-y divide-border">
                {events.map((ev) => (
                  <li
                    key={ev.id}
                    className="flex items-center justify-between py-2 px-2"
                  >
                    <div className="min-w-0">
                      <p className="font-medium truncate">{ev.title}</p>
                      <EventStatusPill status={ev.status} />
                    </div>
                    <Badge variant="outline" className="rounded-md">
                      {t("members.detail.votes", { count: ev.vote_count })}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </TabsContent>
    </Tabs>
  );
}
