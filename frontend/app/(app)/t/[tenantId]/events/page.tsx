import { redirect } from "next/navigation";

// Events have been consolidated into the unified /calendar page (Google
// Calendar-style month grid + day panel + modal CRUD). Keep this route as a
// bookmark-friendly redirect for any inbound links.
export default function EventsRedirectPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  // Server component — params is a plain object on the server side in this
  // Next version, but we still respect the Promise contract for type-safety.
  void params;
  redirect(`/calendar`);
}
