import { Dictionary } from "../../types";

export const dashboard: Dictionary = {
  'dashboard.welcome': 'Welcome back to {{group}}!',
  'dashboard.titleFallback': 'Group Dashboard',
  'dashboard.greeting': 'Hi {{name}}',
  'dashboard.heroSubtitle': "Here’s your financial snapshot.",
  'dashboard.shareGroup': 'Share Group',
  'dashboard.shareCopied': 'Copied group share link!',
  'dashboard.shareMissing': 'No share token available for this group.',
  'dashboard.shareFailed': 'Could not copy share link. Try again.',
  'dashboard.actions.splitExpense': 'Split Expense',
  'dashboard.actions.instantRecording': 'Instant recording',
  'dashboard.actions.recordTopup': 'Record Top-up',
  'dashboard.actions.paymentReceived': 'Payment received',
  'dashboard.actions.addMember': 'Add Member',
  'dashboard.actions.newMember': 'Invite to the group',
  'dashboard.actions.settings': 'Settings',
  'dashboard.actions.manageGroup': 'Manage group',
  'dashboard.actions.sendP2P': 'Send P2P',
  'dashboard.actions.directTransfer': 'Direct transfer',
  'dashboard.actions.createEvent': 'Create Event',
  'dashboard.actions.collectRsvps': 'Plan + collect RSVPs',

  // My Position
  'dashboard.myPosition.title': 'Your Position',
  'dashboard.myPosition.youOwe': 'You owe',
  'dashboard.myPosition.youAreOwed': 'You are owed',
  'dashboard.myPosition.allSettled': 'You are all settled up.',
  'dashboard.myPosition.settleCta': 'Settle up',
  'dashboard.myPosition.toReceive': '{{amount}} to receive',
  'dashboard.myPosition.toPay': '{{amount}} to pay',
  'dashboard.myPosition.tooltip': 'Net of all open cash-outs, payments, and transfers assigned to you.',

  // This Month
  'dashboard.month.inflow': 'This Month In',
  'dashboard.month.outflow': 'This Month Out',
  'dashboard.month.net': 'Net Flow',
  'dashboard.month.members': 'Members',
  'dashboard.month.helperInflow': 'Total payments + credits',
  'dashboard.month.helperOutflow': 'Total cash-outs',
  'dashboard.month.helperNet': 'Inflow minus outflow',
  'dashboard.month.helperMembers': 'Active members',

  // Action Queue
  'dashboard.queue.title': 'For You',
  'dashboard.queue.empty': 'Nothing needs your attention right now.',
  'dashboard.queue.pendingSettlement': '{{count}} pending settlement',
  'dashboard.queue.pendingSettlement_other': '{{count}} pending settlements',
  'dashboard.queue.pendingTransfers': '{{count}} transfer awaiting your confirmation',
  'dashboard.queue.pendingTransfers_other': '{{count}} transfers awaiting your confirmation',
  'dashboard.queue.upcomingRecurring': '{{count}} recurring due',
  'dashboard.queue.settleCta': 'Review',
  'dashboard.queue.viewCta': 'View',

  // Recent Activity
  'dashboard.recent.title': 'Recent Activity',
  'dashboard.recent.seeAll': 'See All',
  'dashboard.recent.empty': 'No recent activity.',

  // Charts
  'dashboard.charts.debtByMember': 'Outstanding Debt by Member',
  'dashboard.charts.debtByMemberHelp': 'Who owes the most right now',
  'dashboard.charts.noDebt': 'No outstanding debt — everyone is settled.',
  'dashboard.charts.debtDaily': 'Daily Debt Movement',
  'dashboard.charts.debtDailyHelp': 'Last {{days}} days',
  'dashboard.charts.owed': 'Owed',
  'dashboard.charts.settled': 'Settled',
  'dashboard.charts.noActivity': 'No activity in the last 30 days.',
};
