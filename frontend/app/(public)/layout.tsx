"use client";

import { usePathname } from "next/navigation";

import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";

export default function PublicLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  // The portal shell carries its own locale/theme controls in the rail and
  // mobile header; the floating pair would sit on top of the Copilot panel.
  const isPortalRoute =
    /^\/t\/[^/]+\/share\/(?!pin(?:\/|$)).+/.test(pathname ?? "");

  return (
    <>
      <main id="main">{children}</main>
      {isPortalRoute ? null : (
        <div className="fixed top-4 right-4 z-50 flex items-center gap-1">
          <LocaleToggle isCollapsed />
          <ThemeToggle isCollapsed />
        </div>
      )}
    </>
  );
}
