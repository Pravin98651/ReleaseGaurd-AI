"use client";

import { useCallback, useEffect, useState } from "react";
import {
  type AgentGovernanceStatus,
  getAgentGovernance,
  getAuthStatus,
  getSystemHealth,
  listApprovals,
} from "@/lib/api";
import type { AuthStatus, SystemHealth } from "@/types/releaseguard";

export interface ControlPlaneStatus {
  health: SystemHealth | null;
  authStatus: AuthStatus | null;
  authChecked: boolean;
  governance: AgentGovernanceStatus | null;
  backendReachable: boolean;
  pendingApprovalsCount: number;
  lastCheckedAt: string | null;
  refresh: () => Promise<void>;
}

export function triggerControlPlaneRefresh() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("rg:refresh-status"));
  }
}

export function useControlPlaneStatus(): ControlPlaneStatus {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [governance, setGovernance] = useState<AgentGovernanceStatus | null>(null);
  const [backendReachable, setBackendReachable] = useState(false);
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState(0);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [h, auth] = await Promise.all([
        getSystemHealth(),
        getAuthStatus().catch(() => null),
      ]);
      setHealth(h);
      if (auth !== null) {
        setAuthStatus(auth);
      }
      const unauthenticated = Boolean(auth?.require_auth && !auth?.authenticated);
      if (unauthenticated) {
        setGovernance(null);
        setPendingApprovalsCount(0);
      } else {
        const [approvals, gov] = await Promise.all([
          listApprovals({ status: "pending", limit: 1 }).catch(() => null),
          getAgentGovernance().catch(() => null),
        ]);
        setGovernance(gov);
        if (approvals) {
          setPendingApprovalsCount(approvals.total ?? approvals.items.length);
        }
      }
      setBackendReachable(true);
      setLastCheckedAt(new Date().toISOString());
    } catch {
      setBackendReachable(false);
      setHealth(null);
      setLastCheckedAt(new Date().toISOString());
    } finally {
      setAuthChecked(true);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const run = async () => {
      if (!active) return;
      await refresh();
    };
    void run();

    const timer = setInterval(() => {
      void run();
    }, 15000);

    const onCustomRefresh = () => {
      void run();
    };
    window.addEventListener("rg:refresh-status", onCustomRefresh);
    window.addEventListener("rg:auth-changed", onCustomRefresh);

    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("rg:refresh-status", onCustomRefresh);
      window.removeEventListener("rg:auth-changed", onCustomRefresh);
    };
  }, [refresh]);

  return {
    health,
    authStatus,
    authChecked,
    governance,
    backendReachable,
    pendingApprovalsCount,
    lastCheckedAt,
    refresh,
  };
}
