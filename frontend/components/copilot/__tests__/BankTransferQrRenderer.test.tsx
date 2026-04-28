import { render, screen, waitFor } from '@testing-library/react'

import { BankTransferQrRenderer, unwrapToolResult } from '../BankTransferQrRenderer'

jest.mock('qrcode', () => ({
  toDataURL: jest.fn().mockResolvedValue('data:image/png;base64,qr'),
}))

jest.mock('@/lib/api', () => ({
  formatVnd: (amount: number) => `${amount.toLocaleString('en-US')} VND`,
}))

describe('BankTransferQrRenderer', () => {
  it('unwraps wrapped tool results', () => {
    expect(
      unwrapToolResult(
        JSON.stringify({
          __tool_name__: 'generate_bank_transfer_qr',
          result: { transfer_id: 'transfer-1' },
        }),
      ),
    ).toEqual({ transfer_id: 'transfer-1' })
  })

  it('renders QR details from wrapped tool result', async () => {
    render(
      <BankTransferQrRenderer
        status="complete"
        result={JSON.stringify({
          __tool_name__: 'generate_bank_transfer_qr',
          result: {
            transfer_id: 'transfer-1',
            tenant_id: 'tenant-1',
            payer_member_id: 'member-1',
            receiver_member_id: 'member-2',
            amount: 120000,
            description: 'Settlement for court',
            transfer_content: 'BMABC1234567890ABC1234567890ABC1',
            status: 'pending',
            bank_bin: '970422',
            bank_account_number: '123456789',
            bank_account_name: 'NGUYEN VAN A',
            qr_payload: '000201010212',
            created_at: '2026-01-01T00:00:00Z',
          },
        })}
      />,
    )

    expect(screen.getByText('123,456,789')).toBeInTheDocument()
    expect(screen.getByText('NGUYEN VAN A')).toBeInTheDocument()
    expect(screen.getByText('970422')).toBeInTheDocument()
    expect(screen.getByText('120,000 VND')).toBeInTheDocument()
    expect(screen.getByText('BMABC1234567890ABC1234567890ABC1')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByAltText('Bank transfer QR')).toBeInTheDocument()
    })
  })
})
