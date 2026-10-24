<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Cash Outs Service

## Purpose
Manages the cash out (shared expense) lifecycle: creation, closing, cancellation, and deletion. Uses the Strategy pattern via the `SplitStrategy` protocol to support three split calculation methods: equal, custom, and percentage. Also manages cash out notes via a dedicated sub-service. When a cash out is closed, participant shares are calculated, balances are updated, and activity is logged.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `CashOutService` — create, close, cancel, edit, delete cash outs. On close: selects split strategy, calculates shares, creates `CashOutParticipant` records, updates member balances via `members/balance.py` |
| `protocols.py` | `SplitStrategy` protocol — `calculate(total_amount: int, participant_ids: list[str], config: dict | None) -> dict[str, int]`. Returns `{participant_id: share_amount}` |
| `equal_split.py` | `EqualSplit` — divides total equally, distributes remainder 1 VND to first N participants |
| `custom_split.py` | `CustomSplit` — uses config `amounts` dict mapping participant_id to exact amount. Validates sum equals total |
| `percentage_split.py` | `PercentageSplit` — uses config `percentages` dict mapping participant_id to percentage. Validates sum is 100. Adjusts rounding errors to first participant |
| `split_normalization.py` | `normalize_split_type(split_type, strategies)` / `normalize_split_values(raw_values)` — the split-payload rules shared with the recurring service (one-off cash outs and recurring templates read the same payload) |
| `notes_service.py` | `CashOutNotesService` — CRUD for cash out notes (create, list by cash_out_id, delete) |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `CashOutService`. `courtpay/routers/cash_outs.py` re-exports it as a shim |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- **Split strategy selection**: The service selects strategy based on `split_type` field: `"equal"` -> `EqualSplit()`, `"custom"` -> `CustomSplit()`, `"percentage"` -> `PercentageSplit()`.
- **Closing flow**: Validate cash out is open -> calculate shares -> create CashOutParticipant records -> update balances -> log activity -> set status to "closed".
- **VND precision**: Remainder handling in EqualSplit distributes 1 VND to each of the first participants. PercentageSplit adjusts rounding to the first participant.
- `notes_service.py` is a separate service class but lives in this domain because notes belong to cash outs.

### Testing Requirements
- Test each split strategy independently: equal (with/without remainder), custom (valid/invalid sums), percentage (valid/invalid percentages, rounding).
- Test cash out lifecycle: create -> close -> verify shares, create -> cancel, edit before close.
- See `tests/test_cash_outs.py`, `tests/test_split_strategies.py`, `tests/test_cash_out_notes.py`.

### Common Patterns
- **Strategy instantiation**: `strategy = {"equal": EqualSplit, "custom": CustomSplit, "percentage": PercentageSplit}[split_type]()`
- **Share calculation**: `shares = strategy.calculate(total_amount, participant_ids, config)` — returns `dict[str, int]`.
- **Balance update after close**: Import and call `recalculate(session, member_id)` for each participant.

## Dependencies

### Internal
- `../../models/cash_out.py` — `CashOut`, `CashOutParticipant` models
- `../../models/cash_out_note.py` — `CashOutNote` model (for notes_service)
- `../members/balance.py` — `recalculate()` for balance updates after closing
- `../../shared/repository.py` — `SQLAlchemyRepository`
- `../../shared/activity.py` — `log_activity()`

### External
- sqlalchemy (AsyncSession)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
