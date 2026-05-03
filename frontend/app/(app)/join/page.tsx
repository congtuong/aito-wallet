"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { tenantApi } from "@/lib/api";
import gsap from "gsap";

export default function JoinPage() {
  const router = useRouter();
  const [inviteCode, setInviteCode] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const cardRef = useRef<HTMLDivElement>(null);
  const titleRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });

    tl.from(cardRef.current, {
      opacity: 0,
      y: 30,
      duration: 0.6,
    })
      .from(
        titleRef.current,
        {
          opacity: 0,
          y: 20,
          duration: 0.5,
        },
        "-=0.3",
      )
      .from(
        formRef.current,
        {
          opacity: 0,
          y: 20,
          duration: 0.5,
        },
        "-=0.3",
      );
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (!inviteCode.trim()) {
      toast.error("Please enter an invite code");
      return;
    }

    try {
      setIsLoading(true);
      const tenant = await tenantApi.join({ invite_code: inviteCode.trim() });
      toast.success("Successfully joined the group!");
      window.location.href = `/t/${tenant.id}`;
    } catch (error) {
      console.error("Failed to join group:", error);
      toast.error("Invalid or expired invite code");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
      <div ref={cardRef} className="w-full max-w-md">
        <Card>
          <CardHeader className="space-y-1">
            <div ref={titleRef}>
              <CardTitle className="text-2xl font-bold text-center">
                Join a Group
              </CardTitle>
            </div>
            <CardDescription className="text-center">
              Enter the invite code to join an existing badminton group
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form ref={formRef} onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <label htmlFor="inviteCode" className="text-sm font-medium">
                  Invite Code
                </label>
                <Input
                  id="inviteCode"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value)}
                  placeholder="Enter invite code"
                  className="font-mono"
                  autoFocus
                />
                <p className="text-xs text-muted-foreground">
                  Ask your group administrator for the invite code
                </p>
              </div>

              <Button type="submit" className="w-full" disabled={isLoading}>
                {isLoading ? "Joining..." : "Join Group"}
              </Button>

              <div className="text-center">
                <Button
                  type="button"
                  variant="link"
                  className="text-sm"
                  onClick={() => (window.location.href = "/")}
                >
                  Back to Home
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
