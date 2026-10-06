// /t/[tenantId]/telegram-link — post-registration page that nudges the
// new member to connect Telegram before reaching the dashboard. Wraps
// the existing LinkTelegramStep component; the page itself only owns
// the eyebrow/heading/body chrome and the skip/done navigation.
import { Dictionary } from "../../types";

export const telegramLink: Dictionary = {
  "telegramLink.eyebrow": "One last step",
  "telegramLink.heading": "Link your Telegram",
  "telegramLink.body":
    "Connect your Telegram to record payments, get event reminders, and chat with your group. You can do this later from Settings.",
  "telegramLink.done": "Open dashboard",
};
