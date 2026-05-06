import type { Metadata } from "next";
import { Outfit } from "next/font/google";
import { Toaster } from "sonner";
import { AppProviders } from "@/components/AppProviders";
import "./globals.css";

const outfit = Outfit({
  variable: "--font-outfit",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "CourtPay - Badminton Fee Management",
  description: "Group expense management for badminton groups",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="vi"
      className={`${outfit.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="min-h-full flex flex-col bg-background text-foreground font-sans">
        {/* Luminous Background System (Shared across all pages) */}
        <div className="fixed inset-0 z-[-1] pointer-events-none overflow-hidden">
          {/* Base Layer */}
          <div className="absolute inset-0 bg-[var(--luminous-base)]" />

          {/* Animated Orbs */}
          <div className="absolute inset-0 opacity-[0.45] dark:opacity-[0.25] mix-blend-multiply dark:mix-blend-screen">
            <div className="absolute top-[-10%] left-[-10%] w-[60vw] h-[60vw] rounded-full bg-[var(--orb-blue)]/30 blur-[120px] animate-pulse" />
            <div className="absolute top-[30%] right-[-10%] w-[70vw] h-[70vw] rounded-full bg-[var(--orb-emerald)]/30 blur-[150px] animate-pulse [animation-delay:2s]" />
            <div className="absolute bottom-[-20%] left-[10%] w-[80vw] h-[80vw] rounded-full bg-[var(--orb-purple)]/30 blur-[130px] animate-pulse [animation-delay:4s]" />
          </div>

          {/* Grid & Noise */}
          <div className="absolute inset-0 opacity-[0.03] bg-[url('https://grainy-gradients.vercel.app/noise.svg')]" />
          <div
            className="absolute inset-0 opacity-[0.15]"
            style={{
              backgroundImage: `linear-gradient(to right, var(--grid-color) 1px, transparent 1px), linear-gradient(to bottom, var(--grid-color) 1px, transparent 1px)`,
              backgroundSize: "60px 60px",
              maskImage:
                "linear-gradient(to bottom, black 0%, transparent 80%)",
            }}
          />
        </div>

        <AppProviders>
          <div className="relative z-0 min-h-screen flex flex-col">
            {children}
          </div>
          <Toaster position="top-right" richColors />
        </AppProviders>
      </body>
    </html>
  );
}
