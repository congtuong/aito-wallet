import Link from "next/link";
import { PreferenceDock } from "@/components/PreferenceDock";
import { BrandMark } from "@/components/BrandMark";
import { BrandWordmark } from "@/components/BrandWordmark";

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
            <BrandMark size={44} priority />
            <BrandWordmark className="text-2xl" />
          </div>
        </Link>

        {/* Auth Card */}
        <div className="bg-card rounded-xl border shadow-lg">{children}</div>
      </div>
    </div>
  );
}
