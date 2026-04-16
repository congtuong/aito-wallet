"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import gsap from "gsap";
import { useAuth } from "@/lib/auth";
import { tenantApi } from "@/lib/api";
import type { TenantResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Trophy, Users, ArrowRight, Loader2, Plus, LogIn } from "lucide-react";
import { toast } from "sonner";

export default function HomePage() {
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const [tenants, setTenants] = useState<TenantResponse[]>([]);
  const [isLoadingTenants, setIsLoadingTenants] = useState(true);
  const [newTenantName, setNewTenantName] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  const heroRef = useRef<HTMLDivElement>(null);
  const cardsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!user) {
      setIsLoadingTenants(false);
      return;
    }

    tenantApi
      .list()
      .then(setTenants)
      .catch(console.error)
      .finally(() => setIsLoadingTenants(false));
  }, [user]);

  useEffect(() => {
    if (!heroRef.current) return;

    // Ensure initial state is ready for animation
    gsap.set(
      [
        heroRef.current,
        ...(cardsRef.current?.children
          ? Array.from(cardsRef.current.children)
          : []),
      ],
      {
        opacity: 0,
        y: 20,
      },
    );

    const timeline = gsap.timeline();

    timeline.to(heroRef.current, {
      opacity: 1,
      y: 0,
      duration: 0.5,
      ease: "power2.out",
    });

    const targets = cardsRef.current?.children
      ? Array.from(cardsRef.current.children)
      : [];

    if (targets.length > 0) {
      timeline.to(
        targets,
        {
          opacity: 1,
          y: 0,
          stagger: 0.1,
          duration: 0.4,
          ease: "power2.out",
        },
        "-=0.3",
      );
    }
  }, [tenants, authLoading]);

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTenantName.trim()) return;

    setIsCreating(true);
    try {
      const tenant = await tenantApi.create({ name: newTenantName.trim() });
      toast.success("Group created!");
      router.push(`/t/${tenant.id}`);
    } catch {
      toast.error("Failed to create group");
    } finally {
      setIsCreating(false);
    }
  };

  // Auth loading
  if (authLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Not logged in - show landing page
  if (!user) {
    return (
      <div className="min-h-screen flex flex-col">
        <div className="flex-1 flex flex-col items-center justify-center px-4 py-16 bg-gradient-to-b from-background to-muted/20">
          <div className="max-w-7xl mx-auto text-center space-y-6">
            <h1 className="text-5xl md:text-7xl font-bold tracking-tight">
              Quản lý chi phí cầu lông
              <span className="block text-primary mt-2">
                đơn giản & hiệu quả
              </span>
            </h1>
            <p className="text-xl md:text-2xl text-muted-foreground max-w-2xl mx-auto">
              CourtPay giúp nhóm cầu lông của bạn theo dõi chi phí sân, phân
              chia tiền công bằng và quản lý thành viên dễ dàng.
            </p>
            <div className="flex flex-col sm:flex-row gap-4 justify-center pt-4">
              <Link href="/login" className="inline-block">
                <Button size="lg" className="text-lg px-8">
                  Đăng nhập
                </Button>
              </Link>
              <Link href="/register" className="inline-block">
                <Button size="lg" variant="outline" className="text-lg px-8">
                  Đăng ký ngay
                </Button>
              </Link>
            </div>
          </div>
        </div>
        <div className="py-16 px-4 bg-muted/30">
          <div className="max-w-7xl mx-auto">
            <h2 className="text-3xl font-bold text-center mb-12">
              Tính năng nổi bật
            </h2>
            <div className="grid md:grid-cols-3 gap-6">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <span className="text-2xl">💰</span> Phân chia công bằng
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription>
                    Chia đều chi phí sân theo số người chơi hoặc tùy chỉnh theo
                    tỷ lệ phần trăm phù hợp với nhóm của bạn.
                  </CardDescription>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <span className="text-2xl">📊</span> Theo dõi công nợ
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription>
                    Tự động tính toán số tiền nợ của từng thành viên, giúp bạn
                    không bao giờ quên khoản chi nào.
                  </CardDescription>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <span className="text-2xl">👥</span> Quản lý nhóm
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription>
                    Tạo nhiều nhóm, quản lý thành viên, mời người chơi mới tham
                    gia bằng mã invite đơn giản.
                  </CardDescription>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Logged in - show tenant picker
  return (
    <div className="min-h-screen bg-background">
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div ref={heroRef} className="mb-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Trophy className="h-8 w-8 text-primary" />
              <div>
                <h1 className="text-3xl font-bold tracking-tight">CourtPay</h1>
                <p className="text-muted-foreground">Xin chào, {user.name}</p>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => router.push("/profile")}
            >
              Profile
            </Button>
          </div>
        </div>

        {isLoadingTenants ? (
          <div className="flex justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div ref={cardsRef} className="space-y-6">
            {/* Create new tenant */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Plus className="h-5 w-5" /> Tạo nhóm mới
                </CardTitle>
                <CardDescription>
                  Tạo nhóm cầu lông mới để bắt đầu quản lý chi phí
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreateTenant} className="flex gap-3">
                  <div className="flex-1">
                    <Input
                      placeholder="Tên nhóm (vd: Cầu lông Thứ 7)"
                      value={newTenantName}
                      onChange={(e) => setNewTenantName(e.target.value)}
                      disabled={isCreating}
                    />
                  </div>
                  <Button
                    type="submit"
                    disabled={isCreating || !newTenantName.trim()}
                  >
                    {isCreating ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      "Tạo"
                    )}
                  </Button>
                </form>
              </CardContent>
            </Card>

            {/* Join existing tenant */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <LogIn className="h-5 w-5" /> Tham gia nhóm
                </CardTitle>
                <CardDescription>
                  Nhập mã mời để tham gia nhóm đã có
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Link href="/join">
                  <Button variant="outline" className="w-full">
                    Nhập mã mời
                  </Button>
                </Link>
              </CardContent>
            </Card>

            {/* Existing tenants */}
            {tenants.length > 0 && (
              <div>
                <h2 className="text-xl font-semibold mb-3 flex items-center gap-2">
                  <Users className="h-5 w-5" /> Nhóm của bạn
                </h2>
                <div className="grid gap-3">
                  {tenants.map((tenant) => (
                    <Link key={tenant.id} href={`/t/${tenant.id}`}>
                      <Card className="hover:border-primary/50 transition-colors cursor-pointer">
                        <CardContent className="flex items-center justify-between py-4">
                          <div className="flex items-center gap-3">
                            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                              <Trophy className="h-5 w-5 text-primary" />
                            </div>
                            <div>
                              <p className="font-medium">{tenant.name}</p>
                              <p className="text-sm text-muted-foreground">
                                Mã mời: {tenant.invite_code}
                              </p>
                            </div>
                          </div>
                          <ArrowRight className="h-5 w-5 text-muted-foreground" />
                        </CardContent>
                      </Card>
                    </Link>
                  ))}
                </div>
              </div>
            )}

            {tenants.length === 0 && (
              <div className="text-center py-8 text-muted-foreground">
                <p>Bạn chưa tham gia nhóm nào.</p>
                <p className="text-sm mt-1">
                  Tạo nhóm mới hoặc tham gia bằng mã mời.
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
