import { describe, it, expect } from "bun:test";
import { render, screen, fireEvent, within } from "@testing-library/react";

import { MemberDetailTabs } from "../MemberDetailTabs";
import type { ViewerIdentity } from "../parts/member-overview";
import type {
    ActivityLogResponse,
    MemberResponse,
    TransferResponse,
    EventListResponse,
    DebtPair,
} from "@/lib/types";

const member: MemberResponse = {
    id: "m-1",
    tenant_id: "t-1",
    user_id: "user-1",
    name: "Alice",
    phone: "0900000000",
    email: "alice@example.com",
    balance: 0,
    remaining_debt: 50_000,
    credit: 0,
    role: "member",
    joined_at: "2026-01-01T00:00:00Z",
};

/** A caller unrelated to both sides, so the payment-request action stays off. */
const OUTSIDER = { id: "viewer-outsider", role: "member" };

function pair(overrides: Partial<DebtPair> = {}): DebtPair {
    return {
        to_member_id: "m-3",
        to_member_name: "Bob",
        total_amount: 50_000,
        paid_amount: 20_000,
        remaining_amount: 30_000,
        transfer_count: 1,
        transfers: [
            {
                id: "tr-1",
                amount: 50_000,
                paid_amount: 20_000,
                remaining_amount: 30_000,
                description: "Phần chia khoản chi",
                status: "partially_paid",
                created_at: "2026-11-01T12:00:00Z",
                cash_out_id: "co-1",
                cash_out_title: "Sân tháng 11",
            },
        ],
        ...overrides,
    };
}

function renderTabs(overrides: {
    activity?: ActivityLogResponse[];
    transfers?: TransferResponse[];
    events?: EventListResponse[];
    owed?: DebtPair[];
    owedBy?: DebtPair[];
    defaultTab?: "overview" | "profile" | "activity" | "events";
    viewer?: ViewerIdentity | null;
} = {}) {
    return render(
        <MemberDetailTabs
            tenantId="t-1"
            member={member}
            activity={overrides.activity ?? []}
            transfers={overrides.transfers ?? []}
            events={overrides.events ?? []}
            owed={overrides.owed ?? []}
            owedBy={overrides.owedBy ?? []}
            defaultTab={overrides.defaultTab}
            viewer={
                overrides.viewer === undefined
                    ? OUTSIDER
                    : overrides.viewer
            }
        />,
    );
}

describe("MemberDetailTabs", () => {
    it("renders the overview dashboard as the default tab", () => {
        renderTabs();

        expect(screen.getByRole("tab", { name: /overview/i })).toBeInTheDocument();
        expect(screen.getByRole("tab", { name: /profile/i })).toBeInTheDocument();
        expect(screen.getByRole("tab", { name: /activity/i })).toBeInTheDocument();
        expect(screen.getByRole("tab", { name: /events/i })).toBeInTheDocument();
        expect(screen.getByTestId("member-overview")).toBeInTheDocument();
        expect(screen.getByTestId("member-detail-kpis")).toBeInTheDocument();
    });

    it("lists unfinished transfers grouped by counterparty", () => {
        renderTabs({ owed: [pair()] });

        const list = within(screen.getByTestId("member-open-transfers"));
        expect(screen.getByTestId("member-open-transfers")).toBeInTheDocument();
        expect(list.getByText("Bob")).toBeInTheDocument();
        // The individual transfer is shown under its counterparty, so an
        // admin can see which line is still open — the old sheet only had
        // the tenant-wide feed's first page and usually showed nothing.
        expect(list.getByText("Sân tháng 11")).toBeInTheDocument();
        expect(list.getByText("Phần chia khoản chi")).toBeInTheDocument();
        expect(list.getByText(/partially paid/i)).toBeInTheDocument();
    });

    it("links each transfer to its expense and shows what was paid", () => {
        renderTabs({ owed: [pair()] });

        const link = screen.getByRole("link", { name: /Sân tháng 11/ });
        expect(link).toHaveAttribute("href", "/t/t-1/finance?cashOut=co-1");

        // Partial payment is visible as the remaining amount plus a progress
        // bar derived from paid_amount / amount (20k of 50k = 40%). Inside
        // the list the amount appears twice: group total and transfer row.
        const list = within(screen.getByTestId("member-open-transfers"));
        expect(list.getAllByText(/-30\.000/).length).toBe(2);
        expect(screen.getByRole("progressbar")).toHaveAttribute(
            "aria-valuenow",
            "40",
        );
    });

    it("keeps a creditor's received payment behind Show more", () => {
        const newer = Array.from({ length: 6 }, (_, index) => ({
            id: `paid-${index}`,
            tenant_id: "t-1",
            cash_out_id: `co-${index}`,
            cash_out_title: `Khoản chi ${index}`,
            from_member_id: "m-1",
            to_member_id: "m-9",
            to_member_name: "Người khác",
            amount: 10_000,
            paid_amount: 10_000,
            remaining_amount: 0,
            created_by: "m-1",
            status: "completed",
            settlement_method: "manual",
            created_at: `2026-06-0${index + 1}T12:00:00Z`,
            completed_at: `2026-06-0${index + 1}T12:00:00Z`,
        }));
        const received = {
            id: "bob-paid-alice",
            tenant_id: "t-1",
            cash_out_id: "co-bob",
            cash_out_title: "Sân tháng 4",
            from_member_id: "m-2",
            to_member_id: "m-1",
            from_member_name: "Bob",
            amount: 90_000,
            paid_amount: 90_000,
            remaining_amount: 0,
            created_by: "m-2",
            status: "completed",
            settlement_method: "manual",
            created_at: "2026-05-01T12:00:00Z",
            completed_at: "2026-05-01T12:00:00Z",
        };

        renderTabs({ transfers: [...newer, received] });

        // Seven settlements, five shown: Bob's receipt waits behind the toggle.
        expect(screen.queryByText("Sân tháng 4")).not.toBeInTheDocument();
        fireEvent.click(screen.getByTestId("member-settled-toggle"));

        const link = screen.getByRole("link", { name: /Sân tháng 4/ });
        expect(link).toHaveAttribute("href", "/t/t-1/finance?cashOut=co-bob");
        // Direction is the receipt side; the mock translator returns the key.
        expect(screen.getByText(/receivedFrom/)).toBeInTheDocument();
    });

    it("splits the payable balance by counterparty in the share chart", () => {
        renderTabs({
            owed: [
                pair({ to_member_name: "Bob", remaining_amount: 330_000 }),
                pair({
                    to_member_id: "m-5",
                    to_member_name: "Chi",
                    total_amount: 90_000,
                    paid_amount: 0,
                    remaining_amount: 90_000,
                }),
            ],
            owedBy: [
                pair({
                    to_member_id: "m-4",
                    to_member_name: "Dũng",
                    total_amount: 300_000,
                    paid_amount: 0,
                    remaining_amount: 300_000,
                }),
            ],
        });

        const share = within(screen.getByTestId("member-debt-share"));
        // The ring describes what they still pay; the receivable is a KPI,
        // not a slice of this total.
        expect(share.getByText("Bob")).toBeInTheDocument();
        expect(share.getByText("Chi")).toBeInTheDocument();
        expect(share.queryByText("Dũng")).not.toBeInTheDocument();
        expect(share.getAllByText("-330.000 ₫").length).toBeGreaterThan(0);
        expect(share.getByText("79%")).toBeInTheDocument();
        expect(share.getByText("21%")).toBeInTheDocument();
    });

    it("shows both directions of open debt", () => {
        renderTabs({
            owed: [pair({ to_member_id: "m-3", to_member_name: "Bob" })],
            owedBy: [
                pair({
                    to_member_id: "m-4",
                    to_member_name: "Carol",
                    remaining_amount: 90_000,
                }),
            ],
        });

        const list = within(screen.getByTestId("member-open-transfers"));
        expect(list.getByText("Bob")).toBeInTheDocument();
        expect(list.getByText("Carol")).toBeInTheDocument();
    });

    it("collapses a counterparty's transfers on click", () => {
        renderTabs({ owed: [pair()] });

        expect(screen.getByText("Sân tháng 11")).toBeInTheDocument();
        fireEvent.click(screen.getByRole("button", { name: /Bob/ }));
        expect(screen.queryByText("Sân tháng 11")).not.toBeInTheDocument();
    });

    it("profile tab shows name, phone, email and role", () => {
        renderTabs({ defaultTab: "profile" });

        expect(screen.getByTestId("detail-profile")).toBeInTheDocument();
        expect(screen.getAllByText("Alice").length).toBeGreaterThan(0);
        expect(screen.getByText("0900000000")).toBeInTheDocument();
        expect(screen.getByText("alice@example.com")).toBeInTheDocument();
    });

    it("events tab renders the events card", () => {
        renderTabs({ defaultTab: "events" });
        expect(screen.getByTestId("detail-events")).toBeInTheDocument();
    });

    it("offers the payment email to the debt's creditor only", () => {
        const { unmount } = renderTabs({
            owed: [pair()],
            viewer: { id: "m-3", role: "member" },
        });

        // `pair()` is money the displayed member owes Bob (`m-3`), so Bob is
        // the creditor and may ask for the payment.
        expect(
            within(screen.getByTestId("member-open-transfers")).getByTestId(
                "request-payment-action",
            ),
        ).toBeInTheDocument();
        unmount();
    });

    it("hides the payment email from the debtor and unrelated viewers", () => {
        const asDebtor = { id: member.id, role: "member" };
        const first = renderTabs({ owed: [pair()], viewer: asDebtor });
        expect(screen.queryByTestId("request-payment-action")).toBeNull();
        first.unmount();

        renderTabs({ owed: [pair()], viewer: { id: "admin-x", role: "admin" } });
        // Staff may act for the creditor.
        expect(
            screen.getByTestId("request-payment-action"),
        ).toBeInTheDocument();
    });
});
