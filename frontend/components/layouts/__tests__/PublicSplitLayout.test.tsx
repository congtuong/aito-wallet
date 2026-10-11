import { describe, expect, it } from "bun:test";
import { render, screen } from "@testing-library/react";

import { PublicSplitLayout } from "@/components/layouts/PublicSplitLayout";

describe("<PublicSplitLayout>", () => {
  it("renders the eyebrow, heading, and body in the aside", () => {
    render(
      <PublicSplitLayout
        eyebrow="Badminton Management"
        heading="CourtPay"
        body="Track courts, shuttles, and balances."
      >
        <p>content</p>
      </PublicSplitLayout>,
    );
    expect(screen.getByText("Badminton Management")).toBeTruthy();
    expect(screen.getByText("CourtPay")).toBeTruthy();
    expect(screen.getByText("Track courts, shuttles, and balances.")).toBeTruthy();
    expect(screen.getByText("content")).toBeTruthy();
  });

  it("renders the footer when provided", () => {
    render(
      <PublicSplitLayout
        eyebrow="x"
        heading="y"
        footer="Tenant Name"
      >
        <p>child</p>
      </PublicSplitLayout>,
    );
    expect(screen.getByText("Tenant Name")).toBeTruthy();
  });

  it("omits the footer when not provided", () => {
    render(
      <PublicSplitLayout eyebrow="x" heading="y">
        <p>child</p>
      </PublicSplitLayout>,
    );
    expect(screen.queryByText("Tenant Name")).toBeNull();
  });

  it("omits the body when not provided", () => {
    render(
      <PublicSplitLayout eyebrow="x" heading="y">
        <p>child</p>
      </PublicSplitLayout>,
    );
    expect(screen.queryByText(/Track courts/)).toBeNull();
  });
});