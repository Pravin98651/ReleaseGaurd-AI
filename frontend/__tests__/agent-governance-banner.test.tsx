import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/AppShell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
}));

describe("Agent Governance Halted Banner", () => {
  it("renders persistent halted banner with Open in Flagsmith link when governance.halted=true", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: RequestInfo | URL) => {
        const s = String(url);
        if (s.includes("/api/v1/system/governance")) {
          return new Response(
            JSON.stringify({
              agent_enabled: false,
              halted: true,
              halted_reason: "Agent halted by Flagsmith kill switch (releaseguard_agent_enabled=false).",
              category_b_requires_confirmation: true,
              governance_mode: "agent_halted",
              source: "flagsmith",
              checked_at: "2026-11-27T10:00:00Z",
              flagsmith_url: "https://app.flagsmith.com/project/56055/environment/dev_key/features?feature=999",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (s.includes("/api/v1/auth/status")) {
          return new Response(JSON.stringify({ require_auth: false, authenticated: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(JSON.stringify({ status: "ok", items: [], total: 0 }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      })
    );

    render(
      <AppShell>
        <div>Body</div>
      </AppShell>
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /Agent Halted by Flagsmith Governance/i
      );
    });
    const link = screen.getByRole("link", { name: /Open Kill Switch in Flagsmith/i });
    expect(link).toHaveAttribute(
      "href",
      "https://app.flagsmith.com/project/56055/environment/dev_key/features?feature=999"
    );
  });
});
