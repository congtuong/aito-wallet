// Flat share-surface copy. Keys are dotted so `t("share.pin.heading")` looks
// up directly in the message dictionary (`MESSAGES[key]`) instead of relying
// on nested-object access. All other locales (members, auth, common) use the
// same flat-key shape, so this matches the existing convention — required
// because `Dictionary = Record<string, string>` only accepts flat keys.
export const share: Record<string, string> = {
  'share.portal.pendingApprovals': 'Pending approvals',
  "share.eyebrow": "Invitation",
  "share.heading": "Join this group",
  "share.body":
    "Create your account and join the group. Your phone number is what links your balance and history to it.",
  "share.cta": "Join this group",
  "share.legal":
    "By joining, you accept the group’s expense and transfer records.",
  "share.badmintonManagement": "Badminton Management",
  "share.title": "CourtPay",
  "share.subtitle": "Track courts, shuttles, and balances with your group.",
  "share.tenantFallback": "Badminton Group",
  // The invitation page hero + feature list (desktop left column; below the
  // card on a phone).
  "share.invite.hero":
    "The group's expenses, payments and balances live in one place. Join to see where you stand.",
  "share.invite.featuresLabel": "Inside the group",
  "share.invite.feature.expenses.title": "Expenses",
  "share.invite.feature.expenses.body":
    "Every court, shuttle and drink bill, split by share.",
  "share.invite.feature.balances.title": "Balances",
  "share.invite.feature.balances.body":
    "See who owes whom after each session.",
  "share.invite.feature.settle.title": "Settle up",
  "share.invite.feature.settle.body":
    "Pay by QR and close the debt in one tap.",
  "share.invite.footer": "CourtPay — group finance for badminton.",
  "share.welcomeBack": "You're already in",
  "share.missingLink": "This invitation link is missing",
  "share.missingLinkDesc": "Ask the person who sent it to re-share the link.",
  "share.missingLinkCta": "Back to home",
  // PIN login lives under /share/pin. Reachable from the share landing via
  // "Use PIN" so existing members (ghost or real-user) can sign in without
  // registering a new account.
  "share.openPin": "Sign in with PIN",
  // A visitor who already has an account: the PIN path needs a PIN they
  // may not have, and registering again is not an option.
  "share.openLogin": "Already have an account? Sign in",
  // A group with an invite PIN asks for it before letting anyone in.
  "share.pin.groupPinLabel": "Group invite PIN",
  "share.joined": "You are in the group",
  "share.joinFailed": "We could not add you to the group. Try again.",
  "share.ctaOpen": "Open dashboard",
  "share.or": "or",
  // Reassures the recipient that they don't need to keep the link handy —
  // the share token is mirrored to localStorage so subsequent visits to
  // this tenant's public pages (PIN login, etc.) work without re-pasting.
  "share.savedOnDevice": "Saved on this device — no need to keep the link.",
  "share.pin.eyebrow": "Sign in",
  "share.pin.heading": "Enter your phone or email and PIN",
  "share.pin.body":
    "Use the phone number or email you gave your group admin and the 6-digit PIN from them. Works for guest members and existing users alike.",
  "share.pin.phoneLabel": "Phone or email",
  "share.pin.phonePlaceholder": "Enter your phone or email",
  // Legacy per-member links (?member_id=…) still exist in old chats. The
  // identifier field is pre-filled with the member id on those links.
  "share.pin.memberIdLabel": "Member ID",
  "share.pin.memberIdPlaceholder": "Paste your member ID",
  "share.pin.legacyLinkHint":
    "This link already identifies you — just enter your PIN.",
  "share.pin.legacyHeading": "Enter your PIN",
  "share.pin.legacyBody":
    "Use the 6-digit PIN given by your group admin. Works for guest members and existing users alike.",
  "share.pin.pinLabel": "PIN",
  "share.pin.pinPlaceholder": "6-digit PIN",
  "share.pin.submit": "Sign in",
  "share.pin.submitting": "Signing in…",
  "share.pin.toast.invalidPin": "Wrong PIN. Please try again.",
  "share.pin.toast.locked": "Too many attempts. Contact your admin to reset.",
  "share.pin.toast.rateLimited": "Slow down. Try again in a minute.",
  "share.pin.toast.pinRequired":
    "This member has no PIN set. Contact your admin.",
  "share.pin.toast.archived": "This member has been archived.",
  "share.pin.toast.invalidShareToken":
    "This sign-in link is no longer valid. Ask your admin for a fresh link.",
  "share.pin.toast.limiterUnavailable":
    "Sign-in is temporarily unavailable. Please try again in a moment.",
  "share.pin.toast.networkError": "Network error. Please retry.",
  "share.pin.toast.success": "Welcome back.",
  // Shown when the sign-in leads into account creation — the member has
  // no account yet, so the next step is creating one.
  "share.pin.toast.onboarding": "Signed in. Let's set up your account.",
  "share.pin.missingToken.title": "Share link is invalid",
  "share.pin.missingToken.body":
    "Ask the person who sent it to re-share the link.",
  // Shown inline on the form when the backend returns 423 locked. Surfaces
  // a contact-admin CTA so the ghost member has a recovery path instead of
  // just a transient toast.
  "share.pin.lockedNotice.title": "Account locked",
  "share.pin.lockedNotice.body":
    "Too many wrong attempts. Reach out to them and ask them to reset your PIN.",
  "share.pin.lockedNotice.contactAdmin": "Contact your admin",

  "share.portal.nav.short.overview": "Home",
  "share.portal.nav.short.expenses": "Expenses",
  "share.portal.nav.short.payments": "Payments",
  "share.portal.nav.short.settle": "Settle",
  "share.portal.nav.short.events": "Events",
  "share.portal.nav.short.members": "Members",
  "share.portal.nav.short.notifications": "Alerts",
  "share.portal.nav.assistant": "Assistant",
  "share.portal.nav.short.assistant": "AI",
  "share.portal.subtitle.assistant": "Ask about the group, expenses, and balances.",
  "share.portal.assistantGatedTitle": "Create an account to use the assistant",
  "share.portal.assistantGatedBody":
    "The AI assistant needs a full account. Guest PIN members can create one with the same phone number and keep their history.",
  "share.portal.createAccount": "Create account",
  "share.portal.nav.overview": "Overview",
  "share.portal.nav.expenses": "Expenses",
  "share.portal.nav.payments": "Payments",
  "share.portal.nav.settle": "Settle",
  "share.portal.nav.events": "Events",
  "share.portal.nav.members": "Members",
  "share.portal.nav.notifications": "Notifications",
  "share.portal.subtitle.overview": "Your position and what needs attention.",
  "share.portal.subtitle.expenses": "Expenses you created, paid, or share in.",
  "share.portal.subtitle.payments": "What is waiting on you and what is settled.",
  "share.portal.subtitle.settle": "Net debts, QR payments, and settlement batches.",
  "share.portal.subtitle.events": "Upcoming sessions and the group calendar.",
  "share.portal.subtitle.members": "Everyone in the group.",
  "share.portal.subtitle.notifications": "Updates and requests for you.",
  "share.portal.open": "Open",
  "share.portal.incomingEvent": "Incoming event",
  "share.portal.noIncomingEvent": "No upcoming events.",
  "share.portal.viewEvent": "View event",
  "share.portal.charts.spendTitle": "Spending by category",
  "share.portal.charts.spendHelp": "Your share of expenses, grouped by category.",
  "share.portal.charts.positionTitle": "Balance breakdown",
  "share.portal.charts.positionHelp": "What you are owed vs what you owe.",
  "share.portal.charts.noSpend": "No expenses to chart yet.",
  "share.portal.title": "Member portal",
  "share.portal.signedInAs": "Signed in as {{name}}",
  "share.portal.loadFailed": "Could not load your member data.",
  "share.portal.position": "Your position",
  "share.portal.youOwe": "You owe",
  "share.portal.owedToYou": "Owed to you",
  "share.portal.settled": "You are settled up.",
  "share.portal.submitExpense": "Submit expense",
  "share.portal.submitExpenseHint": "Split a court, shuttles, or drinks",
  "share.portal.settleUp": "Settle up",
  "share.portal.settleHint": "Pay all debts to one person",
  "share.portal.changePin": "Change PIN",
  "share.portal.changePinHint": "Your sign-in PIN at the group link",
  "share.portal.myExpenses": "My expenses",
  "share.portal.noExpenses": "No expenses yet.",
  "share.portal.paidByYou": "You paid",
  "share.portal.yourShare": "Your share",
  "share.portal.pendingPayments": "Payments waiting",
  "share.portal.noPayments": "Nothing waiting on you.",
  "share.portal.payTo": "Pay {{name}}",
  "share.portal.paysYou": "{{name}} pays you",
  "share.portal.ivePaid": "I've paid",
  "share.portal.confirmReceived": "Confirm received",
  "share.portal.reject": "Reject",
  "share.portal.waitingConfirmation": "Waiting for confirmation",
  "share.portal.qr": "QR",
  "share.portal.events": "Events",
  "share.portal.votes": "{{count}} joined",
  "share.portal.noEvents": "No events yet.",
  "share.portal.youAreIn": "You're in",
  "share.portal.join": "Join",
  "share.portal.cantGo": "Can't go",
  "share.portal.undo": "Undo",
  "share.portal.changePinTitle": "Change your sign-in PIN",
  "share.portal.changePinDesc": "This is the 6-digit PIN you use with your phone or email at the group link.",
  "share.portal.signedOut": "Signed out",
  "share.portal.notifications": "Notifications",
  "share.portal.notificationChannels": "Notification channels",
  "share.portal.noNotifications": "No notifications yet.",
  "share.portal.markAllRead": "Mark all read",
  "share.portal.unreadCount": "{{count}} unread",
  "share.portal.paymentHistory": "Payment history",
  "share.portal.noPaymentHistory": "No completed payments yet.",
  "share.portal.completed": "Completed",
  "share.portal.paidOf": "Paid {{paid}} of {{total}}",
  "share.portal.expenseDetails": "Expense details",
  "share.portal.total": "Total",
  "share.portal.paidBy": "Paid by",
  "share.portal.lineItems": "Line items",
  "share.portal.splitBetween": "Split between",
  "share.portal.notes": "Notes",
  "share.portal.close": "Close",
  "share.portal.eventDetails": "Event details",
  "share.portal.manageEvent": "Manage event",
  "share.portal.description": "Description",
  "share.portal.when": "When",
  "share.portal.where": "Location",
  "share.portal.attendees": "Attendees",
  "share.portal.noAttendees": "No RSVPs yet.",
  "share.portal.going": "Going",
  "share.portal.declined": "Declined",
  "share.portal.noResponse": "No response",
  "share.portal.calendar": "Calendar",
  "share.portal.calendarHint": "Tap an event to see details and RSVP.",
  "share.portal.members": "Members",
  "share.portal.noMembers": "No members yet.",
  "share.portal.you": "you",
  "share.portal.previousPage": "Previous page",
  "share.portal.nextPage": "Next page",
  "share.portal.rsvpAccountOnly":
    "Sign in with an account to RSVP to events.",
  "share.portal.loading": "Loading…",
};
