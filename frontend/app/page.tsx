"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { LandingView } from "@/components/landing/LandingView";
import { useAuth } from "@/components/cash-out/context/auth";

function PageLoader() {
  return (
    <div className="flex h-screen items-center justify-center">
      <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
    </div>
  );
}

export default function HomePage() {
  const router = useRouter();
  const { user, logout, isLoading: authLoading } = useAuth();
  const isSignedIn = !authLoading && Boolean(user);

  useEffect(() => {
    if (!isSignedIn) return;
    router.replace("/t/new");
  }, [isSignedIn, router]);

  if (authLoading || isSignedIn) {
    return <PageLoader />;
  }

  return <LandingView user={user} onLogout={logout} />;
}
