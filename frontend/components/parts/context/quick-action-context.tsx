"use client";

import React, { createContext, useCallback, useContext, useMemo, useState } from "react";

export type ActionType = "none" | "expense" | "member" | "topup";

interface QuickActionContextType {
  isOpen: boolean;
  activeType: ActionType;
  open: (type?: ActionType) => void;
  close: () => void;
}

const QuickActionContext = createContext<QuickActionContextType | undefined>(undefined);

export function QuickActionProvider({ children }: { children: React.ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);
  const [activeType, setActiveType] = useState<ActionType>("none");

  const open = useCallback((type: ActionType = "none") => {
    setActiveType(type);
    setIsOpen(true);
  }, []);
  const close = useCallback(() => {
    setIsOpen(false);
  }, []);

  const value = useMemo(
    () => ({ isOpen, activeType, open, close }),
    [isOpen, activeType, open, close],
  );

  return (
    <QuickActionContext.Provider value={value}>
      {children}
    </QuickActionContext.Provider>
  );
}

export function useQuickAction() {
  const context = useContext(QuickActionContext);
  if (context === undefined) {
    throw new Error("useQuickAction must be used within a QuickActionProvider");
  }
  return context;
}
