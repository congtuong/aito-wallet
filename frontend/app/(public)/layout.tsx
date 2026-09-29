"use client";

import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";

export default function PublicLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <main id="main">{children}</main>
      <div className="fixed top-4 right-4 z-50 flex items-center gap-1">
        <LocaleToggle isCollapsed />
        <ThemeToggle isCollapsed />
      </div>
    </>
  );
}
