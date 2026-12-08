"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap, type ReviewStatus } from "./client";

export const keys = {
  health: ["health"] as const,
  system: ["system"] as const,
  datasets: ["datasets"] as const,
  reviewSummary: ["reviews", "summary"] as const,
  reviews: (status?: ReviewStatus, gate?: string) => ["reviews", "list", status ?? "all", gate ?? "all"] as const,
  audit: (action?: string) => ["audit", action ?? "all"] as const,
  auditVerify: ["audit", "verify"] as const,
};

export function useHealth() {
  return useQuery({
    queryKey: keys.health,
    queryFn: async () => unwrap(await api.GET("/api/v1/health")),
    refetchInterval: 30_000,
  });
}

export function useSystemInfo() {
  return useQuery({
    queryKey: keys.system,
    queryFn: async () => unwrap(await api.GET("/api/v1/system/info")),
    staleTime: 60_000,
  });
}

export function useDatasets() {
  return useQuery({
    queryKey: keys.datasets,
    queryFn: async () => unwrap(await api.GET("/api/v1/datasets")),
  });
}

export function useReviewSummary() {
  return useQuery({
    queryKey: keys.reviewSummary,
    queryFn: async () => unwrap(await api.GET("/api/v1/reviews/summary")),
    refetchInterval: 15_000,
  });
}

export function useReviews(status?: ReviewStatus, gate?: string) {
  return useQuery({
    queryKey: keys.reviews(status, gate),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/reviews", { params: { query: { status, gate, limit: 200 } } })),
  });
}

export function useDecideReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: {
      id: string;
      decision: "approve" | "reject";
      reviewer: string;
      reason?: string;
    }) =>
      unwrap(
        await api.POST("/api/v1/reviews/{item_id}/decision", {
          params: { path: { item_id: input.id } },
          body: { decision: input.decision, reviewer: input.reviewer, reason: input.reason || null },
        }),
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["reviews"] });
      qc.invalidateQueries({ queryKey: ["audit"] });
    },
  });
}

export function useAudit(action?: string) {
  return useQuery({
    queryKey: keys.audit(action),
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/audit", { params: { query: { action: action || undefined, limit: 500 } } })),
  });
}

export function useVerifyAudit() {
  return useMutation({
    mutationFn: async () => unwrap(await api.GET("/api/v1/audit/verify")),
  });
}

export function useSeedDemo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/v1/dev/seed-demo")),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["reviews"] });
      qc.invalidateQueries({ queryKey: ["audit"] });
    },
  });
}
