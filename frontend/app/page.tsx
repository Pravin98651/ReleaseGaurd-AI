"use client";

import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bot,
  CheckSquare,
  Flag,
  FlaskConical,
  GitPullRequest,
  HeartPulse,
  Lock,
  LogIn,
  LogOut,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { logoutSession } from "@/lib/api";
import { useControlPlaneStatus } from "@/hooks/use-control-plane-status";

const CAPABILITIES = [
  {
    icon: GitPullRequest,
    title: "AI PR Risk Intelligence",
    desc: "7-dimension risk scoring, AST/TSX PatchValidator checks, and Draft PRs only — never auto-merges to main.",
  },
  {
    icon: Flag,
    title: "Flagsmith Control Plane",
    desc: "Unified REST, CLI v2, and Official MCP gateway with v2 versioning, trait segments, and live readback.",
  },
  {
    icon: FlaskConical,
    title: "Bayesian Experimentation",
    desc: "Pure-Python Beta-Binomial posteriors reconciled with Flagsmith native /results/ and mandatory guardrail gates.",
  },
  {
    icon: CheckSquare,
    title: "Category C Human Approvals",
    desc: "Single-use SHA-256 hash-bound approvals, non-self-approval enforcement, and live drift detection.",
  },
  {
    icon: Bot,
    title: "Fail-Closed Kill Switch",
    desc: "Flagsmith governs ReleaseGuard itself via releaseguard_agent_enabled — halting mutations fail-closed.",
  },
  {
    icon: HeartPulse,
    title: "Automated Flag Cleanup",
    desc: "Repo-wide AST/TSX stale-flag detection, Cleanup Draft PRs, and pre-retirement archival gates.",
  },
];

export default function LandingPage() {
  const { authStatus, refresh } = useControlPlaneStatus();
  const isAuthenticated = Boolean(authStatus?.authenticated);
  const requireAuth = Boolean(authStatus?.require_auth);
  const activeUser = authStatus?.user;

  return (
    <div className="min-h-screen bg-[#090c12] text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#090c12]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-indigo-500/40 bg-indigo-500/15 text-indigo-300">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-slate-100">
                ReleaseGuard AI
              </div>
              <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
                Autonomous Release Governance
              </div>
            </div>
          </Link>

          <div className="flex items-center gap-3">
            {isAuthenticated && activeUser ? (
              <>
                <span className="hidden text-xs text-slate-400 sm:inline">
                  Signed in as{" "}
                  <span className="font-medium text-slate-200">{activeUser.display_name}</span>
                </span>
                <Link
                  href="/dashboard"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-400"
                >
                  Open Dashboard
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <button
                  type="button"
                  onClick={() => void logoutSession().then(() => refresh())}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Log Out
                </button>
              </>
            ) : (
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-400"
              >
                <LogIn className="h-3.5 w-3.5" />
                {requireAuth ? "Log In" : "Open Control Plane"}
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
        <div className="mx-auto max-w-3xl text-center space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-medium text-indigo-200">
            <Sparkles className="h-3.5 w-3.5 text-indigo-300" />
            Flagsmith + GitHub + Gemini + Deterministic Policy Governance
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-slate-50 sm:text-5xl">
            From Pull Request to Safe Production Release
          </h1>

          <p className="text-base leading-relaxed text-slate-400 sm:text-lg">
            ReleaseGuard AI closes the gap between GitHub Pull Requests, Flagsmith Feature Flags &amp;
            Experiments, Bayesian Release Decisioning, Human-in-the-Loop Policy Gates, and
            Automated Flag Cleanup.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 hover:bg-indigo-400"
            >
              {isAuthenticated ? (
                <>
                  Go to Control Plane
                  <ArrowRight className="h-4 w-4" />
                </>
              ) : (
                <>
                  <Lock className="h-4 w-4" />
                  Sign In to Access Control Plane
                </>
              )}
            </Link>
          </div>
        </div>

        {/* Capability Grid */}
        <section className="mt-16 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CAPABILITIES.map((cap) => {
            const Icon = cap.icon;
            return (
              <div
                key={cap.title}
                className="rounded-2xl border border-slate-800/90 bg-[#111622] p-5 space-y-2.5"
              >
                <div className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
                  <Icon className="h-4 w-4" />
                </div>
                <h2 className="text-sm font-semibold text-slate-100">{cap.title}</h2>
                <p className="text-xs leading-relaxed text-slate-400">{cap.desc}</p>
              </div>
            );
          })}
        </section>
      </main>
    </div>
  );
}
