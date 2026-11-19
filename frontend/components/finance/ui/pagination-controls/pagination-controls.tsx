import React from "react";
import { ChevronLeft, ChevronRight, MoreHorizontal } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";

interface PaginationControlsProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  pageSize?: number;
  onPageSizeChange?: (size: number) => void;
  className?: string;
}

export function PaginationControls({
  currentPage,
  totalPages,
  onPageChange,
  pageSize,
  onPageSizeChange,
  className,
}: PaginationControlsProps) {
  if (totalPages <= 0) return null;

  const renderPageButtons = () => {
    const buttons = [];
    const maxVisiblePages = 5;

    if (totalPages <= maxVisiblePages) {
      for (let i = 1; i <= totalPages; i++) {
        buttons.push(i);
      }
    } else {
      if (currentPage <= 3) {
        buttons.push(1, 2, 3, 4, "...", totalPages);
      } else if (currentPage >= totalPages - 2) {
        buttons.push(1, "...", totalPages - 3, totalPages - 2, totalPages - 1, totalPages);
      } else {
        buttons.push(1, "...", currentPage - 1, currentPage, currentPage + 1, "...", totalPages);
      }
    }

    return buttons.map((page, index) => {
      if (page === "...") {
        return (
          <div key={`ellipsis-${index}`} className="flex h-10 w-10 items-center justify-center">
            <MoreHorizontal className="h-4 w-4 text-muted-foreground" />
          </div>
        );
      }

      const pageNumber = page as number;
      return (
        <Button
          key={pageNumber}
          variant={currentPage === pageNumber ? "default" : "outline"}
          size="icon"
          className={cn(
            "h-10 w-10 rounded-xl font-bold transition-colors",
            currentPage === pageNumber
              ? "bg-primary text-primary-foreground shadow-lg shadow-primary/20"
              : "hover:bg-primary/10 hover:text-primary border-primary/10"
          )}
          onClick={() => onPageChange(pageNumber)}
        >
          {pageNumber}
        </Button>
      );
    });
  };

  return (
    <div className={cn("flex flex-col sm:flex-row items-center justify-center gap-4 py-8", className)}>
      {/* Phones: the numbered track needs ~420px and clips at both edges, so
          the middle segment shows position instead of every page. One pair of
          arrow buttons serves both layouts. */}
      <div className="flex items-center gap-2">
        <Button
          variant="outline"
          size="icon"
          className="h-10 w-10 rounded-xl border-primary/10 hover:bg-primary/10 hover:text-primary disabled:opacity-30"
          onClick={() => onPageChange(currentPage - 1)}
          disabled={currentPage <= 1}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </Button>

        <span
          className="min-w-[4.5rem] text-center text-sm font-medium tabular-nums text-muted-foreground sm:hidden"
          aria-label={`Page ${currentPage} of ${totalPages}`}
        >
          {currentPage} / {totalPages}
        </span>

        <div className="hidden items-center gap-2 sm:flex">
          {renderPageButtons()}
        </div>

        <Button
          variant="outline"
          size="icon"
          className="h-10 w-10 rounded-xl border-primary/10 hover:bg-primary/10 hover:text-primary disabled:opacity-30"
          onClick={() => onPageChange(currentPage + 1)}
          disabled={currentPage >= totalPages}
          aria-label="Next page"
        >
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </Button>
      </div>

      {onPageSizeChange && pageSize && (
        <div className="flex items-center gap-2 ml-0 sm:ml-4">
 <span className="text-xs font-medium text-muted-foreground whitespace-nowrap">Show:</span>
          <Select
            value={pageSize.toString()}
            onValueChange={(val) => onPageSizeChange(parseInt(val))}
          >
            <SelectTrigger
              id="pagination-page-size"
              aria-label="Items per page"
              className="w-[70px] h-10 rounded-xl border-primary/10 bg-card font-bold text-foreground"
            >
              <SelectValue placeholder={pageSize.toString()} />
            </SelectTrigger>
            <SelectContent className="rounded-xl border-primary/5">
              <SelectItem value="5">5</SelectItem>
              <SelectItem value="10">10</SelectItem>
              <SelectItem value="20">20</SelectItem>
              <SelectItem value="50">50</SelectItem>
              <SelectItem value="100">100</SelectItem>
            </SelectContent>
          </Select>
        </div>
      )}
    </div>
  );
}
