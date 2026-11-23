// The finance page owns the expense detail sheet and opens it from the
// `cashOut` query param (app/(app)/t/[tenantId]/finance/page.tsx). Linking
// there is the whole integration: the member sheet must not grow a second
// expense viewer.

/** URL that opens one expense's detail sheet on the finance page. */
export function cashOutHref(tenantId: string, cashOutId: string): string {
  return `/t/${tenantId}/finance?cashOut=${encodeURIComponent(cashOutId)}`;
}
