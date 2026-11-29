"use client";

import React from "react";
import { ExternalLink } from "lucide-react";
import { cn } from "@/lib/utils";

export function OpenInFlagsmithLink({
  href,
  label = "Open in Flagsmith",
  className,
}: {
  href?: string | null;
  label?: string;
  className?: string;
}) {
  if (!href) return null;
  const trimmed = href.trim();
  if (!/^https?:\/\//i.test(trimmed)) return null;

  return (
    <a
      href={trimmed}
      target="_blank"
      rel="noopener noreferrer"
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-indigo-500/35 bg-indigo-500/10 px-2 py-0.5 text-[11px] font-medium text-indigo-300 transition hover:bg-indigo-500/20 hover:text-indigo-200",
        className
      )}
    >
      <span>{label}</span>
      <ExternalLink className="h-3 w-3 shrink-0" />
    </a>
  );
}
