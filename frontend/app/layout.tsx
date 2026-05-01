import type { Metadata } from "next";
import { Outfit } from "next/font/google";
import { Toaster } from "sonner";
import { AuthProvider } from "@/lib/auth";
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
    <html lang="en" className={`${outfit.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col bg-white text-slate-900 font-sans">
        {/* Luminous Background System (Shared across all pages) */}
        <div className="fixed inset-0 z-[-1] pointer-events-none overflow-hidden">
          {/* Base Layer */}
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(255,255,255,0.8)_0%,rgba(250,250,250,1)_100%)]" />

          {/* Animated Orbs */}
          <div className="absolute inset-0 opacity-[0.45] mix-blend-multiply">
            <div className="absolute top-[-10%] left-[-10%] w-[60vw] h-[60vw] rounded-full bg-blue-300/30 blur-[120px] animate-pulse" />
            <div className="absolute top-[30%] right-[-10%] w-[70vw] h-[70vw] rounded-full bg-emerald-200/30 blur-[150px] animate-pulse [animation-delay:2s]" />
            <div className="absolute bottom-[-20%] left-[10%] w-[80vw] h-[80vw] rounded-full bg-purple-300/30 blur-[130px] animate-pulse [animation-delay:4s]" />
          </div>

          {/* Grid & Noise */}
          <div className="absolute inset-0 opacity-[0.03] bg-[url('https://grainy-gradients.vercel.app/noise.svg')]" />
          <div
            className="absolute inset-0 opacity-[0.15]"
            style={{
              backgroundImage: `linear-gradient(to right, rgba(0,0,0,0.1) 1px, transparent 1px), linear-gradient(to bottom, rgba(0,0,0,0.1) 1px, transparent 1px)`,
              backgroundSize: "60px 60px",
              maskImage:
                "linear-gradient(to bottom, black 0%, transparent 80%)",
            }}
          />
        </div>

        <AuthProvider>
          <div className="relative z-0 min-h-screen flex flex-col">
            {children}
          </div>
          <Toaster position="top-right" richColors />
        </AuthProvider>
      </body>
    </html>
  );
}
