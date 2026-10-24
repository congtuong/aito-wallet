import uuid
from dataclasses import dataclass


@dataclass
class NetDebtPair:
    """Represents a pairwise net debt between two members.

    net_amount is always positive, indicating the from_member owes
    the to_member this amount.
    """

    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    from_member_name: str
    to_member_name: str
    net_amount: int
