import { describe, expect, it } from "bun:test";
import { render, screen, within } from "@testing-library/react";
import { LandingChapters, ProofChapter } from "../LandingChapters";
import { formatVnd } from "@/lib/api";

describe("LandingChapters", () => {
  it("renders all eight member shares and a reconciled bill", () => {
    const { container } = render(<ProofChapter />);
    expect(container.querySelectorAll(".proof-share")).toHaveLength(8);
    expect(screen.getAllByText(formatVnd(202500))).toHaveLength(8);
    expect(screen.getByText("Host đã ứng trước")).toBeInTheDocument();
  });
  it("offers actual FAQ answers and a guest registration CTA", () => {
    const { container } = render(<LandingChapters />);
    expect(container.querySelectorAll(".h-panel")).toHaveLength(5);
    expect(container.querySelectorAll("details")).toHaveLength(4);
    expect(screen.getByText("Người trong nhóm có cần tạo tài khoản?")).toBeInTheDocument();
    expect(within(container).getByRole("link", { name: "Tạo ví nhóm" })).toHaveAttribute("href", "/register");
  });
  it("routes an authenticated visitor to group setup", () => {
    const { container } = render(<LandingChapters user={{ id: 1 }} />);
    expect(within(container).getByRole("link", { name: "Tạo ví nhóm" })).toHaveAttribute("href", "/init");
  });
});
