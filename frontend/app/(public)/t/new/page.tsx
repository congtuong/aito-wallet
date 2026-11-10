"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import gsap from "gsap";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Building2,
  ChevronDown,
  Loader2,
  Lock,
  Plus,
  Users,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { PinInput } from "@/components/settings/ui/pin-input";
import { ApiError, tenantApi } from "@/lib/api";
import { parseShareLink } from "@/lib/helpers/share-link";
import { BrandMark } from "@/components/BrandMark";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E, STAGGER } from "@/lib/motion/tokens";
import { BrandWordmark } from "@/components/BrandWordmark";
import { useLocale } from "@/components/members/context/locale-context";
import type { TenantListResponse } from "@/components/settings/types/tenant";

/**
 * Group picker — the standalone screen between sign-in and a group.
 *
 * Two jobs, in order: pick a group you already belong to, or join a new one
 * with an invite link / invite code. Creating a group is a third job and sits
 * behind a disclosure, because most visits here are "where is my group".
 *
 * The page lives in the `(public)` route group so it renders without the app
 * shell; `/t/**` is still cookie-gated by the middleware, so an anonymous
 * visitor is bounced to `/login?next=/t/new`.
 */
export default function NewTenantPage() {
  const { t } = useLocale();
  const rootRef = useRef<HTMLDivElement>(null);

  const [tenants, setTenants] = useState<TenantListResponse[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [reloadTick, setReloadTick] = useState(0);

  // Load once on mount (and on retry). Every write happens in the promise
  // callbacks, never synchronously in the effect body.
  useEffect(() => {
    let cancelled = false;
    tenantApi
      .list()
      .then((rows) => {
        if (cancelled) return;
        setTenants(rows);
        setLoadFailed(false);
      })
      .catch(() => {
        if (cancelled) return;
        setTenants(null);
        setLoadFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const retry = () => {
    setTenants(null);
    setReloadTick((tick) => tick + 1);
  };

  const reload = () => setReloadTick((tick) => tick + 1);

  // One entrance timeline for the page chrome. Cards follow the header with
  // a short stagger; only transform/opacity animate, so the forms never
  // trigger layout work while the user is typing.
  useEffect(
    () =>
      whenMotionAllowed(() => {
        const root = rootRef.current;
        if (!root) return;

        const brand = root.querySelector(".new-brand");
        const mark = root.querySelector(".new-brand-mark");
        const intro = root.querySelector(".new-intro");
        const cards = root.querySelectorAll(".new-card");

        const tl = gsap.timeline({ defaults: { ease: E.expo } });
        tl.from(brand, { y: -12, opacity: 0, duration: D.layout })
          .from(
            mark,
            { scale: 0.92, rotate: -4, opacity: 0, duration: D.entrance },
            0,
          )
          .from(
            intro,
            { y: 12, opacity: 0, duration: D.layout },
            "-=0.32",
          )
          .from(
            cards,
            {
              y: 18,
              opacity: 0,
              duration: D.entrance,
              stagger: STAGGER,
              ease: E.quart,
            },
            "-=0.28",
          );
      }),
    [],
  );

  // The group list replaces its skeleton after the fetch; reveal only the
  // real rows, and only when they first arrive.
  useEffect(
    () =>
      whenMotionAllowed(() => {
        const rows = rootRef.current?.querySelectorAll("[data-group-row]");
        if (!rows || rows.length === 0) return;
        gsap.from(rows, {
          y: 8,
          opacity: 0,
          duration: D.base,
          stagger: STAGGER,
          ease: E.quart,
        });
      }),
    [tenants],
  );

  return (
    <div ref={rootRef} className="relative min-h-screen overflow-hidden bg-background">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-[28rem] overflow-hidden"
      >
        <div className="absolute -left-24 -top-28 h-72 w-72 rounded-full bg-primary/10 blur-3xl" />
        <div className="absolute -right-20 top-16 h-80 w-80 rounded-full bg-amber-300/10 blur-3xl" />
        <div className="absolute inset-x-0 bottom-0 h-24 bg-gradient-to-b from-transparent to-background" />
      </div>

      <div className="relative mx-auto w-full max-w-2xl px-4 py-10 sm:py-14">
        <header className="new-brand mb-8 flex items-center gap-2.5">
          <Link href="/" className="flex items-center gap-2.5">
            <BrandMark
              size={40}
              className="new-brand-mark rounded-lg"
              priority
            />
            <BrandWordmark className="text-lg font-semibold" />
          </Link>
        </header>

        <div className="new-intro mb-6 space-y-1.5">
          <h1 className="text-3xl font-bold tracking-tight text-foreground">
            {t("home.pickTitle")}
          </h1>
          <p className="text-sm text-muted-foreground">{t("home.pickSubtitle")}</p>
        </div>

        <div className="space-y-4">
          <YourGroups
            tenants={tenants}
            loadFailed={loadFailed}
            onRetry={retry}
          />
          <JoinGroup onJoined={reload} />
          <CreateGroup />
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Pick a group                                                        */
/* ------------------------------------------------------------------ */

function YourGroups({
  tenants,
  loadFailed,
  onRetry,
}: {
  tenants: TenantListResponse[] | null;
  loadFailed: boolean;
  onRetry: () => void;
}) {
  const { t, locale } = useLocale();

  return (
    <section
      aria-labelledby="your-groups"
      className="new-card rounded-2xl border border-border bg-card shadow-sm"
    >
      <div className="flex items-baseline justify-between gap-3 border-b border-border px-4 py-3">
        <h2 id="your-groups" className="text-sm font-medium text-foreground">
          {t("home.yourGroups")}
        </h2>
        {tenants && tenants.length > 0 ? (
          <span className="tabular-nums text-xs text-muted-foreground">
            {tenants.length}
          </span>
        ) : null}
      </div>

      {loadFailed ? (
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-5">
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            {t("home.groupsLoadFailed")}
          </p>
          <Button variant="outline" size="sm" onClick={onRetry}>
            {t("home.groupsRetry")}
          </Button>
        </div>
      ) : tenants === null ? (
        <ul className="divide-y divide-border" aria-hidden="true">
          {[0, 1].map((row) => (
            <li key={row} className="flex items-center gap-3 px-4 py-3.5">
              <span className="h-8 w-8 animate-pulse rounded-lg bg-muted" />
              <span className="h-3.5 w-40 animate-pulse rounded bg-muted" />
            </li>
          ))}
        </ul>
      ) : tenants.length === 0 ? (
        <div className="px-4 py-8 text-center">
          <Users
            className="mx-auto mb-2 h-5 w-5 text-muted-foreground"
            aria-hidden="true"
          />
          <p className="text-sm font-medium text-foreground">
            {t("home.noGroups")}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            {t("home.noGroupsDesc")}
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-border">
          {tenants.map((tenant) => (
            <li key={tenant.id} data-group-row>
              <Link
                href={`/t/${tenant.id}/dashboard`}
                className="group flex items-center gap-3 px-4 py-3 transition-colors hover:bg-muted/40 focus-visible:bg-muted/40"
              >
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                  <Building2 className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-foreground">
                    {tenant.name}
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    {new Date(tenant.created_at).toLocaleDateString(
                      locale === "vi" ? "vi-VN" : "en-US",
                      { day: "2-digit", month: "short", year: "numeric" },
                    )}
                  </span>
                </span>
                {tenant.has_pin ? (
                  <Lock
                    className="h-3.5 w-3.5 shrink-0 text-muted-foreground"
                    aria-label={t("home.pinProtected")}
                  />
                ) : null}
                <ArrowRight
                  className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
                  aria-hidden="true"
                />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Join a group                                                        */
/* ------------------------------------------------------------------ */

type JoinRequest =
  | { share_token: string; tenant_id: string }
  | { invite_code: string };

function JoinGroup({ onJoined }: { onJoined: () => void }) {
  const router = useRouter();
  const { t } = useLocale();

  const [value, setValue] = useState("");
  const [pin, setPin] = useState("");
  const [pinRequired, setPinRequired] = useState(false);
  const [isJoining, setIsJoining] = useState(false);
  const pinFormRef = useRef<HTMLFormElement>(null);

  // The parsed request is kept so the PIN retry resends exactly what the
  // first attempt sent instead of re-parsing an input the user may have
  // edited in between.
  const [request, setRequest] = useState<JoinRequest | null>(null);
  const shareLink = parseShareLink(value);

  useEffect(
    () =>
      whenMotionAllowed(() => {
        if (!pinRequired || !pinFormRef.current) return;
        gsap.from(pinFormRef.current, {
          y: -6,
          opacity: 0,
          duration: D.base,
          ease: E.quart,
        });
      }),
    [pinRequired],
  );
  const canSubmit = value.trim().length > 0 && !isJoining;

  const join = async (target: JoinRequest, pinToSend?: string) => {
    setIsJoining(true);
    try {
      const tenant = await tenantApi.join({
        ...target,
        pin: pinToSend || undefined,
      });
      toast.success(t("home.toast.groupJoined"));
      router.push(`/t/${tenant.id}/dashboard`);
      router.refresh();
      onJoined();
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 400 && error.message === "pin_required") {
          setRequest(target);
          setPinRequired(true);
          return;
        }
        if (error.status === 403 && error.message === "email_not_verified") {
          setPinRequired(false);
          toast.error(t("auth.error.emailNotVerified"));
          router.push("/verify-email");
          return;
        }
        if (error.status === 429) {
          toast.error(t("home.toast.lockout"));
          return;
        }
        if (error.status === 400 && error.message === "Already a member") {
          setPinRequired(false);
          toast.info(t("home.alreadyMember"));
          // A share link names its tenant, so the answer to "already in it"
          // is to open it. An invite code does not, so fall back to the list.
          if ("tenant_id" in target) {
            router.push(`/t/${target.tenant_id}/dashboard`);
            router.refresh();
          } else {
            onJoined();
          }
          return;
        }
        if (pinToSend) {
          // The link is still valid, only the code was wrong — keep the PIN
          // form open with an empty field instead of resetting the flow.
          setPin("");
          setPinRequired(true);
          toast.error(t("home.toast.invalidPin"));
          return;
        }
        setPinRequired(false);
        // 5xx is our outage, not the user's typo — say so instead of
        // blaming the code they pasted.
        toast.error(
          error.status >= 500
            ? t("home.joinFailed")
            : t("home.toast.invalidInviteCode"),
        );
        return;
      }
      toast.error(t("home.joinFailed"));
    } finally {
      setIsJoining(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const raw = value.trim();
    if (!raw) return;
    const target: JoinRequest = shareLink
      ? { share_token: shareLink.shareToken, tenant_id: shareLink.tenantId }
      : { invite_code: raw.toUpperCase() };
    void join(target);
  };

  const handlePinSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!request || pin.length !== 6) return;
    void join(request, pin);
  };

  return (
    <section
      aria-labelledby="join-group"
      className="new-card rounded-2xl border border-border bg-card shadow-sm"
    >
      <div className="border-b border-border px-4 py-3">
        <h2 id="join-group" className="text-sm font-medium text-foreground">
          {t("home.joinGroup")}
        </h2>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {t("home.joinDesc")}
        </p>
      </div>

      <div className="space-y-3 px-4 py-4">
        <form onSubmit={handleSubmit} className="space-y-2">
          <Label htmlFor="joinInput" className="text-xs text-muted-foreground">
            {t("home.joinInputLabel")}
          </Label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input
              id="joinInput"
              value={value}
              onChange={(event) => {
                setValue(event.target.value);
                setPinRequired(false);
              }}
              placeholder={t("home.joinInputPlaceholder")}
              autoComplete="off"
              spellCheck={false}
              disabled={isJoining}
              className="h-10 bg-muted/40 font-mono text-sm"
              data-testid="join-input"
            />
            <Button
              type="submit"
              className="h-10 shrink-0 px-4"
              disabled={!canSubmit}
              data-testid="join-submit"
            >
              {isJoining && !pinRequired ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                t("home.joinSubmit")
              )}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            {shareLink || !value.trim()
              ? t("home.joinHint")
              : t("home.joinHintCode")}
          </p>
        </form>

        {pinRequired ? (
          <form
            ref={pinFormRef}
            onSubmit={handlePinSubmit}
            className="space-y-2 border-t border-border pt-3"
          >
            <Label htmlFor="joinPin" className="text-xs text-muted-foreground">
              {t("home.pinLabel")}
            </Label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <PinInput
                id="joinPin"
                value={pin}
                onValueChange={setPin}
                autoFocus
                disabled={isJoining}
                aria-describedby="joinPinHelp"
                className="h-10 max-w-[180px] bg-muted/40 text-center font-mono text-base tracking-[0.4em] placeholder:tracking-normal placeholder:font-sans placeholder:text-sm"
                data-testid="join-pin"
              />
              <Button
                type="submit"
                className="h-10 shrink-0 px-4"
                disabled={isJoining || pin.length !== 6}
                data-testid="join-pin-submit"
              >
                {isJoining ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  t("home.verifyAndJoin")
                )}
              </Button>
            </div>
            <p id="joinPinHelp" className="text-xs text-muted-foreground">
              {t("home.pinHelp")}
            </p>
          </form>
        ) : null}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Create a group (secondary)                                          */
/* ------------------------------------------------------------------ */

function CreateGroup() {
  const router = useRouter();
  const { t } = useLocale();
  const [name, setName] = useState("");
  const [pin, setPin] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(
    () =>
      whenMotionAllowed(() => {
        if (!isOpen || !formRef.current) return;
        gsap.from(formRef.current, {
          y: -6,
          opacity: 0,
          duration: D.base,
          ease: E.quart,
        });
      }),
    [isOpen],
  );

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    try {
      setIsCreating(true);
      const tenant = await tenantApi.create({
        name: name.trim(),
        pin: pin.trim() || undefined,
      });
      toast.success(t("home.toast.groupCreated"));
      router.push(`/t/${tenant.id}/telegram-link`);
      router.refresh();
    } catch (error) {
      if (
        error instanceof ApiError &&
        error.status === 403 &&
        error.message === "email_not_verified"
      ) {
        toast.error(t("auth.error.emailNotVerified"));
        router.push("/verify-email");
      } else {
        toast.error(t("home.toast.createFailed"));
      }
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <details
      className="new-card group rounded-2xl border border-border bg-card shadow-sm"
      onToggle={(event) => setIsOpen(event.currentTarget.open)}
    >
      <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm font-medium text-foreground focus-visible:bg-muted/40 [&::-webkit-details-marker]:hidden">
        <Plus className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        {t("home.createNewGroup")}
        <ChevronDown
          className="ml-auto h-4 w-4 text-muted-foreground transition-transform group-open:rotate-180"
          aria-hidden="true"
        />
      </summary>

      <form
        ref={formRef}
        onSubmit={handleSubmit}
        className="space-y-4 border-t border-border px-4 py-4"
      >
        <p className="text-xs text-muted-foreground">{t("home.createDesc")}</p>

        <div className="space-y-1.5">
          <Label htmlFor="groupName" className="text-xs text-muted-foreground">
            {t("settings.group.name")}
          </Label>
          <Input
            id="groupName"
            placeholder={t("home.groupNamePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            disabled={isCreating}
            required
            className="h-10 bg-muted/40"
            data-testid="new-group-name"
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="groupPin" className="text-xs text-muted-foreground">
            {t("home.pinLabel")}
            <span className="ml-1.5 font-normal text-muted-foreground/80">
              {t("home.optional")}
            </span>
          </Label>
          <PinInput
            id="groupPin"
            value={pin}
            onValueChange={setPin}
            disabled={isCreating}
            placeholder={t("home.pinPlaceholder")}
            className="h-10 max-w-[180px] bg-muted/40 text-center font-mono text-base tracking-[0.4em] placeholder:tracking-normal placeholder:font-sans placeholder:text-sm"
            data-testid="new-group-pin"
          />
          <p className="text-xs text-muted-foreground">
            {t("settings.pin.desc")}
          </p>
        </div>

        <Button
          type="submit"
          className="h-10 w-full sm:w-auto sm:px-5"
          disabled={
            isCreating || !name.trim() || (pin.length > 0 && pin.length !== 6)
          }
          data-testid="new-group-submit"
        >
          {isCreating ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
              {t("settings.common.saving")}
            </>
          ) : (
            t("home.create")
          )}
        </Button>
      </form>
    </details>
  );
}
