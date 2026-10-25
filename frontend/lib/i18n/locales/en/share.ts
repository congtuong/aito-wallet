// Flat share-surface copy. Keys are dotted so `t("share.pin.heading")` looks
// up directly in the message dictionary (`MESSAGES[key]`) instead of relying
// on nested-object access. All other locales (members, auth, common) use the
// same flat-key shape, so this matches the existing convention — required
// because `Dictionary = Record<string, string>` only accepts flat keys.
export const share: Record<string, string> = {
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
  // Reassures the recipient that they don't need to keep the link handy —
  // the share token is mirrored to localStorage so subsequent visits to
  // this tenant's public pages (PIN login, etc.) work without re-pasting.
  "share.savedOnDevice": "Saved on this device — no need to keep the link.",
  "share.pin.eyebrow": "Sign in",
  "share.pin.heading": "Enter your phone number and PIN",
  "share.pin.body":
    "Use the phone number you gave your group admin and the 6-digit PIN from them. Works for guest members and existing users alike.",
  "share.pin.phoneLabel": "Phone number",
  "share.pin.phonePlaceholder": "Enter your phone number",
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
};
