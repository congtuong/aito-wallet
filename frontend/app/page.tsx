"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { LandingView } from "@/components/landing/LandingView";
import { useAuth } from "@/components/cash-out/context/auth";
import { SessionUnavailable } from "@/components/auth/SessionUnavailable";
import { homeViewState } from "./home-view-state";

function PageLoader() {
  return (
    <div className="flex h-screen items-center justify-center">
      <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
    </div>
  );
}

export default function HomePage() {
  const router = useRouter();
  const {
    user,
    logout,
    isLoading: authLoading,
    hasCheckedSession,
    sessionUnavailable,
    retrySession,
  } = useAuth();
  const view = homeViewState({
    hasCheckedSession,
    isLoading: authLoading,
    user,
    sessionUnavailable,
  });
  const isSignedIn = view === "signed-in";

  useEffect(() => {
    if (!isSignedIn) return;
    router.replace("/t/new");
  }, [isSignedIn, router]);

  if (view === "unavailable") {
    return (
      <div className="flex h-screen items-center justify-center px-6">
        <SessionUnavailable onRetry={retrySession} />
      </div>
    );
  }

  if (view !== "landing") {
    return <PageLoader />;
  }

  return <LandingView user={user} onLogout={logout} />;
}
