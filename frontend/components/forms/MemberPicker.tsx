"use client";
import { cn } from "@/components/parts/helpers/utils";

export interface MemberOption {
  id: string;
  name: string;
  avatarUrl?: string | null;
}

interface Props {
  members: MemberOption[];
  selected: Set<string>;
  onToggle: (id: string) => void;
  cols?: 2 | 3 | 4;
}

// Grid of selectable member tiles. Used for split selection and quick-pick.
export function MemberPicker({ members, selected, onToggle, cols = 2 }: Props) {
  const gridClass =
    cols === 3 ? "grid-cols-3" : cols === 4 ? "grid-cols-4" : "grid-cols-2";
  return (
    <div className={cn("grid gap-2", gridClass)}>
      {members.map((m) => {
        const isSelected = selected.has(m.id);
        return (
          <label
            key={m.id}
            data-mp
            className={cn(
              "flex items-center gap-2 p-2 rounded-md border cursor-pointer transition-colors",
              isSelected
                ? "border-primary bg-primary/5"
                : "border-border hover:bg-muted/50",
            )}
          >
            <input
              type="checkbox"
              checked={isSelected}
              onChange={() => onToggle(m.id)}
              aria-label={`Select ${m.name}`}
              className="h-4 w-4 rounded border-border accent-primary"
            />
            <span className="text-sm truncate flex-1">{m.name}</span>
          </label>
        );
      })}
    </div>
  );
}
