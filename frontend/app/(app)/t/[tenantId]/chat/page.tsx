"use client";

import { use, useEffect, useRef } from "react";
import { CopilotChat } from "@/components/CopilotChat";
import { CopilotSessionManager } from "@/components/CopilotSessionManager";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { History } from "lucide-react";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";

export default function ChatPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (containerRef.current) {
      gsap.from(containerRef.current, {
        opacity: 0,
        y: 20,
        duration: 0.5,
        ease: E.quart,
      });
    }
  }, []);

  return (
    <div ref={containerRef} className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">AI Assistant</h1>
        <p className="text-muted-foreground">
          Expanded workspace to handle complex badminton costs with Copilot.
        </p>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_280px]">
        <Card className="min-h-[720px] border-border/70 bg-card/80 shadow-[0_30px_120px_-80px_rgba(15,23,42,0.8)]">
          <CardContent className="h-full p-6">
            <div className="h-[660px]">
              <CopilotChat tenantId={tenantId} variant="page" />
            </div>
          </CardContent>
        </Card>

        <Card className="border-border/70 bg-card/50 shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <History className="h-4 w-4" />
              Conversations
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0 h-[600px]">
            <CopilotSessionManager tenantId={tenantId} />
          </CardContent>
        </Card>

        <Card className="border-border/70 bg-[linear-gradient(180deg,rgba(250,250,250,0.9),rgba(248,250,252,0.75))] shadow-sm dark:bg-[linear-gradient(180deg,rgba(15,23,42,0.82),rgba(15,23,42,0.68))]">
          <CardHeader>
            <CardTitle className="text-base">Quick Usage</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm text-muted-foreground">
            <div className="rounded-2xl border border-border/70 bg-background/75 p-4">
              Describe a session just as you would message in a group. Copilot
              will help separate expenses, participants, and next steps.
            </div>
            <div className="rounded-2xl border border-border/70 bg-background/75 p-4">
              If there&apos;s a new person, just state their name. The assistant
              may pause for confirmation before creating a new member and
              proceeding.
            </div>
            <div className="rounded-2xl border border-border/70 bg-background/75 p-4">
              Use this page when you want more space than the right panel to
              handle complex cases or review long chat history.
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
