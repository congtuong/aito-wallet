"use client";

import React, { createContext, useContext, useState } from "react";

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

  const open = (type: ActionType = "none") => {
    setActiveType(type);
    setIsOpen(true);
  };
  const close = () => {
    setIsOpen(false);
    setActiveType("none");
  };

  return (
    <QuickActionContext.Provider value={{ isOpen, activeType, open, close }}>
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
