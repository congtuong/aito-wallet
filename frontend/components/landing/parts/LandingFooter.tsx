"use client";

import Link from "next/link";
import { Button } from "@/components/members/ui/button";
import type { UserResponse } from "@/lib/types/auth";
import type { LandingTranslator } from "../landing-types";

interface LandingFooterProps {
  user?: UserResponse | null;
  t: LandingTranslator;
}

export function LandingFooter({
  user,
  t,
}: LandingFooterProps) {
  return (
    <>
    {/* Footer */}
    <footer className="relative py-32 border-t border-border/50 overflow-hidden text-center z-30 dark:border-white/10">
      <div className="relative z-10 max-w-2xl mx-auto space-y-8 px-4">
        <h2 className="text-3xl sm:text-4xl md:text-6xl font-black tracking-tighter text-foreground mb-6 dark:text-white">
          {t("landing.footer.title")}
        </h2>
        <p className="text-muted-foreground text-base sm:text-lg md:text-xl font-medium mb-10 max-w-xl mx-auto dark:text-muted-foreground">
          {t("landing.footer.desc")}
        </p>
        <Link href={user ? "/t/new" : "/register"}>
          <Button size="lg" className="h-16 px-10 rounded-full text-lg font-black bg-card text-white hover:bg-muted shadow-xl shadow-slate-900/20 dark:bg-card dark:text-foreground dark:hover:bg-muted">
            {t("landing.footer.cta")}
          </Button>
        </Link>
      </div>
      <div className="relative z-10 mt-32">
        <p className="text-muted-foreground text-xs font-bold uppercase tracking-widest">
          {t("landing.footer.copy", { year: new Date().getFullYear() })}
        </p>
      </div>
    </footer>
    </>
  );
}
