import { redirect } from "next/navigation";

// Events have been consolidated into the unified /calendar page (Google
// Calendar-style month grid + day panel + modal CRUD). Keep this route as a
// bookmark-friendly redirect for any inbound links.
export default async function EventsRedirectPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = await params;
  redirect(`/t/${tenantId}/calendar`);
}
