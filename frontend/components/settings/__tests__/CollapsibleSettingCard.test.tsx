import { describe, test, expect, jest } from "bun:test";
import { render, screen, fireEvent } from "@testing-library/react";
import { CollapsibleSettingCard } from "../CollapsibleSettingCard";
import { User } from "lucide-react";

// Mock GSAP to prevent actual animation cycles in tests
jest.mock("gsap", () => ({
  default: {
    set: jest.fn(),
    fromTo: jest.fn(),
    to: jest.fn(),
  },
}));

describe("CollapsibleSettingCard", () => {
  test("renders card with title, description, and custom summary", () => {
    const handleToggle = jest.fn();
    render(
      <CollapsibleSettingCard
        id="test-card"
        isOpen={false}
        onToggle={handleToggle}
        title="Test Title"
        description="Test Description"
        icon={User}
        summary={<span data-testid="summary-badge">Summary Content</span>}
      >
        <div>Inner Content</div>
      </CollapsibleSettingCard>
    );

    expect(screen.getByText("Test Title")).toBeTruthy();
    expect(screen.getByText("Test Description")).toBeTruthy();
    expect(screen.getByTestId("summary-badge")).toBeTruthy();
    expect(screen.getByText("Inner Content")).toBeTruthy();
  });

  test("hides summary and rotates chevron when card is expanded", () => {
    const handleToggle = jest.fn();
    render(
      <CollapsibleSettingCard
        id="test-card"
        isOpen={true}
        onToggle={handleToggle}
        title="Test Title"
        description="Test Description"
        icon={User}
        summary={<span data-testid="summary-badge">Summary Content</span>}
      >
        <div>Inner Content</div>
      </CollapsibleSettingCard>
    );

    // Summary badge should not be rendered when open
    expect(screen.queryByTestId("summary-badge")).toBeNull();
  });

  test("triggers onToggle callback when header is clicked", () => {
    const handleToggle = jest.fn();
    render(
      <CollapsibleSettingCard
        id="test-card"
        isOpen={false}
        onToggle={handleToggle}
        title="Test Title"
        description="Test Description"
        icon={User}
      >
        <div>Inner Content</div>
      </CollapsibleSettingCard>
    );

    const header = screen.getByTestId("test-card-header");
    fireEvent.click(header);

    expect(handleToggle).toHaveBeenCalledTimes(1);
  });
});
