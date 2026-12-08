import {
  Activity,
  BookOpenCheck,
  Boxes,
  ClipboardCheck,
  Compass,
  Database,
  FileScan,
  GitMerge,
  Home,
  type LucideIcon,
  MessagesSquare,
  ScrollText,
  Settings2,
  Sparkles,
  Upload,
  Workflow,
} from "lucide-react";

import { TAB_FLAGS, type TabId } from "./feature-flags";

export type TabStatus = "ready" | "planned";
export type TabGroup = "Overview" | "Prepare data" | "Deliver" | "Govern";

export interface Tab {
  id: TabId;
  label: string;
  href: string;
  icon: LucideIcon;
  group: TabGroup;
  /** Position on the path through the ten stages (1–10); absent for non-stage tabs. */
  stage?: number;
  /** Ready or planned, from lib/feature-flags.ts. */
  status: TabStatus;
  /** Delivery phase that builds this tab. */
  phase: number;
  /** Review gate(s) this stage writes to. */
  gates: string[];
  /** One sentence shown in tooltips, the command menu and the planned page. */
  description: string;
  /** What the page will offer once built (shown on planned pages). */
  plannedFeatures?: string[];
}

type TabDef = Omit<Tab, "status">;

const TAB_DEFS: TabDef[] = [
  {
    id: "home", label: "Home", href: "/", icon: Home, group: "Overview", phase: 0, gates: [],
    description: "Where your data stands, what needs your attention and how the platform is doing.",
  },
  {
    id: "reviews", label: "Review Center", href: "/reviews", icon: ClipboardCheck, group: "Overview",
    phase: 0, gates: ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G10"],
    description: "Every proposal from every stage, waiting for a person or a fixed rule.",
  },
  {
    id: "discover", label: "Discover", href: "/discover", icon: Compass, group: "Prepare data", stage: 1, phase: 6,
    gates: ["G1"],
    description: "Describe a topic and find open data about it.",
    plannedFeatures: ["Topic search across 2–3 open-data connectors", "robots.txt and rate limits respected",
      "Licence recorded for every source; forbidden sources skipped", "Personal data flagged before collection"],
  },
  {
    id: "ingestion", label: "Ingest", href: "/ingestion", icon: Upload, group: "Prepare data", stage: 2, phase: 1,
    gates: ["G2"],
    description: "Bring files and database tables into the raw (Bronze) layer.",
    plannedFeatures: ["CSV, Excel, JSON, Parquet and database tables", "Checksums and source metadata",
      "Raw copies are never changed", "Re-running an import leaves Bronze untouched"],
  },
  {
    id: "ocr", label: "Read scans", href: "/ocr", icon: FileScan, group: "Prepare data", stage: 3, phase: 6,
    gates: ["G3"],
    description: "Read scanned documents (OCR) and check uncertain values.",
    plannedFeatures: ["PaddleOCR with Tesseract fallback", "Fields below 0.80 confidence go to review",
      "Side-by-side correction view"],
  },
  {
    id: "quality", label: "Quality", href: "/quality", icon: BookOpenCheck, group: "Prepare data", stage: 4, phase: 2,
    gates: ["G5"],
    description: "Assess data quality across six dimensions without changing the data.",
    plannedFeatures: ["Completeness, validity, uniqueness, consistency, accuracy, timeliness",
      "Your own rules in plain English", "Every finding with its affected rows", "Custom assessment settings"],
  },
  {
    id: "cleaning", label: "Cleaning", href: "/cleaning", icon: Sparkles, group: "Prepare data", stage: 5, phase: 3,
    gates: ["G5"],
    description: "Approve proposed fixes; each run makes a new Silver version.",
    plannedFeatures: ["14 built-in cleaning rules or your own", "Every change reviewed before it is applied",
      "New version per run, with rollback", "Export any version as CSV, Excel or Parquet"],
  },
  {
    id: "mapping", label: "Mapping", href: "/mapping", icon: GitMerge, group: "Prepare data", stage: 6, phase: 4,
    gates: ["G6"],
    description: "Match source columns to the target schema.",
    plannedFeatures: ["Scores from data, name and table similarity",
      "Auto-approve only at 0.90 or above; the rest reviewed", "Alternatives ranked for each column"],
  },
  {
    id: "pipelines", label: "Pipelines", href: "/pipelines", icon: Workflow, group: "Prepare data", stage: 7, phase: 4,
    gates: ["G6"],
    description: "Combine sources with YAML pipelines, dry runs and reconciliation.",
    plannedFeatures: ["YAML pipeline definitions", "Dry run before every real run", "Row counts reconciled"],
  },
  {
    id: "warehouse", label: "Warehouse", href: "/warehouse", icon: Database, group: "Deliver", stage: 8, phase: 5,
    gates: ["G7"],
    description: "Load Gold data into PostgreSQL or MySQL after approval.",
    plannedFeatures: ["Connection test before loading", "Credentials encrypted at rest",
      "Load after approval", "Loaded counts checked"],
  },
  {
    id: "reports", label: "Reports & dashboards", href: "/reports", icon: ScrollText, group: "Deliver", stage: 9,
    phase: 7, gates: ["G8", "G9"],
    description: "Reports and dashboards on Gold data; every number from a stored query.",
    plannedFeatures: ["Every number traced to a stored query", "A checker rejects unsupported numbers",
      "Dashboard builder with live preview", "Export bundle"],
  },
  {
    id: "chat", label: "Chat", href: "/chat", icon: MessagesSquare, group: "Deliver", stage: 10, phase: 8,
    gates: ["G10"],
    description: "Ask questions about the analysed data.",
    plannedFeatures: ["Answers only from Gold tables", "Read-only SQL, checked before it runs",
      "Change requests become review proposals", "Out-of-scope questions refused"],
  },
  {
    id: "audit", label: "Audit log", href: "/audit", icon: Activity, group: "Govern", phase: 0, gates: [],
    description: "Append-only record of every decision and change, with a tamper check.",
  },
  {
    id: "settings", label: "Settings", href: "/settings", icon: Settings2, group: "Govern", phase: 0, gates: [],
    description: "System health, LLM status, thresholds, gates and your preferences.",
  },
];

export const TABS: Tab[] = TAB_DEFS.map((t) => ({ ...t, status: TAB_FLAGS[t.id] }));

/** The ten stages in path order. */
export const STAGE_TABS: Tab[] = TABS.filter((t) => t.stage !== undefined).sort((a, b) => a.stage! - b.stage!);

export const DESIGN_SYSTEM_TAB = {
  id: "design-system", label: "Design system", href: "/design-system", icon: Boxes,
} as const;

export const GROUPS: TabGroup[] = ["Overview", "Prepare data", "Deliver", "Govern"];

export function tabById(id: TabId): Tab {
  const tab = TABS.find((t) => t.id === id);
  if (!tab) throw new Error(`unknown tab ${id}`);
  return tab;
}

export function tabForPath(pathname: string): Tab | undefined {
  if (pathname === "/") return TABS[0];
  return TABS.find((t) => t.href !== "/" && (pathname === t.href || pathname.startsWith(`${t.href}/`)));
}

/** The stage after this one, for the "Next: …" control on stage pages. */
export function nextStage(id: TabId): Tab | undefined {
  const i = STAGE_TABS.findIndex((t) => t.id === id);
  return i >= 0 ? STAGE_TABS[i + 1] : undefined;
}
