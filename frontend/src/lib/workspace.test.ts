import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { useWorkspace } from "./workspace";

describe("useWorkspace", () => {
  beforeEach(() => {
    window.localStorage.clear();
    const { result } = renderHook(() => useWorkspace());
    act(() => {
      result.current.resetDemoWorkspace();
    });
  });

  it("loads Harbour Mutual defaults and switches active datasets", () => {
    const { result } = renderHook(() => useWorkspace());
    expect(result.current.demoMode).toBe(true);
    expect(result.current.activeDataset.id).toBe("ds-cust");
    expect(result.current.datasets.length).toBe(5);

    act(() => {
      result.current.setActiveDatasetId("ds-pol");
    });
    expect(result.current.activeDataset.id).toBe("ds-pol");
    expect(result.current.activeStage).toBe("warehouse");
  });

  it("queues a proposal and records a decision in the demo audit log", () => {
    const { result } = renderHook(() => useWorkspace());
    const initialPending = result.current.pendingDemoCount;
    const initialAudit = result.current.demoAudit.length;

    let createdId = "";
    act(() => {
      createdId = result.current.proposeDemoReview({
        gate: "G4",
        title: "Sign off test rule",
        rows: 12,
        reason: "Unit test proposal",
        proposer: "rule:test",
      });
    });

    expect(createdId).toMatch(/^rv-/);
    expect(result.current.pendingDemoCount).toBe(initialPending + 1);
    expect(result.current.demoAudit.length).toBe(initialAudit + 1);

    act(() => {
      result.current.decideDemoReview(createdId, "approved", "Priya Raman", "Verified");
    });

    expect(result.current.pendingDemoCount).toBe(initialPending);
    expect(result.current.demoReviews.find((r) => r.id === createdId)?.status).toBe("approved");
    expect(result.current.demoAudit[0].action).toBe("approved");
  });

  it("treats duplicate SHA-256 ingestion as idempotent without duplicating Bronze sources", () => {
    const { result } = renderHook(() => useWorkspace());
    const existing = result.current.ingestedSources[0];
    const initialCount = result.current.ingestedSources.length;

    let outcome = { duplicate: false };
    act(() => {
      outcome = result.current.addIngestedSource({ ...existing, id: "src-dup-attempt" });
    });

    expect(outcome.duplicate).toBe(true);
    expect(result.current.ingestedSources.length).toBe(initialCount);
    expect(result.current.demoAudit[0].action).toBe("unchanged");
  });

  it("rolls back Silver versions without deleting version history", () => {
    const { result } = renderHook(() => useWorkspace());
    const initialVersions = result.current.versions.length;

    act(() => {
      result.current.rollbackVersion(2, "Priya Raman");
    });

    expect(result.current.versions.length).toBe(initialVersions);
    expect(result.current.versions.find((v) => v.version === 2)?.current).toBe(true);
    expect(result.current.versions.find((v) => v.version === 3)?.current).toBe(false);
    expect(result.current.demoAudit[0].action).toBe("rollback");
  });
});
