import { Dictionary } from "../../types";

export const transfer: Dictionary = {
  'transfer.qr.generating': 'Generating Secure VietQR…',
  'transfer.qr.scanToPay': 'Scan to Pay',
  'transfer.qr.transferAmount': 'Transfer {{amount}} to {{name}}',
  'transfer.qr.missing': 'QR Payload Missing',
  'transfer.qr.sendRequest': 'Send Approval Request',
  'transfer.qr.requestSent': 'Approval Request Sent',
  'transfer.qr.footer': 'The receiver will be notified to verify your payment.',
  'transfer.qr.toast.generateFailed': 'Failed to generate QR code',
  'transfer.qr.toast.bankNotConfigured': 'This receiver has not configured bank details yet. Ask them to update their Profile bank settings.',
  'transfer.qr.toast.settlementGenerateFailed': 'Failed to generate Bank QR for this settlement',
  'transfer.qr.toast.requestSent': 'Approval request sent to {{name}}',
  'transfer.qr.toast.requestFailed': 'Failed to send approval request',
  'transfer.account.receiving': 'Receiving account',
  'transfer.account.personal': 'Personal account',
  'transfer.account.default': 'Default',
  'transfer.qr.statusLabel': 'Transfer status',
  'transfer.qr.referenceLabel': 'Transfer reference',
  'transfer.qr.amountLabel': 'Amount',
  'transfer.qr.receiverLabel': 'Receiver',
};
