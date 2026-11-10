import { describe, expect, test, jest } from 'bun:test'
import { render, screen } from '@testing-library/react'

jest.mock('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, string | number>) => {
      const dict: Record<string, string> = {
        'copilot.qr.transferTo': 'Transfer {{amount}} to {{name}}',
        'copilot.qr.settlementTo': 'Settle {{amount}} with {{name}}',
        'copilot.qr.debtsCount': 'Debts included: {{count}}',
        'copilot.qr.from': 'From {{name}}',
        'copilot.qr.receiver': 'the receiver',
      }
      let out = dict[key] ?? key
      for (const [k, v] of Object.entries(vars ?? {})) {
        out = out.replace(`{{${k}}}`, String(v))
      }
      return out
    },
  }),
}))

import { BankTransferQrDescription } from '../parts/BankTransferQrDescription'

describe('BankTransferQrDescription', () => {
  test('captions the QR with receiver, amount, and description', () => {
    render(
      <BankTransferQrDescription
        amount={50000}
        receiverName="Nguyễn Văn A"
        description="Tiền sân tháng 4"
      />,
    )

    expect(screen.getByTestId('qr-description').textContent).toContain(
      'Nguyễn Văn A',
    )
    expect(screen.getByTestId('qr-description').textContent).toContain(
      '50000',
    )
    expect(screen.getByText('Tiền sân tháng 4')).toBeDefined()
  })

  test('settlement caption includes the debt count', () => {
    render(
      <BankTransferQrDescription
        amount={100000}
        receiverName="Nguyễn Văn A"
        variant="settlement"
        transferCount={3}
      />,
    )

    expect(screen.getByTestId('qr-description').textContent).toContain('Settle')
    expect(screen.getByText('Debts included: 3')).toBeDefined()
  })
})
