import { COPILOT_ACTIONS } from '../copilot/copilot-actions'

describe('COPILOT_ACTIONS', () => {
  it('registers the bank transfer QR action', () => {
    const action = COPILOT_ACTIONS.find((entry) => entry.name === 'generate_bank_transfer_qr')

    expect(action).toBeDefined()
    expect(action?.available).not.toBe('disabled')
  })
})
