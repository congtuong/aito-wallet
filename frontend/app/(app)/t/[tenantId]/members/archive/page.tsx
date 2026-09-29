"use client";

import { use } from "react";
import Link from "next/link";
import { Archive as ArchiveIcon, ArrowLeft, Loader2 } from "lucide-react";
import { ArchiveSidePanel } from "@/components/members/ArchiveSidePanel";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

// Deep-linkable archive view: opens the side-panel on mount so the user lands
// in the same UX as the slide-over entrypoint. Back-link returns to the main
// members list. Restore success refreshes nothing here — the side-panel
// optimistically removes the row and the user navigates back to see updates.
export default function ArchivePage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);

  return (
    <div className="space-y-6 pb-20">
      <div className="bg-card p-5 md:p-6 rounded-xl border border-border">
        <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div className="space-y-0.5 min-w-0">
            <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-3">
              <ArchiveIcon className="h-5 w-5 text-primary" />
              Archived members
            </h1>
            <p className="text-sm text-muted-foreground">
              Soft-deleted members. Restoring brings their history back.
            </p>
          </div>
          <Link href={`/t/${tenantId}/members`}>
            <Button variant="outline" className="h-9 rounded-lg">
              <ArrowLeft className="mr-2 h-4 w-4" />
              Back to members
            </Button>
          </Link>
        </div>
      </div>

      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-6">
          <div className="flex items-center gap-3 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Opening archive…
          </div>
        </CardContent>
      </Card>

      <ArchiveSidePanel
        tenantId={tenantId}
        open
        onOpenChange={() => {}}
      />
    </div>
  );
}