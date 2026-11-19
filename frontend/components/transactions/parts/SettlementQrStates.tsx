"use client";

import type { ReactNode } from "react";
import { CheckCircle2, Loader2, X } from "lucide-react";

export interface SettlementQrLoadingStateProps {
  label: string;
}

export function SettlementQrLoadingState({
  label,
}: SettlementQrLoadingStateProps) {
  return (
    <div className="flex flex-col items-center justify-center p-12 space-y-4">
      <Loader2 className="h-12 w-12 animate-spin text-primary opacity-20" />
      <p className="text-sm font-medium text-muted-foreground animate-pulse">
        {label}
      </p>
    </div>
  );
}

export interface SettlementQrStateShellProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
}

export function SettlementQrStateShell({
  title,
  onClose,
  children,
}: SettlementQrStateShellProps) {
  return (
    <div className="flex flex-col items-center p-8 space-y-6 bg-card rounded-[2.5rem]">
      <div className="w-full flex items-center justify-between">
        <h2 className="text-2xl font-black tracking-tight text-foreground">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          className="h-8 w-8 rounded-full bg-muted flex items-center justify-center hover:bg-muted/80 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
          aria-label="Close"
        >
          <X className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        </button>
      </div>
      {children}
    </div>
  );
}

export interface SettlementQrPaidStateProps {
  title: string;
  onClose: () => void;
  paidLabel: string;
  footerLabel: string;
}

export function SettlementQrPaidState({
  title,
  onClose,
  paidLabel,
  footerLabel,
}: SettlementQrPaidStateProps) {
  return (
    <SettlementQrStateShell title={title} onClose={onClose}>
      <div className="flex flex-col items-center gap-3 p-6 rounded-2xl bg-accent/10 border border-accent/20 w-full">
        <CheckCircle2 className="h-10 w-10 text-accent" />
        <span className="font-bold text-accent">
          {paidLabel}
        </span>
      </div>
      <p className="text-xs font-medium text-muted-foreground  px-4">
        {footerLabel}
      </p>
    </SettlementQrStateShell>
  );
}

export interface SettlementQrBankMissingStateProps {
  title: string;
  onClose: () => void;
  summary: string;
  amountLabel: string;
  notConfiguredLabel: string;
  notConfiguredHelp: string;
  footerLabel: string;
}

export function SettlementQrBankMissingState({
  title,
  onClose,
  summary,
  amountLabel,
  notConfiguredLabel,
  notConfiguredHelp,
  footerLabel,
}: SettlementQrBankMissingStateProps) {
  return (
    <SettlementQrStateShell title={title} onClose={onClose}>
      <p className="text-sm text-muted-foreground font-medium text-center">
        {summary}
      </p>
      <p className="text-3xl font-black text-primary">
        {amountLabel}
      </p>
      <div className="flex aspect-square w-full max-w-[300px] flex-col items-center justify-center rounded-xl border border-dashed border-muted-foreground/30 bg-muted px-6 text-center">
        <p className="text-sm font-semibold text-foreground">
          {notConfiguredLabel}
        </p>
        <p className="mt-2 text-xs text-muted-foreground">
          {notConfiguredHelp}
        </p>
      </div>
      <p className="text-xs font-medium text-muted-foreground  px-4">
        {footerLabel}
      </p>
    </SettlementQrStateShell>
  );
}
