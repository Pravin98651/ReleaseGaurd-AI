import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  buildFlagsmithAuditLogUrl,
  buildFlagsmithEnvironmentUrl,
  buildFlagsmithExperimentUrl,
  buildFlagsmithFeatureUrl,
  buildFlagsmithSegmentUrl,
} from "@/lib/flagsmith-links";
import { OpenInFlagsmithLink } from "@/components/OpenInFlagsmithLink";

describe("Flagsmith deep links", () => {
  it("builds confirmed URLs from Flagsmith IDs", () => {
    expect(buildFlagsmithEnvironmentUrl(56055, "env_key")).toBe(
      "https://app.flagsmith.com/project/56055/environment/env_key/features"
    );
    expect(buildFlagsmithFeatureUrl(56055, "env_key", 304846)).toBe(
      "https://app.flagsmith.com/project/56055/environment/env_key/features?feature=304846"
    );
    expect(buildFlagsmithExperimentUrl(56055, "env_key", 506)).toBe(
      "https://app.flagsmith.com/project/56055/environment/env_key/experiments/506"
    );
    expect(buildFlagsmithSegmentUrl(56055, 1204194)).toBe(
      "https://app.flagsmith.com/project/56055/segments/1204194"
    );
    expect(buildFlagsmithAuditLogUrl(56055)).toBe(
      "https://app.flagsmith.com/project/56055/audit-log"
    );
  });

  it("returns null when required IDs are missing and hides link", () => {
    expect(buildFlagsmithFeatureUrl(56055, "env_key", null)).toBeNull();
    expect(buildFlagsmithExperimentUrl(null, "env_key", 506)).toBeNull();

    const { container } = render(<OpenInFlagsmithLink href={null} />);
    expect(container.firstChild).toBeNull();

    render(<OpenInFlagsmithLink href="https://app.flagsmith.com/project/56055/audit-log" />);
    const link = screen.getByRole("link", { name: /Open in Flagsmith/i });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });
});
