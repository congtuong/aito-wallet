import { COPILOT_ACTIONS } from '../copilot/copilot-actions'

describe('COPILOT_ACTIONS', () => {
  it('registers the bank transfer QR action', () => {
    const action = COPILOT_ACTIONS.find((entry) => entry.name === 'generate_bank_transfer_qr')

    expect(action).toBeDefined()
    expect(action?.available).not.toBe('disabled')
  })

  it('registers the incoming debtor settlement QR action', () => {
    const action = COPILOT_ACTIONS.find((entry) => entry.name === 'settle_all_debts_from_debtor')

    expect(action).toBeDefined()
    expect(action?.available).not.toBe('disabled')
  })
})
