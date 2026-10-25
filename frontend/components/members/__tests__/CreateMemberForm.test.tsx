import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockCreate = jest.fn();

jest.mock("@/lib/api", () => ({
  memberApi: {
    create: mockCreate,
  },
}));

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, string>) => {
      const dict: Record<string, string> = {
        "members.new.title": "Add member",
        "members.form.create": "Create",
        "members.form.name": "Name",
        "members.form.phone": "Phone",
        "members.form.phoneRequired": "A phone number is required.",
        "members.form.role": "Role",
        "members.form.namePlaceholder": "Full name",
        "members.form.phonePlaceholder": "Phone number",
        "members.form.rolePlaceholder": "Role",
        "members.role.owner": "Owner",
        "members.role.admin": "Admin",
        "members.role.member": "Member",
        "members.role.guest": "Guest",
        "members.resetPin.successTitle": "New PIN",
        "members.resetPin.successBody": "Share this PIN with {{name}}.",
        "members.resetPin.copy": "Copy",
        "members.resetPin.copied": "Copied",
        "members.resetPin.done": "Done",
        "members.memberPhone.title": "Phone number",
        "members.memberPhone.body": "Share this phone number with {{name}}.",
        "members.memberPhone.copy": "Copy phone",
      };
      let out = dict[key] ?? key;
      for (const [k, v] of Object.entries(vars ?? {})) {
        out = out.replace(`{{${k}}}`, v);
      }
      return out;
    },
    locale: "en",
  }),
}));

import { CreateMemberForm } from "../CreateMemberForm";

describe("CreateMemberForm", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("surfaces the PIN a ghost member was created with", async () => {
    // A member created without an account authenticates with a PIN.
    // The backend returns it exactly once, so the form must show it.
    mockCreate.mockResolvedValue({
      id: "m1",
      name: "New Ghost",
      pin: "123456",
    });

    const onCreated = jest.fn();
    render(
      <CreateMemberForm
        tenantId="t1"
        onCreated={onCreated}
        onClose={() => {}}
      />,
    );

    fireEvent.change(screen.getByPlaceholderText("Full name"), {
      target: { value: "New Ghost" },
    });
    fireEvent.change(screen.getByPlaceholderText("Phone number"), {
      target: { value: "0900000000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() => {
      expect(screen.getByTestId("pin-reveal-dialog")).toBeInTheDocument();
    });
    expect(screen.getByTestId("new-pin")).toHaveTextContent("123456");
    // The list refresh waits until the admin has seen the PIN.
    expect(onCreated).not.toHaveBeenCalled();
  });

  it("surfaces the phone alongside the PIN", async () => {
    // The phone is the identifier the member types on the PIN page — the
    // admin needs it in the same breath as the PIN.
    mockCreate.mockResolvedValue({
      id: "m1",
      name: "New Ghost",
      pin: "123456",
      phone: "0900000000",
    });

    const onCreated = jest.fn();
    render(
      <CreateMemberForm
        tenantId="t1"
        onCreated={onCreated}
        onClose={() => {}}
      />,
    );

    fireEvent.change(screen.getByPlaceholderText("Full name"), {
      target: { value: "New Ghost" },
    });
    fireEvent.change(screen.getByPlaceholderText("Phone number"), {
      target: { value: "0900000000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() => {
      expect(screen.getByTestId("pin-reveal-dialog")).toBeInTheDocument();
    });
    expect(screen.getByTestId("new-pin")).toHaveTextContent("123456");
    expect(screen.getByTestId("new-member-phone")).toHaveTextContent(
      "0900000000",
    );
    expect(onCreated).not.toHaveBeenCalled();
  });

  it("refreshes the list straight away when there is no PIN", async () => {
    // A member linked to an account has no PIN — nothing to reveal.
    mockCreate.mockResolvedValue({
      id: "m1",
      name: "Linked",
      pin: null,
      phone: "0900000000",
    });

    const onCreated = jest.fn();
    render(
      <CreateMemberForm
        tenantId="t1"
        onCreated={onCreated}
        onClose={() => {}}
      />,
    );

    fireEvent.change(screen.getByPlaceholderText("Full name"), {
      target: { value: "Linked" },
    });
    fireEvent.change(screen.getByPlaceholderText("Phone number"), {
      target: { value: "0900000000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() => {
      expect(onCreated).toHaveBeenCalled();
    });
    expect(screen.queryByTestId("pin-reveal-dialog")).not.toBeInTheDocument();
  });
});
