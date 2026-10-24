"use client";

import { Loader2 } from "lucide-react";
import { LandingView } from "@/components/landing/LandingView";
import { useAuth } from "@/components/cash-out/context/auth";

export default function HomePage() {
  const { user, logout, isLoading: authLoading } = useAuth();

  if (authLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return <LandingView user={user} onLogout={logout} />;
}
