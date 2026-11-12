import { afterAll, beforeEach, describe, expect, jest, mock, test } from "bun:test";
import { render, screen } from "@testing-library/react";

const mockGetById = jest.fn();
const mockList = jest.fn();

jest.mock("@/components/members/api/member", () => ({
  memberApi: {
    getById: mockGetById,
    list: mockList,
  },
}));

jest.mock("@/components/MemberForm", () => ({
  MemberForm: ({ initialData }: { initialData: { name: string } }) => (
    <div data-testid="member-form">{initialData.name}</div>
  ),
}));

import { MemberEditForm } from "../MemberEditForm";

describe("MemberEditForm", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test("loads a member outside the first page with members/{id}", async () => {
    // A page-1 scan would never find this member.
    mockGetById.mockResolvedValue({
      id: "member-500",
      tenant_id: "tenant-1",
      user_id: null,
      name: "Member Beyond Page One",
      balance: 0,
      remaining_debt: 0,
      credit: 0,
      role: "member",
      joined_at: "2026-01-01T00:00:00Z",
    });

    render(
      <MemberEditForm
        tenantId="tenant-1"
        memberId="member-500"
        onSaved={() => {}}
        onClose={() => {}}
      />,
    );

    expect(
      await screen.findByText("Member Beyond Page One"),
    ).toBeInTheDocument();
    expect(mockGetById).toHaveBeenCalledWith("tenant-1", "member-500");
    expect(mockList).not.toHaveBeenCalled();
  });
});

// Module mocks live for the whole test process; without this the next
// file that needs the real MemberForm/memberApi gets the stub.
afterAll(() => {
  mock.restore();
});
