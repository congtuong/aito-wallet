import type { Metadata, Viewport } from "next";
import { Outfit } from "next/font/google";
import { Toaster } from "sonner";
import { AppProviders } from "@/components/AppProviders";
import "./globals.css";

// W1 design system: bind Outfit so `--font-outfit` resolves. Outfit exposes
// only `latin` + `latin-ext` via next/font; vi locale glyphs fall through to
// the system stack declared in globals.css.
const outfit = Outfit({
  subsets: ["latin"],
  variable: "--font-outfit",
  display: "swap",
});

export const metadata: Metadata = {
  title: "CourtPay - Badminton Fee Management",
  description: "Group expense management for badminton groups",
};

// `viewportFit: "cover"` is what makes `env(safe-area-inset-*)` resolve on
// iOS, so the owner shell's nav bar and tab bar can sit edge-to-edge and
// still clear the notch and the home indicator.
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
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
        {/* W1 a11y: skip-link surfaces only when keyboard-focused. */}
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-[100] focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground focus:shadow-glow-primary"
        >
          Skip to main content
        </a>

        {/* Luminous Background System (Shared across all pages) */}
        <div className="fixed inset-0 z-[-1] pointer-events-none overflow-hidden">
          {/* Base Layer */}
          <div className="absolute inset-0 bg-[var(--luminous-base)]" />

          {/* Orbs — static. Animated pulse + heavy blur kept the GPU compositor
              repainting every tick; static gradient looks the same and costs
              zero paint time. */}
          {/* Mobile compositor budget: three 60–80vw layers with 120–150px
              blurs cost GPU memory and slow scrolling on phones. The base
              colour plus grid carry the look there; the orbs return at md. */}
          <div className="absolute inset-0 hidden opacity-[0.45] mix-blend-multiply dark:opacity-[0.25] dark:mix-blend-screen md:block">
            <div className="absolute top-[-10%] left-[-10%] w-[60vw] h-[60vw] rounded-full bg-[var(--orb-blue)]/30 blur-[120px]" />
            <div className="absolute top-[30%] right-[-10%] w-[70vw] h-[70vw] rounded-full bg-[var(--orb-emerald)]/30 blur-[150px]" />
            <div className="absolute bottom-[-20%] left-[10%] w-[80vw] h-[80vw] rounded-full bg-[var(--orb-purple)]/30 blur-[130px]" />
          </div>

          {/* Grid & Noise */}
          <div className="absolute inset-0 opacity-[0.03] bg-[url('/noise.svg')]" />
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
