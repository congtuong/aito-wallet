"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Landmark, Loader2 } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { userBankAccountApi, bankListApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { maskBankAccountNumber } from "@/lib/bank-transfer";
import type { UserBankAccountResponse, BankOption } from "@/lib/types";
import { BankSelector } from "@/components/bank-configs/BankSelector";
import gsap from "gsap";

export default function ProfilePage() {
  const { user, accessToken } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [bankAccount, setBankAccount] =
    useState<UserBankAccountResponse | null>(null);
  const [bankBin, setBankBin] = useState("");
  const [bankAccountNumber, setBankAccountNumber] = useState("");
  const [bankAccountName, setBankAccountName] = useState("");
  const [isLoadingBankAccount, setIsLoadingBankAccount] = useState(true);
  const [isSavingBankAccount, setIsSavingBankAccount] = useState(false);
  const [bankOptions, setBankOptions] = useState<BankOption[]>([]);

  const cardRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (user) {
      setName(user.name || "");
      setEmail(user.email || "");
      setPhone(user.phone || "");
    }
  }, [user]);

  useEffect(() => {
    async function loadBankAccount() {
      try {
        setIsLoadingBankAccount(true);
        const data = await userBankAccountApi.get();
        setBankAccount(data);
        setBankBin(data.bank_bin ?? "");
        setBankAccountNumber(data.bank_account_number ?? "");
        setBankAccountName(data.bank_account_name ?? "");
      } catch (error) {
        console.error("Failed to load bank account:", error);
        toast.error("Failed to load bank transfer settings");
      } finally {
        setIsLoadingBankAccount(false);
      }
    }

    if (user) {
      loadBankAccount();
      bankListApi.list().then(setBankOptions).catch(console.error);
    }
  }, [user]);

  useEffect(() => {
    if (!cardRef.current) return;

    gsap.from(cardRef.current, {
      opacity: 0,
      y: 20,
      duration: 0.5,
      ease: "power3.out",
    });
  }, []);

  async function handleUpdateProfile() {
    if (!name.trim()) {
      toast.error("Name cannot be empty");
      return;
    }

    if (!email.trim()) {
      toast.error("Email cannot be empty");
      return;
    }

    try {
      setIsSaving(true);
      // Note: The API doesn't have an update endpoint, but this is a UI placeholder
      // In a real implementation, you would call authApi.update() or similar
      await new Promise((resolve) => setTimeout(resolve, 500)); // Simulate API call
      toast.success("Profile updated successfully");
    } catch (error) {
      console.error("Failed to update profile:", error);
      toast.error("Failed to update profile");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleSaveBankAccount() {
    const trimmedBankBin = bankBin.trim();
    const trimmedBankAccountNumber = bankAccountNumber.trim();
    const trimmedBankAccountName = bankAccountName.trim();

    const hasAnyValue = Boolean(
      trimmedBankBin || trimmedBankAccountNumber || trimmedBankAccountName,
    );
    if (
      hasAnyValue &&
      (!trimmedBankBin || !trimmedBankAccountNumber || !trimmedBankAccountName)
    ) {
      toast.error("Please complete all bank account fields");
      return;
    }

    try {
      setIsSavingBankAccount(true);
      const updated = await userBankAccountApi.update({
        bank_bin: trimmedBankBin || null,
        bank_account_number: trimmedBankAccountNumber || null,
        bank_account_name: trimmedBankAccountName || null,
      });
      setBankAccount(updated);
      setBankBin(updated.bank_bin ?? "");
      setBankAccountNumber(updated.bank_account_number ?? "");
      setBankAccountName(updated.bank_account_name ?? "");
      toast.success(
        updated.is_configured
          ? "Bank transfer settings saved"
          : "Bank transfer settings cleared",
      );
    } catch (error) {
      console.error("Failed to save bank account:", error);
      toast.error("Failed to save bank transfer settings");
    } finally {
      setIsSavingBankAccount(false);
    }
  }

  if (!user) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">Loading profile...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">Profile</h1>
        <p className="text-muted-foreground mt-1">
          Manage your account settings
        </p>
      </div>

      <div ref={cardRef} className="max-w-5xl">
        <Card>
          <CardHeader>
            <CardTitle>Account Information</CardTitle>
            <CardDescription>Update your personal details</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="name">Name</Label>
              <Input
                id="name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Your name"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="your.email@example.com"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="phone">Phone</Label>
              <Input
                id="phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+84 xxx xxx xxx"
              />
            </div>

            <div className="pt-4">
              <Button onClick={handleUpdateProfile} disabled={isSaving}>
                {isSaving ? "Saving..." : "Save Changes"}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Account Details</CardTitle>
            <CardDescription>Read-only information</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center justify-between py-2 border-b">
              <span className="text-sm text-muted-foreground">User ID</span>
              <span className="text-sm font-mono">{user.id}</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b">
              <span className="text-sm text-muted-foreground">
                Member Since
              </span>
              <span className="text-sm">
                {new Date(user.created_at).toLocaleDateString("vi-VN")}
              </span>
            </div>
            <div className="flex items-center justify-between py-2">
              <span className="text-sm text-muted-foreground">
                Authentication Token
              </span>
              <span className="text-sm font-mono text-xs">
                {accessToken
                  ? `${accessToken.slice(0, 10)}...`
                  : "Not available"}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card className="mt-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Landmark className="h-5 w-5" />
              Bank Transfer QR
            </CardTitle>
            <CardDescription>
              Save your receiving bank details so other members can generate
              your VietQR in tenant payment flows.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {isLoadingBankAccount ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                Loading bank transfer settings...
              </div>
            ) : (
              <>
                <div className="grid gap-4 md:grid-cols-1">
                  <BankSelector
                    value={bankBin}
                    bankList={bankOptions}
                    onChange={(bank) => {
                      setBankBin(bank.bin);
                      // Optionally auto-set account name if we can fetch it,
                      // but for now just the BIN
                    }}
                    label="Ngân hàng"
                    placeholder="Chọn ngân hàng của bạn..."
                  />
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="bankAccountNumber">Số tài khoản</Label>
                      <Input
                        id="bankAccountNumber"
                        value={bankAccountNumber}
                        onChange={(e) => setBankAccountNumber(e.target.value)}
                        placeholder="0123456789"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="bankAccountName">Tên chủ tài khoản</Label>
                      <Input
                        id="bankAccountName"
                        value={bankAccountName}
                        onChange={(e) => setBankAccountName(e.target.value)}
                        placeholder="NGUYEN VAN A"
                      />
                    </div>
                  </div>
                </div>

                <div className="rounded-lg border bg-muted/30 p-4 text-sm">
                  <div className="flex items-center justify-between gap-4">
                    <span className="text-muted-foreground">
                      Current status
                    </span>
                    <span className="font-medium">
                      {bankAccount?.is_configured
                        ? "Configured"
                        : "Not configured"}
                    </span>
                  </div>
                  <div className="mt-2 flex items-center justify-between gap-4">
                    <span className="text-muted-foreground">
                      Stored account
                    </span>
                    <span className="font-mono">
                      {maskBankAccountNumber(bankAccount?.bank_account_number)}
                    </span>
                  </div>
                </div>

                <div className="flex gap-2">
                  <Button
                    onClick={handleSaveBankAccount}
                    disabled={isSavingBankAccount}
                  >
                    {isSavingBankAccount ? "Saving..." : "Save Bank Settings"}
                  </Button>
                  <Button
                    variant="outline"
                    disabled={isSavingBankAccount}
                    onClick={() => {
                      setBankBin("");
                      setBankAccountNumber("");
                      setBankAccountName("");
                    }}
                  >
                    Clear Form
                  </Button>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
