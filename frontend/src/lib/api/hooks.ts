"use client";

import {
  type DefaultError,
  type QueryKey,
  useMutation,
  useQuery as useTanstackQuery,
  useQueryClient,
  type UseQueryOptions,
  type UseQueryResult,
} from "@tanstack/react-query";

import { useHydrated } from "@/lib/use-hydrated";

import { api, type ReviewStatus, type Schemas, unwrap } from "./client";

/**
 * useQuery that reports "pending" until this component has hydrated. Without it, data that
 * arrives while a later part of the page is still hydrating renders differently from the server
 * HTML (a hydration mismatch). After hydration it is the plain TanStack result.
 */
function useQuery<TData, TError = DefaultError, TKey extends QueryKey = QueryKey>(
  options: UseQueryOptions<TData, TError, TData, TKey>,
): UseQueryResult<TData, TError> {
  const hydrated = useHydrated();
  const result = useTanstackQuery(options);
  if (hydrated) return result;
  return {
    ...result,
    data: undefined,
    error: null,
    status: "pending",
    fetchStatus: "idle",
    isPending: true,
    isLoading: true,
    isSuccess: false,
    isError: false,
  } as UseQueryResult<TData, TError>;
}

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

/* ---------------------------------------------------------------------------------------------
   Stages 1-3: topics and sources (G1), uploads, runs and Bronze (G2), OCR (G3)
   --------------------------------------------------------------------------------------------- */

export const collectionKeys = {
  topics: ["topics"] as const,
  runs: ["runs"] as const,
  run: (id: string) => ["runs", id] as const,
  preview: (id: string) => ["bronze", id, "preview"] as const,
  ocrDocs: ["ocr", "documents"] as const,
  ocrDoc: (id: string) => ["ocr", "documents", id] as const,
};

function useInvalidateCollection() {
  const qc = useQueryClient();
  return () => {
    for (const key of [["topics"], ["runs"], ["ocr"], ["reviews"], ["audit"]]) qc.invalidateQueries({ queryKey: key });
  };
}

export function useTopics() {
  return useQuery({
    queryKey: collectionKeys.topics,
    queryFn: async () => unwrap(await api.GET("/api/v1/topics", { params: { query: { limit: 50 } } })),
    refetchInterval: 10_000,
  });
}

export function useCreateTopic() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: { text: string; user: string }) =>
      unwrap(await api.POST("/api/v1/topics", { body: input })),
    onSuccess: invalidate,
  });
}

export function useEditSource() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: {
      id: string;
      user: string;
      search_terms?: string[];
      countries?: string;
      date?: string;
      remove?: boolean;
    }) =>
      unwrap(
        await api.PATCH("/api/v1/sources/{source_id}", {
          params: { path: { source_id: input.id } },
          body: {
            user: input.user,
            search_terms: input.search_terms ?? null,
            countries: input.countries ?? null,
            date: input.date ?? null,
            remove: input.remove ?? false,
          },
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useCollectSource() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: { id: string; user: string }) =>
      unwrap(
        await api.POST("/api/v1/sources/{source_id}/collect", {
          params: { path: { source_id: input.id } },
          body: { user: input.user },
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useRuns() {
  return useQuery({
    queryKey: collectionKeys.runs,
    queryFn: async () => unwrap(await api.GET("/api/v1/runs", { params: { query: { limit: 50 } } })),
    refetchInterval: 10_000,
  });
}

export function useUpload() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: { file: File; user: string }) => {
      const form = new FormData();
      form.append("file", input.file);
      form.append("user", input.user);
      const response = await fetch("/api/v1/uploads", { method: "POST", body: form });
      const body = await response.json().catch(() => undefined);
      return unwrap({ data: response.ok ? body : undefined, error: response.ok ? undefined : body, response }) as Schemas["RunOut"];
    },
    onSuccess: invalidate,
  });
}

export function useAddDatabaseSource() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: Schemas["DatabaseSourceIn"]) =>
      unwrap(await api.POST("/api/v1/sources/database", { body: input })),
    onSuccess: invalidate,
  });
}

export function useExcludeObjects() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: { runId: string; user: string; objectIds: string[]; reason: string }) =>
      unwrap(
        await api.POST("/api/v1/runs/{run_id}/exclude", {
          params: { path: { run_id: input.runId } },
          body: { user: input.user, object_ids: input.objectIds, reason: input.reason },
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useBronzePreview(objectId: string | null) {
  return useQuery({
    queryKey: collectionKeys.preview(objectId ?? "none"),
    enabled: Boolean(objectId),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/bronze/{object_id}/preview", {
          params: { path: { object_id: objectId as string }, query: { n: 50 } },
        }),
      ),
    staleTime: 5 * 60_000,
  });
}

export function useOcrDocuments() {
  return useQuery({
    queryKey: collectionKeys.ocrDocs,
    queryFn: async () => unwrap(await api.GET("/api/v1/ocr/documents", { params: { query: { limit: 50 } } })),
    refetchInterval: 10_000,
  });
}

export function useProposeCorrection() {
  const invalidate = useInvalidateCollection();
  return useMutation({
    mutationFn: async (input: { fieldId: string; user: string; value: string; reason: string }) =>
      unwrap(
        await api.POST("/api/v1/ocr/fields/{field_id}/correction", {
          params: { path: { field_id: input.fieldId } },
          body: { user: input.user, value: input.value, reason: input.reason },
        }),
      ),
    onSuccess: invalidate,
  });
}
