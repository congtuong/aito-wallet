"use client";

import { Loader2 } from "lucide-react";
import { Button } from "@/components/members/ui/button";

export interface TransactionFormSubmitButtonProps {
  isSubmitting: boolean;
  label: string;
}

export function TransactionFormSubmitButton({
  isSubmitting,
  label,
}: TransactionFormSubmitButtonProps) {
  return (
    <Button type="submit" disabled={isSubmitting}>
      {isSubmitting && (
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
      )}
      {label}
    </Button>
  );
}
