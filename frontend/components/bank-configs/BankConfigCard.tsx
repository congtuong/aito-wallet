import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Pencil, Trash2, Landmark, QrCode } from "lucide-react"
import { useLocale } from "@/lib/locale-context"
import type { BankConfigResponse } from "@/lib/types"

interface BankConfigCardProps {
  config: BankConfigResponse
  onEdit: () => void
  onDelete: () => void
  canEdit: boolean
  onPreviewQR?: () => void
}

function maskAccountNumber(accountNumber: string): string {
  if (accountNumber.length <= 7) return accountNumber
  return accountNumber.slice(0, 3) + "****" + accountNumber.slice(-4)
}

export function BankConfigCard({ config, onEdit, onDelete, canEdit, onPreviewQR }: BankConfigCardProps) {
  const { t } = useLocale()

  return (
    <Card className="group overflow-hidden border-primary/5 bg-card transition-all hover:shadow-lg hover:border-primary/20">
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-primary/10 text-primary group-hover:bg-primary group-hover:text-white transition-colors">
              <Landmark className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-lg text-foreground">{config.bank_short_name}</span>
                {config.is_default && (
                  <Badge className="bg-primary/20 text-primary hover:bg-primary/30 border-none px-1.5 py-0 text-[10px] uppercase font-bold tracking-wider">
                    {t("settings.bank.default")}
                  </Badge>
                )}
              </div>
              <p className="text-xs text-muted-foreground font-medium uppercase truncate max-w-[150px]">
                {config.bank_name}
              </p>
            </div>
          </div>
          <div className="flex gap-1">
            {onPreviewQR && (
              <Button variant="ghost" size="icon" onClick={onPreviewQR} title={t("settings.bank.previewQR")}>
                <QrCode className="h-4 w-4 text-muted-foreground" />
              </Button>
            )}
            {canEdit && (
              <>
                <Button variant="ghost" size="icon" onClick={onEdit} title={t("common.edit")}>
                  <Pencil className="h-4 w-4" />
                </Button>
                <Button variant="ghost" size="icon" onClick={onDelete} title={t("common.delete")}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </>
            )}
          </div>
        </div>

        <div className="mt-6 space-y-3">
          <div className="flex flex-col">
            <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">{t("settings.bank.accountNumber")}</span>
            <span className="font-mono text-base font-medium tracking-tight text-foreground">
              {maskAccountNumber(config.bank_account_number)}
            </span>
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider">{t("settings.bank.accountName")}</span>
            <span className="font-semibold uppercase text-sm tracking-wide text-foreground">
              {config.bank_account_name}
            </span>
          </div>
        </div>

        {config.label && (
          <div className="mt-4">
            <Badge variant="outline" className="text-[10px] font-medium border-primary/10 bg-primary/5 text-primary">
              {config.label}
            </Badge>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
