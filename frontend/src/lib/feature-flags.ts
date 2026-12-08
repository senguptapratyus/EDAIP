/**
 * Which tabs are built. A tab marked "planned" stays in the sidebar, greyed out, and its route
 * shows what it will offer. Flip a tab to "ready" here when its screen ships; nothing else changes.
 */
export const TAB_FLAGS = {
  home: "ready",
  reviews: "ready",
  discover: "planned",
  ingestion: "planned",
  ocr: "planned",
  quality: "planned",
  cleaning: "planned",
  mapping: "planned",
  pipelines: "planned",
  warehouse: "planned",
  reports: "planned",
  chat: "planned",
  audit: "ready",
  settings: "ready",
} as const satisfies Record<string, "ready" | "planned">;

export type TabId = keyof typeof TAB_FLAGS;

/** Product features that are not tabs. */
export const FEATURE_FLAGS = {
  /** Demo mode: loads the Harbour Mutual sample and walks the full path. */
  demoMode: false,
} as const;
