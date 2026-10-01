// W1.2c — boundary component smoke tests. Confirms every error / loading /
// not-found file in app/, app/(app)/, app/(public)/ exports a default
// function that renders without throwing and contains the expected hooks
// (retry button for errors, aria-live status for loading, etc.).

import { describe, expect, it, mock } from "bun:test";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { afterEach } from "bun:test";

import RootError from "../error";
import RootLoading from "../loading";
import RootNotFound from "../not-found";
import AppError from "../(app)/error";
import AppLoading from "../(app)/loading";
import AppNotFound from "../(app)/not-found";
import PublicError from "../(public)/error";
import PublicLoading from "../(public)/loading";
import PublicNotFound from "../(public)/not-found";

afterEach(() => cleanup());

const fakeError = Object.assign(new Error("boom"), { digest: "deadbeef" });

describe("W1.2c — boundary components exist and render", () => {
  it("root error: renders retry button that calls retry()", () => {
    const retry = mock(() => {});
    render(<RootError error={fakeError} retry={retry} />);
    const btn = screen.getByRole("button", { name: /try again/i });
    fireEvent.click(btn);
    expect(retry).toHaveBeenCalled();
  });

  it("root loading: announces via role=status", () => {
    render(<RootLoading />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("root not-found: shows 404 and home link", () => {
    render(<RootNotFound />);
    expect(screen.getByText(/404/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /home/i })).toHaveAttribute(
      "href",
      "/",
    );
  });

  it("(app) error: retry + dashboard link", () => {
    const retry = mock(() => {});
    render(<AppError error={fakeError} retry={retry} />);
    fireEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(retry).toHaveBeenCalled();
    expect(screen.getByRole("link", { name: /dashboard/i })).toHaveAttribute(
      "href",
      "/",
    );
  });

  it("(app) loading: announces via role=status", () => {
    render(<AppLoading />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("(app) not-found: back-to-dashboard link", () => {
    render(<AppNotFound />);
    expect(
      screen.getByRole("link", { name: /back to dashboard/i }),
    ).toHaveAttribute("href", "/");
  });

  it("(public) error: retry only (no nav escape)", () => {
    const retry = mock(() => {});
    render(<PublicError error={fakeError} retry={retry} />);
    fireEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(retry).toHaveBeenCalled();
  });

  it("(public) loading: announces via role=status", () => {
    render(<PublicLoading />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("(public) not-found: share-link-expired message", () => {
    render(<PublicNotFound />);
    expect(screen.getByText(/share link expired/i)).toBeInTheDocument();
  });

  it("error boundaries display the digest ref when present", () => {
    render(<RootError error={fakeError} retry={() => {}} />);
    expect(screen.getByText(/deadbeef/)).toBeInTheDocument();
  });
});
