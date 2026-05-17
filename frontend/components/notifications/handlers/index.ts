import { NotificationActionFactory } from '../NotificationActionFactory';
import { TransferApprovalAction } from './TransferApprovalAction';
import { SettlementConfirmAction } from './SettlementConfirmAction';

export { TransferApprovalAction } from './TransferApprovalAction';
export { SettlementConfirmAction } from './SettlementConfirmAction';

export const notificationActionFactory = new NotificationActionFactory();

notificationActionFactory.register({
  type: 'transfer_approval',
  component: TransferApprovalAction,
  shouldRender: (n) => Array.isArray(n.notif_metadata?.actions) && n.notif_metadata.actions.length > 0,
});

notificationActionFactory.register({
  type: 'settlement_created',
  component: SettlementConfirmAction,
  shouldRender: (n) => typeof n.notif_metadata?.batch_id === 'string',
});
