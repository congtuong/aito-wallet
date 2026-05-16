import { Dictionary } from "../../types";

export const settlement: Dictionary = {
  'settlement.qr.title': 'Settle All',
  'settlement.qr.creating': 'Creating settlement batch...',
  'settlement.qr.summary': 'Settle {{count}} debts for {{name}}',
  'settlement.qr.missingQr': 'Missing QR data',
  'settlement.qr.bankInfo': 'Bank Details',
  'settlement.qr.confirmPayment': 'Confirm Payment Received',
  'settlement.qr.cancel': 'Cancel Settlement',
  'settlement.qr.paid': 'Payment Completed',
  'settlement.qr.footer': 'Scan the QR code to pay. The recipient can manually confirm if no webhook is set up.',
  'settlement.qr.toast.createFailed': 'Failed to create settlement batch',
  'settlement.qr.toast.confirmed': 'Payment confirmed successfully',
  'settlement.qr.toast.confirmFailed': 'Failed to confirm payment',
  'settlement.qr.toast.cancelled': 'Settlement batch cancelled',
  'settlement.qr.toast.cancelFailed': 'Failed to cancel settlement batch',
  'debts.settleAll.title': 'Settle All',
  'debts.settleAll.subtitle': 'Pay off all debts to one person in a single transfer.',
  'debts.settleAll.settleBtn': 'Settle',
  'debts.settleAll.transfers': '{{count}} transfers',
  'debts.settleAll.empty': 'No debts to settle.',
};
