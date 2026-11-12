import type { MemberResponse } from "@/components/members/types/member";
import type { CashOutLineItemCreate } from "@/components/cash-out/types/cash-out";

/**
 * Loads the tenant members for the cash-out form and, when creating a new
 * cash-out, pre-selects every member as a participant of the line items that
 * have none yet.
 */
export function loadCashOutFormMembers(params: {
  tenantId: string;
  hasInitialData: boolean;
  setMembers: (members: MemberResponse[]) => void;
  setLineItems: (
    update: (items: CashOutLineItemCreate[]) => CashOutLineItemCreate[],
  ) => void;
  setIsLoading: (isLoading: boolean) => void;
}) {
  const { tenantId, hasInitialData, setMembers, setLineItems, setIsLoading } =
    params;

  import("@/lib/api").then(({ memberApi }) => {
    memberApi
      .listAll(tenantId)
      .then((allMembers) => {
        setMembers(allMembers);
        // If creating new and no participants set, set default participants
        if (!hasInitialData) {
          const defaultParticipantIds = allMembers.map((m) => m.id);
          setLineItems((items) =>
            items.map((item) =>
              item.participant_ids.length === 0
                ? { ...item, participant_ids: defaultParticipantIds }
                : item
            )
          );
        }
      })
      .catch(console.error)
      .finally(() => setIsLoading(false));
  });
}
