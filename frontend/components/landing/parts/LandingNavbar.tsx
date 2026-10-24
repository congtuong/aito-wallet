"use client";

import Link from "next/link";
import { Button } from "@/components/members/ui/button";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";
import { User as UserIcon, LogOut } from "lucide-react";
import type { UserResponse } from "@/lib/types/auth";
import type { LandingTranslator } from "../landing-types";

interface LandingNavbarProps {
  user?: UserResponse | null;
  onLogout?: () => void;
  t: LandingTranslator;
}

export function LandingNavbar({
  user,
  onLogout,
  t,
}: LandingNavbarProps) {
  return (
    <>
    {/* Floating Pill Navbar */}
    <header className="fixed top-4 sm:top-6 left-1/2 -translate-x-1/2 z-50 bg-card/70 backdrop-blur-2xl border border-white/50 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.1)] rounded-full px-3 py-2 sm:px-6 sm:py-3 w-[calc(100%-1.5rem)] sm:w-[calc(100%-3rem)] max-w-4xl flex items-center justify-between transition-all hover:bg-card/90 dark:bg-card/70 dark:border-white/10 dark:hover:bg-card/90">
      <div className="text-lg sm:text-xl font-bold tracking-tighter flex items-center gap-1.5 sm:gap-2 text-foreground dark:text-white">
        <div className="w-6 h-6 sm:w-7 sm:h-7 rounded-full bg-gradient-to-br from-slate-800 to-black text-white flex items-center justify-center text-[10px] sm:text-sm font-black shadow-md shrink-0">C</div>
        <span className="hidden xs:inline">CourtPay</span>
      </div>
      <div className="flex items-center gap-2 sm:gap-4">
        <LocaleToggle />
        <ThemeToggle />
        <div className="h-4 w-[1px] bg-muted dark:bg-slate-700 hidden sm:block mx-1" />
        {user ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                className="h-9 rounded-full px-2 sm:h-10 sm:px-4 gap-2 bg-card/70 hover:bg-card dark:bg-muted/80 dark:hover:bg-muted"
              >
                <div className="flex h-7 w-7 items-center justify-center rounded-full bg-card text-white dark:bg-card dark:text-foreground">
                  <UserIcon className="h-4 w-4" />
                </div>
                <div className="hidden sm:flex flex-col items-start leading-none">
                  <span className="max-w-32 truncate text-sm font-bold text-foreground dark:text-white">
                    {user.name}
                  </span>
                  <span className="max-w-32 truncate text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                    {user.email}
                  </span>
                </div>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              align="end"
              className="w-64 rounded-[2rem] border border-white/50 bg-card/95 p-2 shadow-2xl backdrop-blur-xl dark:border-border/40 dark:bg-card/95"
            >
              <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-muted-foreground font-black">
                {t("app.nav.account")}
              </DropdownMenuLabel>
              <DropdownMenuSeparator className="opacity-50" />
              <DropdownMenuItem asChild className="rounded-2xl p-3 cursor-pointer hover:bg-slate-50 dark:hover:bg-muted">
                <Link href="/profile" className="flex items-center gap-3">
                  <UserIcon className="h-4 w-4" />
                  <span className="font-bold">{t("app.nav.profile")}</span>
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={onLogout}
                className="rounded-2xl p-3 cursor-pointer text-destructive focus:bg-destructive/10 focus:text-destructive font-bold"
              >
                <LogOut className="mr-2 h-4 w-4" />
                <span>{t("app.nav.signOut")}</span>
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : (
          <>
            <Link href="/login" className="text-sm font-semibold text-muted-foreground hover:text-foreground transition-colors hidden sm:block dark:text-muted-foreground dark:hover:text-white">
              {t("landing.nav.signIn")}
            </Link>
            <Link href="/register">
              <Button className="rounded-full h-9 sm:h-10 px-4 sm:px-6 bg-card text-white hover:bg-muted font-semibold text-xs sm:text-sm shadow-lg shadow-slate-900/20 transition-all hover:scale-105 active:scale-95 dark:bg-card dark:text-foreground dark:hover:bg-muted">
                {t("landing.nav.getStarted")}
              </Button>
            </Link>
          </>
        )}
      </div>
    </header>
    </>
  );
}
