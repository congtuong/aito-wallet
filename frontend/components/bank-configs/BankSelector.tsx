"use client"

import { useState, useEffect, useRef } from "react"
import { Input } from "@/components/settings/ui/input"
import { Label } from "@/components/settings/ui/label"
import { Search } from "lucide-react"
import type { BankOption } from "@/components/bank-configs/types/bank-list";
import { cn } from "@/components/parts/helpers/utils"

interface BankSelectorProps {
  value: string // Bank BIN
  bankList: BankOption[]
  onChange: (bank: BankOption) => void
  label?: string
  placeholder?: string
  required?: boolean
  className?: string
  id?: string
}

export function BankSelector({
  value,
  bankList,
  onChange,
  label = "Bank",
  placeholder = "Select bank...",
  required = false,
  className,
  id = "bank-selector",
}: BankSelectorProps) {
  const [search, setSearch] = useState("")
  const [isOpen, setIsOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)

  const selectedBank = bankList.find((b) => b.bin === value)

  const filteredBanks = bankList.filter(
    (b) =>
      b.shortName.toLowerCase().includes(search.toLowerCase()) ||
      b.name.toLowerCase().includes(search.toLowerCase()) ||
      b.bin.includes(search)
  )

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false)
      }
    }
    document.addEventListener("mousedown", handleClickOutside)
    return () => document.removeEventListener("mousedown", handleClickOutside)
  }, [])

  return (
    <div className={cn("space-y-2 relative", className)} ref={dropdownRef}>
      <Label htmlFor={id}>{label} {required && "*"}</Label>
      <div className="relative">
        <Input
          id={id}
          placeholder={selectedBank ? `${selectedBank.shortName} - ${selectedBank.name}` : placeholder}
          value={isOpen ? search : selectedBank ? selectedBank.shortName : search}
          onChange={(e) => {
            setSearch(e.target.value)
            setIsOpen(true)
          }}
          onFocus={() => setIsOpen(true)}
          className="pr-10"
        />
        <div className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground">
          <Search className="h-4 w-4" />
        </div>
      </div>

      {isOpen && filteredBanks.length > 0 && (
        <div className="absolute z-50 w-full mt-1 max-h-60 overflow-y-auto bg-popover text-popover-foreground border rounded-md shadow-xl animate-in fade-in zoom-in-95 duration-200">
          <div className="p-1">
            {filteredBanks.map((bank) => (
              <button
                key={bank.bin}
                type="button"
                className={cn(
                  "flex flex-col w-full px-3 py-2 text-left hover:bg-accent hover:text-accent-foreground rounded-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background",
                  value === bank.bin && "bg-accent text-accent-foreground"
                )}
                onClick={() => {
                  onChange(bank)
                  setSearch("")
                  setIsOpen(false)
                }}
              >
                <span className="font-medium text-sm">{bank.shortName}</span>
                <span className="text-xs text-muted-foreground truncate">{bank.name}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {isOpen && filteredBanks.length === 0 && search && (
        <div className="absolute z-50 w-full mt-1 p-4 bg-popover text-popover-foreground border rounded-md shadow-xl text-center text-sm text-muted-foreground">
          No banks found
        </div>
      )}
    </div>
  )
}
