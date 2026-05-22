"use client";

import { useEffect, useRef, useState } from "react";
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
import { useLocale } from "@/lib/locale-context";
import gsap from "gsap";
import { ShieldAlert, KeyRound, ArrowLeft } from "lucide-react";

export default function JoinPage() {
  const { t } = useLocale();
  const [inviteCode, setInviteCode] = useState("");
  const [pin, setPin] = useState("");
  const [step, setStep] = useState<"code" | "pin">("code");
  const [isLoading, setIsLoading] = useState(false);
  const [isLockedOut, setIsLockedOut] = useState(false);
  const [lockoutMessage, setLockoutMessage] = useState("");

  const cardRef = useRef<HTMLDivElement>(null);
  const titleRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const innerContainerRef = useRef<HTMLDivElement>(null);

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

  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const code = params.get("code");
      if (code) {
        setInviteCode(code);
      }
    }
  }, []);

  useEffect(() => {
    if (step === "pin" && innerContainerRef.current) {
      gsap.fromTo(
        innerContainerRef.current,
        { opacity: 0, x: 40 },
        { opacity: 1, x: 0, duration: 0.5, ease: "power3.out" },
      );
    }
  }, [step]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (!inviteCode.trim()) {
      toast.error(t("home.enterInviteCode"));
      return;
    }

    if (
      step === "pin" &&
      (!pin.trim() || pin.length !== 4 || !/^\d+$/.test(pin))
    ) {
      toast.error(t("home.pinHelp"));
      return;
    }

    try {
      setIsLoading(true);
      const tenant = await tenantApi.join({
        invite_code: inviteCode.trim(),
        pin: step === "pin" ? pin : undefined,
      });
      toast.success(t("home.toast.groupJoined"));
      window.location.href = `/t/${tenant.id}`;
    } catch (err: unknown) {
      const error = err as { status?: number; message?: string };
      console.error("Failed to join group:", error);

      if (error.status === 429) {
        setIsLockedOut(true);
        setLockoutMessage(error.message || t("home.toast.lockout"));
        toast.error(t("home.toast.lockout"));
      } else if (
        error.status === 400 &&
        error.message?.includes("PIN is required")
      ) {
        // Smoothly transition to PIN step
        toast.info(t("home.pinStepTitle"));
        if (innerContainerRef.current) {
          gsap.to(innerContainerRef.current, {
            opacity: 0,
            x: -40,
            duration: 0.3,
            ease: "power3.in",
            onComplete: () => {
              setStep("pin");
            },
          });
        } else {
          setStep("pin");
        }
      } else if (
        error.status === 400 &&
        error.message?.includes("Invalid PIN")
      ) {
        toast.error(t("home.toast.invalidPin"));
      } else {
        toast.error(error.message || t("home.toast.invalidInviteCode"));
      }
    } finally {
      setIsLoading(false);
    }
  }

  // Handle PIN input change to ensure only digits
  function handlePinChange(value: string) {
    const sanitized = value.replace(/\D/g, "").slice(0, 4);
    setPin(sanitized);
  }

  if (isLockedOut) {
    return (
      <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
        <div className="w-full max-w-md">
          <Card className="border-destructive/55 shadow-lg shadow-destructive/5">
            <CardHeader className="space-y-2 text-center">
              <div className="mx-auto w-12 h-12 rounded-full bg-destructive/10 flex items-center justify-center text-destructive mb-2 animate-pulse">
                <ShieldAlert size={28} />
              </div>
              <CardTitle className="text-2xl font-bold text-destructive">
                Access Locked
              </CardTitle>
              <CardDescription className="text-center font-medium px-4">
                {lockoutMessage}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Button
                type="button"
                className="w-full"
                onClick={() => (window.location.href = "/init")}
              >
                {t("home.backToHome")}
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
      <div ref={cardRef} className="w-full max-w-md">
        <Card className="shadow-lg hover:shadow-xl transition-all duration-300">
          <CardHeader className="space-y-1">
            <div ref={titleRef}>
              <CardTitle className="text-2xl font-bold text-center flex items-center justify-center gap-2">
                {step === "pin" ? (
                  <>
                    <KeyRound
                      className="text-primary animate-bounce duration-1000"
                      size={24}
                    />
                    {t("home.pinStepTitle")}
                  </>
                ) : (
                  t("home.joinGroup")
                )}
              </CardTitle>
            </div>
            <CardDescription className="text-center">
              {step === "pin" ? t("home.pinHelp") : t("home.joinDesc")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form ref={formRef} onSubmit={handleSubmit} className="space-y-4">
              <div ref={innerContainerRef} className="space-y-4">
                {step === "code" ? (
                  <div className="space-y-2">
                    <label htmlFor="inviteCode" className="text-sm font-medium">
                      {t("home.inviteCodeLabel")}
                    </label>
                    <Input
                      id="inviteCode"
                      value={inviteCode}
                      onChange={(e) => setInviteCode(e.target.value)}
                      placeholder={t("home.enterInviteCode")}
                      className="font-mono text-center tracking-wider text-base h-11"
                      autoFocus
                    />
                    <p className="text-xs text-muted-foreground">
                      {t("home.inviteCodeHelp")}
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="space-y-2">
                      <label
                        htmlFor="pin"
                        className="text-sm font-medium flex justify-between"
                      >
                        <span>{t("home.pinLabel")}</span>
                        <span className="text-xs text-muted-foreground font-mono">
                          {pin.length}/4
                        </span>
                      </label>
                      <Input
                        id="pin"
                        type="password"
                        inputMode="numeric"
                        pattern="[0-9]*"
                        maxLength={4}
                        value={pin}
                        onChange={(e) => handlePinChange(e.target.value)}
                        placeholder={t("home.pinPlaceholder")}
                        className="font-mono text-center text-2xl tracking-[1em] pl-[1em] h-12"
                        autoFocus
                      />
                    </div>

                    <div className="flex gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => {
                          setStep("code");
                          setPin("");
                        }}
                        className="w-1/3 flex items-center justify-center gap-1"
                      >
                        <ArrowLeft size={16} />
                        Back
                      </Button>
                      <Button
                        type="submit"
                        className="flex-1"
                        disabled={isLoading || pin.length !== 4}
                      >
                        {isLoading
                          ? t("home.joining")
                          : t("home.verifyAndJoin")}
                      </Button>
                    </div>
                  </div>
                )}
              </div>

              {step === "code" && (
                <Button
                  type="submit"
                  className="w-full h-11"
                  disabled={isLoading}
                >
                  {isLoading ? t("home.joining") : t("home.joinGroup")}
                </Button>
              )}

              {step === "code" && (
                <div className="text-center">
                  <Button
                    type="button"
                    variant="link"
                    className="text-sm"
                    onClick={() => (window.location.href = "/init")}
                  >
                    {t("home.backToHome")}
                  </Button>
                </div>
              )}
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
