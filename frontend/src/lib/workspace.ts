"use client";

import { useCallback, useSyncExternalStore } from "react";

import type { Density } from "@/components/data/data-table";
import { FEATURE_FLAGS, type TabId } from "@/lib/feature-flags";
import {
  AUDIT_LOG,
  type AuditSample,
  CURRENT_DATASET,
  DATASETS,
  type DatasetSummary,
  type Layer,
  REVIEW_QUEUE,
  type ReviewSample,
} from "@/lib/sample/harbour-mutual";

export interface DemoReviewItem extends ReviewSample {
  status: "pending" | "approved" | "rejected";
  decidedBy?: string;
  decisionReason?: string;
  decidedAt?: string;
}

export interface IngestedSource {
  id: string;
  name: string;
  kind: "csv" | "xlsx" | "json" | "parquet" | "postgres";
  layer: Layer;
  sha256: string;
  sizeBytes: number;
  encoding: string;
  delimiter?: string;
  rows: number;
  columns: number;
  ingestedAt: string;
  licence: string;
  status: "accepted" | "pending_g2" | "unchanged";
  previewHeaders?: string[];
  previewRows?: string[][];
}

export interface SilverVersion {
  version: number;
  createdAt: string;
  author: string;
  note: string;
  rows: number;
  score: number;
  current: boolean;
}

export interface WorkspaceState {
  demoMode: boolean;
  activeDatasetId: string;
  density: Density;
  datasetStages: Record<string, TabId>;
  demoReviews: DemoReviewItem[];
  demoAudit: AuditSample[];
  ingestedSources: IngestedSource[];
  versions: SilverVersion[];
}

const DEFAULT_STAGES: Record<string, TabId> = {
  "ds-cust": "cleaning",
  "ds-pol": "warehouse",
  "ds-clm": "mapping",
  "ds-agt": "ingestion",
  "ds-flood": "reports",
};

const INITIAL_REVIEWS: DemoReviewItem[] = REVIEW_QUEUE.map((item) => ({
  ...item,
  status: "pending",
}));

const INITIAL_SOURCES: IngestedSource[] = [
  {
    id: "src-cust",
    name: "legacy_core.customers",
    kind: "postgres",
    layer: "bronze",
    sha256: "e8a4f910c32b7d518b490a17d4f22c91b86c510a2d9048f7c3318b9a5f10d20e",
    sizeBytes: 6_418_200,
    encoding: "UTF-8",
    rows: 48_212,
    columns: 11,
    ingestedAt: "2026-12-08T07:40:00Z",
    licence: "Internal · Harbour Mutual",
    status: "accepted",
  },
  {
    id: "src-pol",
    name: "legacy_core.policies",
    kind: "postgres",
    layer: "bronze",
    sha256: "7b39e20f1a854c9d3e112b8a09d34f56c12e87ab409c13d2e897f0a1b2c3d4e5",
    sizeBytes: 8_910_440,
    encoding: "UTF-8",
    rows: 61_905,
    columns: 9,
    ingestedAt: "2026-12-08T07:41:00Z",
    licence: "Internal · Harbour Mutual",
    status: "accepted",
  },
  {
    id: "src-clm",
    name: "claims_export_2026-11.xlsx",
    kind: "xlsx",
    layer: "bronze",
    sha256: "4c1089d3e72a5f60198c44ab321d9e77f01a8832c45b67e19023d4f5a6b7c8d9",
    sizeBytes: 2_314_880,
    encoding: "UTF-8",
    rows: 12_384,
    columns: 8,
    ingestedAt: "2026-12-07T16:05:00Z",
    licence: "Internal · Harbour Mutual",
    status: "accepted",
  },
  {
    id: "src-agt",
    name: "agents_template.csv",
    kind: "csv",
    layer: "bronze",
    sha256: "91d4f2a8b7c605e319a82b74c6d5e01f23456789abcdef0123456789abcdef01",
    sizeBytes: 128,
    encoding: "UTF-8",
    delimiter: ",",
    rows: 0,
    columns: 3,
    ingestedAt: "2026-12-07T16:06:00Z",
    licence: "Internal · Harbour Mutual",
    status: "pending_g2",
  },
  {
    id: "src-flood",
    name: "flood_risk_areas_2026.parquet",
    kind: "parquet",
    layer: "bronze",
    sha256: "1f92c8b0a34d7e652019f4e8d3c2b1a0987654321fedcba0987654321fedcba0",
    sizeBytes: 942_110,
    encoding: "Parquet v2",
    rows: 3_418,
    columns: 7,
    ingestedAt: "2026-12-06T09:25:00Z",
    licence: "Open Government Licence v3",
    status: "accepted",
  },
];

const INITIAL_VERSIONS: SilverVersion[] = [
  {
    version: 1,
    createdAt: "2026-12-04T10:15:00Z",
    author: "Mateus Silva",
    note: "Initial Silver copy from Bronze with UTF-8 normalisation.",
    rows: 48_264,
    score: 79.8,
    current: false,
  },
  {
    version: 2,
    createdAt: "2026-12-06T14:20:00Z",
    author: "Priya Raman",
    note: "Trimmed names and standardised country prefixes on phone numbers.",
    rows: 48_264,
    score: 84.7,
    current: false,
  },
  {
    version: 3,
    createdAt: "2026-12-08T07:42:00Z",
    author: "Mateus Silva",
    note: "Normalised status casing and preserved leading-zero postcodes.",
    rows: 48_212,
    score: 87.4,
    current: true,
  },
];

const SERVER_SNAPSHOT: WorkspaceState = {
  demoMode: FEATURE_FLAGS.demoMode,
  activeDatasetId: CURRENT_DATASET.id,
  density: "comfortable",
  datasetStages: DEFAULT_STAGES,
  demoReviews: INITIAL_REVIEWS,
  demoAudit: AUDIT_LOG,
  ingestedSources: INITIAL_SOURCES,
  versions: INITIAL_VERSIONS,
};

const STORAGE_KEY = "edaip.workspace.v1";
const listeners = new Set<() => void>();
let cachedRaw: string | null = null;
let cachedSnapshot: WorkspaceState = SERVER_SNAPSHOT;

function readState(): WorkspaceState {
  if (typeof window === "undefined") return SERVER_SNAPSHOT;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === cachedRaw) return cachedSnapshot;
    cachedRaw = raw;
    if (!raw) {
      cachedSnapshot = SERVER_SNAPSHOT;
      return cachedSnapshot;
    }
    const parsed = JSON.parse(raw) as Partial<WorkspaceState>;
    cachedSnapshot = {
      demoMode: typeof parsed.demoMode === "boolean" ? parsed.demoMode : SERVER_SNAPSHOT.demoMode,
      activeDatasetId: typeof parsed.activeDatasetId === "string" ? parsed.activeDatasetId : SERVER_SNAPSHOT.activeDatasetId,
      density: parsed.density === "compact" ? "compact" : "comfortable",
      datasetStages: { ...DEFAULT_STAGES, ...(parsed.datasetStages ?? {}) },
      demoReviews: Array.isArray(parsed.demoReviews) ? parsed.demoReviews : INITIAL_REVIEWS,
      demoAudit: Array.isArray(parsed.demoAudit) ? parsed.demoAudit : AUDIT_LOG,
      ingestedSources: Array.isArray(parsed.ingestedSources) ? parsed.ingestedSources : INITIAL_SOURCES,
      versions: Array.isArray(parsed.versions) ? parsed.versions : INITIAL_VERSIONS,
    };
    return cachedSnapshot;
  } catch {
    return SERVER_SNAPSHOT;
  }
}

function writeState(updater: (prev: WorkspaceState) => WorkspaceState) {
  const next = updater(readState());
  if (typeof window !== "undefined") {
    const raw = JSON.stringify(next);
    cachedRaw = raw;
    cachedSnapshot = next;
    window.localStorage.setItem(STORAGE_KEY, raw);
  } else {
    cachedSnapshot = next;
  }
  listeners.forEach((cb) => cb());
}

function subscribe(cb: () => void) {
  listeners.add(cb);
  if (typeof window !== "undefined") {
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) {
        cachedRaw = null;
        cb();
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      listeners.delete(cb);
      window.removeEventListener("storage", onStorage);
    };
  }
  return () => {
    listeners.delete(cb);
  };
}

export function getActiveDemoDataset(state: WorkspaceState): DatasetSummary {
  return DATASETS.find((d) => d.id === state.activeDatasetId) ?? DATASETS[0];
}

function shortHash() {
  return Math.random().toString(16).slice(2, 10).padEnd(8, "0");
}

export function useWorkspace() {
  const state = useSyncExternalStore(subscribe, readState, () => SERVER_SNAPSHOT);
  const activeDataset = getActiveDemoDataset(state);
  const activeStage = state.datasetStages[activeDataset.id] ?? "cleaning";

  const setDemoMode = useCallback((demoMode: boolean) => {
    writeState((prev) => ({ ...prev, demoMode }));
  }, []);

  const setActiveDatasetId = useCallback((activeDatasetId: string) => {
    writeState((prev) => ({ ...prev, activeDatasetId }));
  }, []);

  const setDensity = useCallback((density: Density) => {
    writeState((prev) => ({ ...prev, density }));
  }, []);

  const setDatasetStage = useCallback((datasetId: string, stage: TabId) => {
    writeState((prev) => ({
      ...prev,
      datasetStages: { ...prev.datasetStages, [datasetId]: stage },
    }));
  }, []);

  const proposeDemoReview = useCallback(
    (input: {
      gate: string;
      title: string;
      dataset?: string;
      rows: number;
      confidence?: number | null;
      risk?: "low" | "high";
      reason: string;
      proposer: string;
    }) => {
      let createdId = "";
      writeState((prev) => {
        const nextNum = 1070 + prev.demoReviews.length;
        createdId = `rv-${nextNum}`;
        const now = new Date().toISOString();
        const item: DemoReviewItem = {
          id: createdId,
          gate: input.gate,
          title: input.title,
          dataset: input.dataset ?? `${activeDataset.name} v${activeDataset.version}`,
          rows: input.rows,
          confidence: input.confidence ?? null,
          risk: input.risk ?? "low",
          reason: input.reason,
          proposer: input.proposer,
          createdAt: now,
          status: "pending",
        };
        const nextAuditId = (prev.demoAudit[0]?.id ?? 3188) + 1;
        const auditEntry: AuditSample = {
          id: nextAuditId,
          at: now,
          actor: input.proposer,
          action: "proposed",
          subject: `${createdId} ${input.title}`,
          hash: shortHash(),
        };
        return {
          ...prev,
          demoReviews: [item, ...prev.demoReviews],
          demoAudit: [auditEntry, ...prev.demoAudit],
        };
      });
      return createdId;
    },
    [activeDataset.name, activeDataset.version],
  );

  const decideDemoReview = useCallback(
    (id: string, decision: "approved" | "rejected", reviewer: string, reason?: string) => {
      writeState((prev) => {
        const now = new Date().toISOString();
        const target = prev.demoReviews.find((r) => r.id === id);
        if (!target || target.status !== "pending") return prev;
        const nextAuditId = (prev.demoAudit[0]?.id ?? 3188) + 1;
        const auditEntry: AuditSample = {
          id: nextAuditId,
          at: now,
          actor: reviewer,
          action: decision,
          subject: `${id} ${target.title}`,
          hash: shortHash(),
        };
        return {
          ...prev,
          demoReviews: prev.demoReviews.map((r) =>
            r.id === id
              ? { ...r, status: decision, decidedBy: reviewer, decisionReason: reason, decidedAt: now }
              : r,
          ),
          demoAudit: [auditEntry, ...prev.demoAudit],
        };
      });
    },
    [],
  );

  const addIngestedSource = useCallback((source: IngestedSource) => {
    let duplicate = false;
    writeState((prev) => {
      const existing = prev.ingestedSources.find((s) => s.sha256 === source.sha256);
      if (existing) {
        duplicate = true;
        const now = new Date().toISOString();
        const nextAuditId = (prev.demoAudit[0]?.id ?? 3188) + 1;
        return {
          ...prev,
          demoAudit: [
            {
              id: nextAuditId,
              at: now,
              actor: "ingestion:bronze",
              action: "unchanged",
              subject: `${source.name} matched Bronze SHA-256 ${source.sha256.slice(0, 8)}`,
              hash: shortHash(),
            },
            ...prev.demoAudit,
          ],
        };
      }
      const now = new Date().toISOString();
      const nextAuditId = (prev.demoAudit[0]?.id ?? 3188) + 1;
      return {
        ...prev,
        ingestedSources: [source, ...prev.ingestedSources],
        demoAudit: [
          {
            id: nextAuditId,
            at: now,
            actor: "ingestion:bronze",
            action: "ingested",
            subject: `${source.name} (${source.rows} rows) written once to Bronze`,
            hash: shortHash(),
          },
          ...prev.demoAudit,
        ],
      };
    });
    return { duplicate };
  }, []);

  const rollbackVersion = useCallback((version: number, actor: string) => {
    writeState((prev) => {
      const now = new Date().toISOString();
      const nextAuditId = (prev.demoAudit[0]?.id ?? 3188) + 1;
      return {
        ...prev,
        versions: prev.versions.map((v) => ({ ...v, current: v.version === version })),
        demoAudit: [
          {
            id: nextAuditId,
            at: now,
            actor,
            action: "rollback",
            subject: `Customers Silver pointed to v${version}`,
            hash: shortHash(),
          },
          ...prev.demoAudit,
        ],
      };
    });
  }, []);

  const resetDemoWorkspace = useCallback(() => {
    writeState(() => SERVER_SNAPSHOT);
  }, []);

  return {
    ...state,
    activeDataset,
    activeStage,
    datasets: DATASETS,
    pendingDemoCount: state.demoReviews.filter((r) => r.status === "pending").length,
    setDemoMode,
    setActiveDatasetId,
    setDensity,
    setDatasetStage,
    proposeDemoReview,
    decideDemoReview,
    addIngestedSource,
    rollbackVersion,
    resetDemoWorkspace,
  };
}
