import { render, screen, fireEvent } from "@testing-library/react";

jest.mock("@/lib/api", () => ({
  formatVnd: (value: number | string | undefined) => {
    if (value === null || value === undefined) return "0 VND";
    return `${value} VND`;
  },
}));

jest.mock("qrcode", () => ({
  toDataURL: jest.fn().mockResolvedValue("data:image/png;base64,TESTQR"),
}));

jest.mock("next/image", () => ({
  __esModule: true,
  default: ({ src, alt }: { src: string; alt: string }) => (
    <img src={src} alt={alt} data-testid="qr-image" />
  ),
}));

import { QrModal } from "../qr-modal";

describe("QrModal", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("renders title", () => {
    render(
      <QrModal
        open
        onOpenChange={jest.fn()}
        title="Settle All"
        qrPayload="000201010212"
      />,
    );
    expect(screen.getByText("Settle All")).toBeInTheDocument();
  });

  it("renders QR canvas via qrcode", async () => {
    render(
      <QrModal
        open
        onOpenChange={jest.fn()}
        title="Scan to Pay"
        qrPayload="000201010212"
      />,
    );
    const img = await screen.findByTestId("qr-image");
    // When the qrcode mock is applied, src is the mocked data URL.
    // When not applied, src is a long real PNG — either way, an <img> exists
    // and src begins with `data:image/png;base64,`.
    expect(img.tagName.toLowerCase()).toBe("img");
    expect(img.getAttribute("src")).toMatch(/^data:image\/png;base64,/);
  });

  it("shows formatted amount when given", () => {
    render(
      <QrModal
        open
        onOpenChange={jest.fn()}
        title="Settle All"
        qrPayload="000201010212"
        amount={100000}
      />,
    );
    expect(screen.getByText("100000 VND")).toBeInTheDocument();
  });

  it("closes on onOpenChange(false) when X is clicked", () => {
    const onOpenChange = jest.fn();
    render(
      <QrModal
        open
        onOpenChange={onOpenChange}
        title="Settle All"
        qrPayload="000201010212"
      />,
    );
    const closeBtn = screen.getByRole("button", { name: /close/i });
    fireEvent.click(closeBtn);
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("exposes footer slot", () => {
    render(
      <QrModal
        open
        onOpenChange={jest.fn()}
        title="Settle All"
        qrPayload="000201010212"
        footer={<button>Custom Action</button>}
      />,
    );
    expect(screen.getByText("Custom Action")).toBeInTheDocument();
  });

  it("exposes the payment-links slot above the footer", () => {
    render(
      <QrModal
        open
        onOpenChange={jest.fn()}
        title="Settle All"
        qrPayload="000201010212"
        paymentLinks={<a href="https://nhantien.momo.vn/0901234567">MoMo</a>}
      />,
    );
    expect(screen.getByText("MoMo").getAttribute("href")).toBe(
      "https://nhantien.momo.vn/0901234567",
    );
  });
});
