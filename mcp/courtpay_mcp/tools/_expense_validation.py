"""Receipt-specific MCP preview formatting. Split values come from the backend."""

import unicodedata

from courtpay_mcp.tools._expense_detail import aggregate_shares, line_detail


def _normalize_marker_text(text: str) -> str:
    """Match receipt markers with or without Vietnamese diacritics."""
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower().replace("đ", "d")


def preview(result: dict, draft: dict, names: dict[str, str]) -> dict:
    """Format the backend's validation result; totals and shares stay backend-owned."""
    total = result["computed_total"]
    lines = result["line_items"]
    show_shares = result["valid"] and total > 0
    if draft["line_items"] and result["valid"]:
        for item, line in zip(draft["line_items"], lines, strict=True):
            item.update(line_detail(line))
    draft["total_amount"] = total
    line_shares = []
    if show_shares and draft["line_items"]:
        for line in lines:
            line_shares.append(
                {
                    **line_detail(line),
                    "shares": [
                        {"name": names[share["member_id"]], "amount": share["share_amount"]}
                        for share in line["shares"]
                    ],
                }
            )
    return {
        "ok": result["valid"],
        "missing_members": [],
        "computed_total": total,
        "errors": result["errors"],
        "warnings": [],
        "shares": aggregate_shares(lines, names, preview=True) if show_shares else [],
        "line_item_shares": line_shares,
        "normalized_draft": draft,
    }
