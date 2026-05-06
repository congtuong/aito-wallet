import Link from "next/link";
import { PreferenceDock } from "@/components/PreferenceDock";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4 bg-gradient-to-br from-background via-background to-muted/20">
      <div className="absolute top-4 right-4">
        <PreferenceDock />
      </div>
      <div className="w-full max-w-md">
        {/* Logo */}
        <Link href="/" className="flex items-center justify-center mb-8">
          <div className="flex items-center gap-2">
            <div className="w-10 h-10 rounded-lg bg-primary flex items-center justify-center">
              <span className="text-primary-foreground font-bold text-xl">
                C
              </span>
            </div>
            <span className="text-2xl font-bold">CourtPay</span>
          </div>
        </Link>

        {/* Auth Card */}
        <div className="bg-card rounded-xl border shadow-lg">{children}</div>
      </div>
    </div>
  );
}
