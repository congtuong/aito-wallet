'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import QRCode from 'qrcode'
import { Landmark } from 'lucide-react'

import { BaseToolRenderer } from './BaseToolRenderer'
import { BankTransferQrDescription } from './parts/BankTransferQrDescription'
import { BankTransferQrDetails } from './parts/BankTransferQrDetails'
import { BankTransferQrImage } from './parts/BankTransferQrImage'
import { BankTransferQrTransferContent } from './parts/BankTransferQrTransferContent'
import {
  extractSettlementQrItems,
  type SettlementQrItem,
} from './parts/settlement-qr-payload'
import { unwrapToolResult } from './parts/bank-transfer-qr-payload'
import { useLocale } from '@/components/members/context/locale-context'
import { usePrefersReducedMotion } from '@/components/motion/hooks/use-prefers-reduced-motion'

interface Props {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  result?: unknown
}

function SettlementQrCard({ item }: { item: SettlementQrItem }) {
  const [dataUrl, setDataUrl] = useState<string | null>(null)

  useEffect(() => {
    let disposed = false

    async function render() {
      if (!item.qr_payload) {
        setDataUrl(null)
        return
      }
      if (item.qr_payload.startsWith('http')) {
        setDataUrl(item.qr_payload)
        return
      }
      const url = await QRCode.toDataURL(item.qr_payload, {
        width: 280,
        margin: 1,
      })
      if (!disposed) setDataUrl(url)
    }

    void render()
    return () => {
      disposed = true
    }
  }, [item.qr_payload])

  return (
    <div className="space-y-4">
      {dataUrl ? <BankTransferQrImage dataUrl={dataUrl} /> : null}

      <BankTransferQrDescription
        amount={item.total_amount}
        receiverName={item.to_member_name}
        senderName={item.from_member_name}
        variant="settlement"
        transferCount={item.transfer_count}
      />

      <BankTransferQrDetails
        amount={item.total_amount}
        bankAccountNumber={item.bank_account_number}
        bankAccountName={item.bank_account_name}
        bankBin={item.bank_bin}
        bankName={item.bank_name}
      />

      <BankTransferQrTransferContent
        transferContent={item.transfer_content}
        onCopy={() => {
          if (navigator?.clipboard) {
            void navigator.clipboard.writeText(item.transfer_content)
          }
        }}
      />
    </div>
  )
}

/**
 * QR cards for settlement batches.
 *
 * Handles both shapes:
 * - `settle_all_debts` / `settle_all_debts_from_debtor` → one creditor / one card
 * - `bulk_create_net_settlements` → one card per creditor
 *
 * "Settle Bob and Alice" therefore renders two captioned QR cards, each
 * for exactly the person the user named — never the whole group.
 */
export function SettlementQrRenderer({ status, result }: Props) {
  const { t } = useLocale()
  const unwrapped = useMemo(() => unwrapToolResult(result), [result])
  const items = useMemo(() => extractSettlementQrItems(unwrapped), [unwrapped])
  const containerRef = useRef<HTMLDivElement>(null)
  const reduced = usePrefersReducedMotion()

  useEffect(() => {
    if (items.length === 0) return
    // The card is taller than the chat viewport; center it once so the
    // user does not land on a half-scrolled code.
    const timer = window.setTimeout(() => {
      containerRef.current?.scrollIntoView({
        block: 'center',
        behavior: reduced ? 'auto' : 'smooth',
      })
    }, 350)
    return () => window.clearTimeout(timer)
  }, [items.length, reduced])

  if (status === 'executing' && items.length === 0) {
    return (
      <BaseToolRenderer
        status={status}
        title={t('copilot.qr.generating')}
        icon={Landmark}
      >
        <p className="text-xs italic text-muted-foreground">
          {t('copilot.qr.generating')}
        </p>
      </BaseToolRenderer>
    )
  }

  if (items.length === 0) {
    return <></>
  }

  const title =
    items.length > 1
      ? t('copilot.qr.settlementsTitle', { count: items.length })
      : t('copilot.qr.settlementTitle')

  return (
    <BaseToolRenderer status={status} title={title} icon={Landmark}>
      <div ref={containerRef} className="divide-y divide-border/60">
        {items.map((item) => (
          <div key={item.batch_id} className="py-4 first:pt-0 last:pb-0">
            <SettlementQrCard item={item} />
          </div>
        ))}
      </div>
    </BaseToolRenderer>
  )
}
