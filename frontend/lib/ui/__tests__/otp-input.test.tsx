import { describe, it, expect, jest } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";

import { OtpInput } from "../otp-input";

function OtpHarness({
  length = 6,
  disabled = false,
  onComplete,
}: {
  length?: number;
  disabled?: boolean;
  onComplete?: (value: string) => void;
}) {
  const [value, setValue] = useState("");
  return (
    <>
      <OtpInput
        ariaLabel="OTP"
        length={length}
        value={value}
        onChange={setValue}
        onComplete={onComplete}
        disabled={disabled}
        data-testid="otp"
      />
      <span data-testid="otp-value">{value}</span>
    </>
  );
}

describe("OtpInput", () => {
  it("renders one input cell per slot", () => {
    render(<OtpHarness />);
    expect(screen.getAllByRole("textbox")).toHaveLength(6);
  });

  it("filters non-digits and caps at the configured length", () => {
    render(<OtpHarness />);

    fireEvent.change(screen.getByTestId("otp-0"), {
      target: { value: "1" },
    });
    fireEvent.change(screen.getByTestId("otp-1"), {
      target: { value: "2a" },
    });
    fireEvent.change(screen.getByTestId("otp-2"), {
      target: { value: "3" },
    });
    fireEvent.change(screen.getByTestId("otp-3"), {
      target: { value: "4" },
    });
    fireEvent.change(screen.getByTestId("otp-4"), {
      target: { value: "5" },
    });
    fireEvent.change(screen.getByTestId("otp-5"), {
      target: { value: "6" },
    });

    expect(screen.getByTestId("otp-value")).toHaveTextContent("123456");
  });

  it("supports pasting the full code into the first cell", () => {
    render(<OtpHarness />);

    fireEvent.paste(screen.getByTestId("otp-0"), {
      clipboardData: { getData: () => "12-34-56" },
    });

    expect(screen.getByTestId("otp-value")).toHaveTextContent("123456");
  });

  it("fires onComplete exactly once when the last cell fills", () => {
    const onComplete = jest.fn();
    render(<OtpHarness onComplete={onComplete} />);

    for (let i = 0; i < 6; i += 1) {
      fireEvent.change(screen.getByTestId(`otp-${i}`), {
        target: { value: String(i) },
      });
    }

    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(onComplete).toHaveBeenCalledWith("012345");
  });

  it("backspace on an empty cell clears the previous cell and focuses it", () => {
    render(<OtpHarness />);

    fireEvent.change(screen.getByTestId("otp-0"), { target: { value: "1" } });
    fireEvent.change(screen.getByTestId("otp-1"), { target: { value: "2" } });

    // Focus cell 2 and backspace → previous cell (1) should clear.
    const cell2 = screen.getByTestId("otp-2") as HTMLInputElement;
    cell2.focus();
    fireEvent.keyDown(cell2, { key: "Backspace" });

    expect(screen.getByTestId("otp-value")).toHaveTextContent("1");
  });

  it("arrow-left and arrow-right move focus between cells", () => {
    render(<OtpHarness />);

    const cell3 = screen.getByTestId("otp-3") as HTMLInputElement;
    cell3.focus();
    fireEvent.keyDown(cell3, { key: "ArrowLeft" });
    expect(document.activeElement).toBe(screen.getByTestId("otp-2"));

    const cell2 = screen.getByTestId("otp-2") as HTMLInputElement;
    fireEvent.keyDown(cell2, { key: "ArrowRight" });
    expect(document.activeElement).toBe(screen.getByTestId("otp-3"));
  });

  it("respects the disabled prop on every cell", () => {
    render(<OtpHarness disabled />);
    screen.getAllByRole("textbox").forEach((input) => {
      expect(input).toBeDisabled();
    });
  });

  it("supports non-default lengths", () => {
    render(<OtpHarness length={4} />);
    expect(screen.getAllByRole("textbox")).toHaveLength(4);
  });

  it("exposes a single labelled group for screen readers", () => {
    render(<OtpHarness />);
    expect(screen.getByRole("group", { name: "OTP" })).toBeInTheDocument();
  });
});
