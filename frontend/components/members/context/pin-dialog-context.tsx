"use client";

import * as React from "react";

import { ResetPinDialog } from "@/components/members/ResetPinDialog";
import { SetPinDialog } from "@/components/members/SetPinDialog";

/** The member a PIN dialog is about. */
export interface MemberPinTarget {
  id: string;
  name: string;
}

type PinDialogState =
  | { mode: "set"; target: MemberPinTarget }
  | { mode: "reset"; target: MemberPinTarget }
  | null;

interface MemberPinDialogApi {
  /** Open the "set a chosen PIN" dialog for a member. */
  openSetPin: (target: MemberPinTarget) => void;
  /** Open the "reset to a random PIN" dialog for a member. */
  openResetPin: (target: MemberPinTarget) => void;
}

const MemberPinDialogContext = React.createContext<MemberPinDialogApi | null>(
  null,
);

/**
 * Owns the member PIN dialogs for a member list.
 *
 * The dialogs used to live inside the table row they belong to. A row
 * disappears the moment the search filters that member out — and a
 * dialog inside it took the whole dialog with it, so the admin's
 * half-typed PIN vanished mid-edit. Owning the dialogs here, above the
 * list, means the list can change underneath them without touching
 * them.
 *
 * The row buttons are the triggers; they only say *which* member.
 */
export function MemberPinDialogProvider({
  tenantId,
  onChanged,
  children,
}: {
  tenantId: string;
  /** Called after a PIN was set or reset, so the list can show it. */
  onChanged?: () => void;
  children: React.ReactNode;
}) {
  const [state, setState] = React.useState<PinDialogState>(null);

  const api = React.useMemo<MemberPinDialogApi>(
    () => ({
      openSetPin: (target) => setState({ mode: "set", target }),
      openResetPin: (target) => setState({ mode: "reset", target }),
    }),
    [],
  );

  const close = React.useCallback(() => setState(null), []);

  return (
    <MemberPinDialogContext.Provider value={api}>
      {children}
      {state?.mode === "set" ? (
        <SetPinDialog
          tenantId={tenantId}
          memberId={state.target.id}
          memberName={state.target.name}
          onClose={close}
          onChanged={onChanged}
        />
      ) : null}
      {state?.mode === "reset" ? (
        <ResetPinDialog
          tenantId={tenantId}
          memberId={state.target.id}
          memberName={state.target.name}
          onClose={close}
          onChanged={onChanged}
        />
      ) : null}
    </MemberPinDialogContext.Provider>
  );
}

/**
 * The PIN dialog triggers. Throws outside a provider — a button with no
 * way to open its dialog is a bug, not a state to work around.
 */
export function useMemberPinDialog(): MemberPinDialogApi {
  const context = React.useContext(MemberPinDialogContext);
  if (!context) {
    throw new Error(
      "useMemberPinDialog must be used inside a MemberPinDialogProvider",
    );
  }
  return context;
}
