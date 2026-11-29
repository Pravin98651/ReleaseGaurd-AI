import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";

let mockPathname = "/shared/share-tok-123";

vi.mock("next/navigation", () => ({
  usePathname: () => mockPathname,
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    [key: string]: unknown;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

import { AppShell } from "@/components/AppShell";
import { OpenInFlagsmithLink } from "@/components/OpenInFlagsmithLink";
import AuditLogsPage from "@/app/audit-logs/page";
import {
  getAuditLogsExportUrl,
  getMetricsExportUrl,
  listApprovals,
  setStoredAuthToken,
} from "@/lib/api";

function jsonResp(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Audit Regression Guards (Frontend Security, Auth, Routing & UI)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
    mockPathname = "/shared/share-tok-123";
  });

  it("blocks non-http(s) URLs in OpenInFlagsmithLink to prevent XSS", () => {
    const { container, rerender } = render(
      <OpenInFlagsmithLink href="javascript:alert(1)" />
    );
    expect(container.querySelector("a")).toBeNull();

    rerender(<OpenInFlagsmithLink href="data:text/html,<script>alert(1)</script>" />);
    expect(container.querySelector("a")).toBeNull();

    rerender(<OpenInFlagsmithLink href="https://app.flagsmith.com/project/56055" />);
    const link = screen.getByRole("link");
    expect(link).toHaveAttribute("href", "https://app.flagsmith.com/project/56055");
  });

  it("does not leak stored bearer tokens into audit or metrics export URLs", () => {
    setStoredAuthToken("secret-operator-token-xyz");
    const auditUrl = getAuditLogsExportUrl({ format: "csv" });
    const metricsUrl = getMetricsExportUrl("releases", { range: "7d" });

    expect(auditUrl).not.toContain("token=");
    expect(auditUrl).not.toContain("secret-operator-token-xyz");
    expect(metricsUrl).not.toContain("token=");
    expect(metricsUrl).not.toContain("secret-operator-token-xyz");
  });

  it("does not emit refresh storms on 401 when already unauthenticated", async () => {
    const dispatched: string[] = [];
    const origDispatch = window.dispatchEvent.bind(window);
    vi.spyOn(window, "dispatchEvent").mockImplementation((evt: Event) => {
      dispatched.push(evt.type);
      return origDispatch(evt);
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResp({ error: { code: "UNAUTHORIZED", message: "Auth required" } }, 401))
    );

    await expect(listApprovals({ status: "pending" })).rejects.toThrow(/Auth required/i);
    expect(dispatched).not.toContain("rg:refresh-status");
    expect(dispatched).not.toContain("rg:auth-changed");
  });

  it("renders public /shared/ pages without AppShell sidebar or AuthGate blocker", () => {
    mockPathname = "/shared/public-report-tok";
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResp({ require_auth: true, authenticated: false, user: null })
      )
    );

    render(
      <AppShell>
        <div>Shared Public Report Content</div>
      </AppShell>
    );

    expect(screen.getByText("Shared Public Report Content")).toBeInTheDocument();
    expect(screen.queryByText(/Verifying session/i)).not.toBeInTheDocument();
  });

  it("renders only Flagsmith Audit Log when flagsmith tab is selected on AuditLogsPage", async () => {
    mockPathname = "/audit-logs";
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/audit-logs/flagsmith")) {
          return Promise.resolve(
            jsonResp({ available: true, error: null, items: [], total: 0 })
          );
        }
        return Promise.resolve(jsonResp({ items: [], total: 0 }));
      })
    );

    render(<AuditLogsPage />);
    const fsBtn = await screen.findByRole("button", { name: /Flagsmith Audit Log/i });
    fireEvent.click(fsBtn);

    expect(await screen.findByText(/No Flagsmith audit entries returned/i)).toBeInTheDocument();
    expect(screen.queryByText("Immutable Rollout Timeline")).not.toBeInTheDocument();
  });
});
