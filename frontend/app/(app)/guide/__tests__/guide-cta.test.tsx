import { describe, expect, test, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

const push = jest.fn();
const tenant = { tenantId: "tenant-1" as string | undefined };

jest.mock("next/dynamic", () => ({
  __esModule: true,
  default: () => () => <div data-testid="mermaid" />,
}));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push, refresh: jest.fn() }),
  usePathname: () => "/guide",
  useParams: () => ({}),
  useSearchParams: () => new URLSearchParams(),
  redirect: jest.fn(),
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

jest.mock("@/lib/hooks/use-current-tenant", () => ({
  useCurrentTenant: () => ({ tenantId: tenant.tenantId }),
}));

import { GuideCta } from "../GuideCta";

describe("guide CTA", () => {
  beforeEach(() => {
    push.mockClear();
    tenant.tenantId = "tenant-1";
  });

  test("opens the tenant copilot chat", () => {
    render(<GuideCta />);

    fireEvent.click(screen.getByText("guide.cta.open"));

    expect(push).toHaveBeenCalledWith("/t/tenant-1/chat");
  });

  test("falls back to the group picker without an active tenant", () => {
    tenant.tenantId = undefined;
    render(<GuideCta />);

    fireEvent.click(screen.getByText("guide.cta.open"));

    expect(push).toHaveBeenCalledWith("/t/new");
  });
});
