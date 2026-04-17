"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { CopilotSidePanel } from "@/components/CopilotSidePanel";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { shouldShowCopilotPanel } from "@/lib/copilot-panel";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  LayoutDashboard,
  Users,
  DollarSign,
  CreditCard,
  ArrowLeftRight,
  Repeat,
  History,
  BarChart3,
  Settings,
  Menu,
  LogOut,
  User,
  Trophy,
  MessageCircle,
  Bell,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, logout, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && !user) {
      router.push("/login");
    }
  }, [isLoading, router, user]);

  // Extract tenantId from pathname if it exists
  const tenantIdMatch = pathname.match(/^\/t\/([^/]+)/);
  const tenantId = tenantIdMatch ? tenantIdMatch[1] : "";
  const showCopilotPanel = shouldShowCopilotPanel(pathname) && !!tenantId;

  if (isLoading || !user) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="text-lg">Loading...</div>
      </div>
    );
  }

  const navItems = [
    { href: `/t/${tenantId}`, label: "Dashboard", icon: LayoutDashboard },
    { href: `/t/${tenantId}/members`, label: "Members", icon: Users },
    { href: `/t/${tenantId}/cash-outs`, label: "Cash Outs", icon: DollarSign },
    { href: `/t/${tenantId}/payments`, label: "Payments", icon: CreditCard },
    {
      href: `/t/${tenantId}/transfers`,
      label: "Transfers",
      icon: ArrowLeftRight,
    },
    { href: `/t/${tenantId}/recurring`, label: "Recurring", icon: Repeat },
    {
      href: `/t/${tenantId}/notifications`,
      label: "Notifications",
      icon: Bell,
    },
    { href: `/t/${tenantId}/history`, label: "History", icon: History },
    { href: `/t/${tenantId}/reports`, label: "Reports", icon: BarChart3 },
    { href: `/t/${tenantId}/chat`, label: "Chat", icon: MessageCircle },
    { href: `/t/${tenantId}/settings`, label: "Settings", icon: Settings },
  ];

  const isActive = (href: string) => pathname === href;

  return (
    <div className="flex h-screen bg-background">
      {/* Sidebar - Desktop */}
      <aside className="hidden w-64 flex-col border-r bg-card md:flex">
        {/* Logo */}
        <div className="flex h-16 items-center gap-2 border-b px-6">
          <Trophy className="h-6 w-6 text-primary" />
          <span className="text-lg font-semibold">Badminton</span>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 overflow-y-auto p-4">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <Link key={item.href} href={item.href}>
                <Button
                  variant={isActive(item.href) ? "secondary" : "ghost"}
                  className="w-full justify-start gap-2"
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Button>
              </Link>
            );
          })}
        </nav>

        <Separator />

        {/* User Info */}
        <div className="p-4">
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                className="w-full justify-start gap-2 px-2"
              >
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-primary-foreground">
                  <User className="h-4 w-4" />
                </div>
                <div className="flex flex-col items-start text-sm">
                  <span className="font-medium">{user?.name}</span>
                  <span className="text-xs text-muted-foreground">
                    {user?.email}
                  </span>
                </div>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              <DropdownMenuLabel>My Account</DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem asChild>
                <Link href="/profile">
                  <User className="mr-2 h-4 w-4" />
                  Profile
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem onClick={logout}>
                <LogOut className="mr-2 h-4 w-4" />
                Logout
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </aside>

      {/* Mobile Header */}
      <div className="flex flex-1 flex-col md:hidden">
        <header className="flex h-16 items-center justify-between border-b bg-card px-4">
          <div className="flex items-center gap-2">
            <Trophy className="h-6 w-6 text-primary" />
            <span className="text-lg font-semibold">Badminton</span>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon">
                <Menu className="h-5 w-5" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              <DropdownMenuLabel>Navigation</DropdownMenuLabel>
              <DropdownMenuSeparator />
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <DropdownMenuItem key={item.href} asChild>
                    <Link href={item.href} className="flex items-center gap-2">
                      <Icon className="h-4 w-4" />
                      {item.label}
                    </Link>
                  </DropdownMenuItem>
                );
              })}
              <DropdownMenuSeparator />
              <DropdownMenuLabel>My Account</DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem asChild>
                <Link href="/profile" className="flex items-center gap-2">
                  <User className="h-4 w-4" />
                  Profile
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem onClick={logout}>
                <LogOut className="mr-2 h-4 w-4" />
                Logout
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>

        {/* Main Content */}
        <main className="flex-1 overflow-y-auto p-4">{children}</main>
      </div>

      {/* Main Content - Desktop */}
      <main className="hidden min-w-0 flex-1 overflow-y-auto p-6 md:block">
        {children}
      </main>

      {showCopilotPanel && <CopilotSidePanel tenantId={tenantId} />}
    </div>
  );
}
