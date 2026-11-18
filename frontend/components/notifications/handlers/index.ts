import { NotificationActionFactory } from '../NotificationActionFactory';
import { TransferApprovalAction } from './TransferApprovalAction';
import { SettlementConfirmAction } from './SettlementConfirmAction';
import { CashOutApprovalAction } from './CashOutApprovalAction';
import { EventRsvpAction } from './EventRsvpAction';

export { TransferApprovalAction } from './TransferApprovalAction';
export { SettlementConfirmAction } from './SettlementConfirmAction';
export { CashOutApprovalAction } from './CashOutApprovalAction';
export { EventRsvpAction } from './EventRsvpAction';

export const notificationActionFactory = new NotificationActionFactory();

notificationActionFactory.register({
  type: 'transfer_approval',
  component: TransferApprovalAction,
  shouldRender: (n) => Array.isArray(n.notif_metadata?.actions) && n.notif_metadata.actions.length > 0,
});

notificationActionFactory.register({
  type: 'cash_out_approval',
  component: CashOutApprovalAction,
  shouldRender: (n) =>
    Array.isArray(n.notif_metadata?.actions) &&
    n.notif_metadata.actions.length > 0,
});

notificationActionFactory.register({
  type: 'settlement_created',
  component: SettlementConfirmAction,
  shouldRender: (n) => typeof n.notif_metadata?.batch_id === 'string',
});

notificationActionFactory.register({
  type: 'event_created',
  component: EventRsvpAction,
  shouldRender: (n) =>
    Array.isArray(n.notif_metadata?.actions) && n.notif_metadata.actions.length > 0,
});

notificationActionFactory.register({
  type: 'event_reminder',
  component: EventRsvpAction,
  shouldRender: (n) =>
    Array.isArray(n.notif_metadata?.actions) && n.notif_metadata.actions.length > 0,
});
