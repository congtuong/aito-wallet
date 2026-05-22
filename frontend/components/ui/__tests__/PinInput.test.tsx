import { describe, it, expect, jest } from "bun:test"
import { render, screen, fireEvent } from "@testing-library/react"
import { useState } from "react"

import { PinInput } from "../pin-input"

function PinInputHarness({ disabled = false }: { disabled?: boolean }) {
  const [value, setValue] = useState("")

  return (
    <>
      <PinInput
        aria-label="PIN"
        value={value}
        onValueChange={setValue}
        disabled={disabled}
      />
      <span data-testid="pin-value">{value}</span>
    </>
  )
}

describe("PinInput", () => {
  it("sanitizes non-digits and limits to 4 characters", () => {
    render(<PinInputHarness />)

    fireEvent.change(screen.getByLabelText("PIN"), {
      target: { value: "12ab3456" },
    })

    expect(screen.getByTestId("pin-value")).toHaveTextContent("1234")
  })

  it("renders the controlled value", () => {
    render(
      <PinInput aria-label="PIN" value="9876" onValueChange={jest.fn()} />,
    )

    expect(screen.getByLabelText("PIN")).toHaveValue("9876")
  })

  it("respects the disabled prop", () => {
    render(<PinInputHarness disabled />)

    expect(screen.getByLabelText("PIN")).toBeDisabled()
  })
})
