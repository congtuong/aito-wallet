import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import verify_password
from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.schemas.member import (
    MemberCreate,
    MemberCreateResponse,
    MemberMeResponse,
    MemberMergeRequest,
    MemberResolveResponse,
    MemberResponse,
    MemberUpdate,
    ResetPinResponse,
    SetPinRequest,
)
from courtpay.schemas.pagination import PaginatedResponse, PaginationParams
from courtpay.services.auth.pin_code import PinCodeService
from courtpay.services.auth.pin_reset import (
    InvalidPinError,
    LinkedAccountPinError,
    MemberNotFoundError,
    PinResetService,
)
from courtpay.services.members.balance import credit as member_credit
from courtpay.services.members.balance import incoming_credit, remaining_debt
from courtpay.services.members.service import AmbiguousMemberError, MemberService
from courtpay.shared.dependencies import get_admin_member, get_tenant_member

router = APIRouter(prefix="/api/tenants/{tenant_id}/members", tags=["members"])


@router.get("", response_model=PaginatedResponse[MemberResponse])
async def list_members(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    q: Annotated[str | None, Query(description="Fuzzy match on name or phone")] = None,
    role: Annotated[str | None, Query(description="Exact match on member role")] = None,
    archived: Annotated[
        bool | None,
        Query(description="Include archived members. Default false (active only)."),
    ] = None,
):
    """List members of a tenant with their balances.

    Supports fuzzy search on name/phone, plus role and archived filters.
    Archived members are excluded by default.
    """
    service = MemberService(db)
    items, total = await service.list(
        tenant_id,
        page=params.page,
        page_size=params.page_size,
        q=q,
        role=role,
        archived=archived,
    )
    responses = []
    for member in items:
        resp = MemberResponse.model_validate(member)
        resp.remaining_debt = await remaining_debt(db, member.id)
        resp.credit = await member_credit(db, member.id)
        resp.incoming_credit = await incoming_credit(db, member.id)
        # member_credit() recalculates and writes the canonical signed balance;
        # the response snapshot was taken before that recalculation.
        resp.balance = member.balance
        responses.append(resp)
    return PaginatedResponse.create(
        items=responses,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/resolve", response_model=MemberResolveResponse)
async def resolve_member(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    name: str = Query(
        description="Exact member name, or a member id",
        min_length=1,
    ),
):
    """Resolve one member from an exact name (or a member id).

    Exists so a caller that only knows a member by name can get the id
    without guessing. Archived members are excluded — they are no longer
    participants. Two members sharing a name is reported as ambiguous
    (409) instead of silently picking one.
    """
    service = MemberService(db)
    try:
        member = await service.resolve(tenant_id, name)
    except AmbiguousMemberError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return MemberResolveResponse(id=member.id, name=member.name, role=member.role)


@router.post(
    "", response_model=MemberCreateResponse, status_code=status.HTTP_201_CREATED
)
async def add_member(
    tenant_id: uuid.UUID,
    data: MemberCreate,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Create a member in this tenant. Admin only.

    The new member is a *ghost*: it has no account and authenticates with a
    6-digit PIN. The plaintext PIN is returned once in the response so the
    admin can hand it over out of band — without it the member could not
    log in at all. An account is linked only when that person proves the
    same phone/email by registering.
    """
    service = MemberService(db)
    try:
        member = await service.create(
            tenant_id=tenant_id,
            name=data.name,
            phone=data.phone,
            email=data.email,
            role=data.role,
            actor_member_id=admin_member.id,
            actor_role=admin_member.role,
        )
    except ValueError as exc:
        detail = str(exc)
        code = (
            status.HTTP_403_FORBIDDEN
            if "only an owner" in detail.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=detail)

    resp = MemberCreateResponse.model_validate(member)
    pin_service = PinResetService(db)
    try:
        plaintext_pin = await pin_service.reset(
            tenant_id=tenant_id,
            member_id=member.id,
            actor_member_id=admin_member.id,
            actor_user_id=admin_member.user_id,
        )
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    # The PIN reset wrote the hash onto the row — re-read it so the
    # response does not claim the member has no PIN. The plaintext
    # lives only here; it is not on the row.
    await db.refresh(member)
    resp = MemberCreateResponse.model_validate(member)
    resp.pin = plaintext_pin
    return resp


@router.post("/{member_id}/merge", response_model=MemberResponse)
async def merge_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: MemberMergeRequest,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Merge this member (source) into ``target_member_id``. Admin only.

    Moves the source's expenses, transfers, line shares, event votes,
    notes, notifications, settlement batches, and chat sessions to the
    target, then archives the source. Used to repair a ghost row that the
    automatic phone match did not pick up.
    """
    service = MemberService(db)
    try:
        target = await service.merge(
            tenant_id=tenant_id,
            source_id=member_id,
            target_id=data.target_member_id,
            actor_id=admin_member.id,
            actor_role=admin_member.role,
        )
    except ValueError as exc:
        detail = str(exc)
        lowered = detail.lower()
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in lowered
            else status.HTTP_403_FORBIDDEN
            if "only an owner" in lowered
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=detail)

    resp = MemberResponse.model_validate(target)
    resp.remaining_debt = await remaining_debt(db, target.id)
    resp.credit = await member_credit(db, target.id)
    resp.incoming_credit = await incoming_credit(db, target.id)
    resp.balance = target.balance
    return resp


@router.get("/me", response_model=MemberMeResponse)
async def get_my_membership(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
):
    """The caller's own membership: id, role, and contact fields.

    The app shell uses `role` to route staff to the management UI and
    members/ghosts to the share-page portal.
    """
    return MemberMeResponse.model_validate(current_member)


@router.get("/{member_id}", response_model=MemberResponse)
async def get_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Fetch a single member by id. Self or admin only — non-admin members
    can only fetch their own row."""
    member = await db.get(TenantMember, member_id)
    if member is None or member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    if current_member.id != member.id and current_member.role not in (
        "admin",
        "owner",
        "tenant_admin",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or self required to view a member",
        )

    resp = MemberResponse.model_validate(member)
    if not resp.email and member.user_id:
        account_email = (
            await db.execute(select(User.email).where(User.id == member.user_id))
        ).scalar_one_or_none()
        resp.email = account_email
    resp.remaining_debt = await remaining_debt(db, member.id)
    resp.credit = await member_credit(db, member.id)
    resp.incoming_credit = await incoming_credit(db, member.id)
    resp.balance = member.balance
    return resp


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: MemberUpdate,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Update a member's details. Use ``PUT /api/tenants/{id}/pin`` for
    the tenant-level invite PIN instead.
    """
    service = MemberService(db)

    # Build update dict from non-None values
    update_data = data.model_dump(exclude_unset=True)

    try:
        member = await service.update(
            tenant_id, member_id, actor_role=current_member.role, **update_data
        )
    except ValueError as exc:
        detail = str(exc)
        lowered = detail.lower()
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in lowered
            else status.HTTP_403_FORBIDDEN
            if "only an owner" in lowered or "at least one owner" in lowered
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=detail)

    return MemberResponse.model_validate(member)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Remove a member from a tenant (soft-delete / archive)."""
    service = MemberService(db)
    try:
        await service.remove(
            tenant_id,
            member_id,
            actor_id=current_member.id,
            reason="user_requested",
            actor_role=current_member.role,
        )
    except ValueError as exc:
        detail = str(exc)
        lowered = detail.lower()
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in lowered
            else status.HTTP_403_FORBIDDEN
        )
        raise HTTPException(status_code=code, detail=detail)


def _pin_matches(pin_hash: str | None, candidate: str | None) -> bool:
    """True when *candidate* is the member's current PIN.

    A malformed hash or a non-string candidate is a mismatch, never an
    exception — a wrong PIN must not read as a server error.
    """
    if not pin_hash or not candidate:
        return False
    try:
        return verify_password(candidate, pin_hash)
    except (ValueError, TypeError):
        return False


@router.post("/me/pin/code", status_code=status.HTTP_202_ACCEPTED)
async def send_my_pin_code(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Email the code that confirms a PIN change.

    A PIN is six digits, and it unlocks the group's shared link — so a
    member with an account confirms a PIN change with a code sent to
    that account's email. This endpoint issues that code.

    A member with no account has no email to confirm with; the caller
    learns that from the member row and never asks.
    """
    if current_member.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="no_account_to_confirm_with",
        )
    user = await db.get(User, current_member.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="no_account_to_confirm_with",
        )

    from courtpay.middleware.register_rate_limit import check_resend_code

    if not check_resend_code(user.email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
        )

    service = PinCodeService(db)
    await service.send(user, name=current_member.name or user.name or "")
    return {"email_sent": True}


@router.post("/me/pin")
async def set_my_pin(
    tenant_id: uuid.UUID,
    data: SetPinRequest,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Set, initialize or change **your own** sign-in PIN.

    The PIN is what you type at the group's shared link, together with
    your phone number. Setting it for the first time gives you a way in
    without an account; setting it again replaces the old one.

    Two proofs, because a PIN is a weak secret:

    - the **current PIN**, when you already have one. Changing a
      credential requires knowing the old one — without it, whoever
      holds your session could quietly take the PIN over.
    - a **code emailed to your account**, when you have an account. Six
      digits are guessable; an emailed code is not. A member with no
      account has no email to confirm with and relies on the current
      PIN alone.
    """
    if current_member.pin_hash:
        if not data.current_pin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="current_pin_required",
            )
        if not _pin_matches(current_member.pin_hash, data.current_pin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="invalid_current_pin",
            )

    # An account holder confirms by email. The code is requested
    # separately (POST /members/me/pin/code) and consumed here.
    code_service = PinCodeService(db)
    if current_member.user_id is not None:
        user = await db.get(User, current_member.user_id)
        if user is not None:
            if not data.email_code:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="email_code_required",
                )
            if not await code_service.verify(user, data.email_code):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="invalid_email_code",
                )
            await code_service.consume(user)

    service = PinResetService(db)
    try:
        await service.set_pin(
            tenant_id=tenant_id,
            member_id=current_member.id,
            pin=data.pin,
            actor_member_id=current_member.id,
            actor_user_id=current_member.user_id,
            allow_linked_account=True,
        )
    except InvalidPinError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    return {"ok": True}


@router.post("/{member_id}/set-pin")
async def set_member_pin(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: SetPinRequest,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Set a chosen PIN for *member_id*. Admin-only.

    The admin picks the six digits — for a member who asks for a
    specific one. ``POST /{member_id}/reset-pin`` issues a random one
    instead.
    """
    service = PinResetService(db)
    try:
        await service.set_pin(
            tenant_id=tenant_id,
            member_id=member_id,
            pin=data.pin,
            actor_member_id=admin_member.id,
            actor_user_id=admin_member.user_id,
        )
    except InvalidPinError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    except LinkedAccountPinError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    return {"ok": True}


@router.post(
    "/{member_id}/reset-pin",
    response_model=ResetPinResponse,
)
async def reset_member_pin(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Generate a fresh PIN for *member_id*. Admin-only.

    The plaintext PIN is returned in the response body so the admin can
    share it out-of-band. ``auth_version`` is bumped so any outstanding
    ghost JWT for the member is rejected on the next request.
    """
    service = PinResetService(db)
    try:
        new_pin = await service.reset(
            tenant_id=tenant_id,
            member_id=member_id,
            # ``actor_member_id`` is the activity-log FK target — must be
            # a tenant_members.id. ``actor_user_id`` records who triggered
            # it (nullable; ghost admins have no linked User).
            actor_member_id=admin_member.id,
            actor_user_id=admin_member.user_id,
        )
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    except LinkedAccountPinError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return ResetPinResponse(member_id=member_id, pin=new_pin)
