import { describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ t: (key: string) => key, locale: "en" }),
}));

import { PaymentLinks } from "../PaymentLinks";

const bank = {
  bankCode: "vcb",
  accountNumber: "113366668888",
  accountName: "NGUYEN VAN A",
  content: "BM0123456789ABCDEF0123456789ABCDEF",
};

describe("PaymentLinks", () => {
  it("hides everything when the creditor published no payout details", () => {
    const { container } = render(<PaymentLinks amount={100000} />);
    expect(container.firstChild).toBeNull();
  });

  it("builds the selected bank app link with the amount and memo", () => {
    render(<PaymentLinks bank={bank} amount={790000} />);

    fireEvent.change(screen.getByLabelText("transfer.payLinks.bankTitle"), {
      target: { value: "mb" },
    });

    const link = screen.getByText("transfer.payLinks.openBankApp");
    expect(link.tagName.toLowerCase()).toBe("a");
    const href = link.getAttribute("href") ?? "";
    expect(href).toContain("app=mb");
    expect(href).toContain("ba=113366668888@vcb");
    expect(href).toContain("am=790000");
    expect(href).toContain("tn=BM0123456789ABCDEF0123456789ABCDEF");
    expect(href).toContain(`url=${window.location.origin}/bank-return`);
    expect(href).not.toContain("url=http%3A%2F%2F");
    expect(screen.getByText("transfer.payLinks.autofillHint")).toBeTruthy();
  });

  it("never forwards the current page (or its tokens) to the launcher", () => {
    window.history.replaceState({}, "", "/t/abc/share?token=SECRET#frag");

    render(<PaymentLinks bank={bank} amount={100000} />);
    fireEvent.change(screen.getByLabelText("transfer.payLinks.bankTitle"), {
      target: { value: "mb" },
    });

    const href =
      screen.getByText("transfer.payLinks.openBankApp").getAttribute("href") ??
      "";
    expect(href).toContain(`url=${window.location.origin}/bank-return`);
    expect(href).not.toContain("SECRET");
    expect(href).not.toContain("#frag");

    window.history.replaceState({}, "", "/");
  });

  it("warns that a launch-only bank does not prefill the form", () => {
    render(<PaymentLinks bank={bank} amount={100000} />);

    fireEvent.change(screen.getByLabelText("transfer.payLinks.bankTitle"), {
      target: { value: "vcb" },
    });

    expect(screen.getByText("transfer.payLinks.launchOnlyHint")).toBeTruthy();
  });

  it("preselects the app the payer saved as their default", () => {
    render(
      <PaymentLinks bank={bank} amount={100000} defaultAppId="mb" />,
    );

    expect(
      (screen.getByLabelText("transfer.payLinks.bankTitle") as HTMLSelectElement)
        .value,
    ).toBe("mb");
    const href =
      screen.getByText("transfer.payLinks.openBankApp").getAttribute("href") ??
      "";
    expect(href).toContain("app=mb");
    expect(screen.getByText("transfer.payLinks.autofillHint")).toBeTruthy();
  });

  it("ignores an app id the catalogue does not know", () => {
    render(
      <PaymentLinks bank={bank} amount={100000} defaultAppId="gone-bank" />,
    );

    expect(
      (screen.getByLabelText("transfer.payLinks.bankTitle") as HTMLSelectElement)
        .value,
    ).toBe("");
    expect(screen.queryByText("transfer.payLinks.openBankApp")).toBeNull();
  });

  it("tells the caller when the payer picks an app", () => {
    const onSelected = jest.fn();
    render(
      <PaymentLinks
        bank={bank}
        amount={100000}
        onAppSelected={onSelected}
      />,
    );

    fireEvent.change(screen.getByLabelText("transfer.payLinks.bankTitle"), {
      target: { value: "mb" },
    });
    expect(onSelected).toHaveBeenCalledWith("mb");
  });

  it("renders the MoMo receive link as its own button", () => {
    render(
      <PaymentLinks
        amount={100000}
        momoLink="https://nhantien.momo.vn/0901234567"
      />,
    );

    const link = screen.getByText("transfer.payLinks.momoPay");
    expect(link.getAttribute("href")).toBe(
      "https://nhantien.momo.vn/0901234567",
    );
    expect(screen.getByText("transfer.payLinks.momoHint")).toBeTruthy();
  });
});
