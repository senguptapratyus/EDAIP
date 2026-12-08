import {
  Activity,
  BookOpenCheck,
  Boxes,
  ClipboardCheck,
  Compass,
  Database,
  FileScan,
  FileSpreadsheet,
  GitMerge,
  Home,
  LayoutDashboard,
  type LucideIcon,
  MessagesSquare,
  ScrollText,
  Settings2,
  Sparkles,
  Upload,
  Workflow,
} from "lucide-react";

export type TabStatus = "ready" | "planned";

export interface Tab {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  group: "Overview" | "Collect" | "Prepare" | "Deliver" | "Govern";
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

export const TABS: Tab[] = [
  {
    id: "home", label: "Home", href: "/", icon: Home, group: "Overview", status: "ready", phase: 0, gates: [],
    description: "Where your data stands, what needs your attention and how the platform is doing.",
  },
  {
    id: "discover", label: "Discover", href: "/discover", icon: Compass, group: "Collect", status: "planned", phase: 6,
    gates: ["G1"],
    description: "Describe a topic and find open data about it.",
    plannedFeatures: ["Topic search across 2–3 open-data connectors", "robots.txt and rate limits respected",
      "Licence recorded for every source; forbidden sources skipped", "Personal data flagged before collection"],
  },
  {
    id: "ingestion", label: "Ingestion", href: "/ingestion", icon: Upload, group: "Collect", status: "planned",
    phase: 1, gates: ["G2"],
    description: "Bring files and database tables into the raw (Bronze) layer.",
    plannedFeatures: ["CSV, Excel, JSON, Parquet and database tables", "Checksums and source metadata",
      "Raw copies are never changed", "Re-running an import leaves Bronze untouched"],
  },
  {
    id: "ocr", label: "OCR", href: "/ocr", icon: FileScan, group: "Collect", status: "planned", phase: 6,
    gates: ["G3"],
    description: "Read scanned documents and check uncertain values.",
    plannedFeatures: ["PaddleOCR with Tesseract fallback", "Fields below 0.80 confidence go to review",
      "Side-by-side correction view"],
  },
  {
    id: "conversion", label: "Conversion", href: "/conversion", icon: FileSpreadsheet, group: "Collect",
    status: "planned", phase: 3, gates: [],
    description: "Convert any dataset version to CSV, Excel or Parquet.",
    plannedFeatures: ["Export any Silver version", "CSV, XLSX and Parquet", "Checksums on every export"],
  },
  {
    id: "quality", label: "Quality", href: "/quality", icon: BookOpenCheck, group: "Prepare", status: "planned",
    phase: 2, gates: ["G4"],
    description: "Assess data quality across six dimensions without changing the data.",
    plannedFeatures: ["Completeness, validity, uniqueness, consistency, accuracy, timeliness",
      "Your own rules in plain English", "Every finding with its affected rows", "Custom assessment settings"],
  },
  {
    id: "cleaning", label: "Cleaning", href: "/cleaning", icon: Sparkles, group: "Prepare", status: "planned",
    phase: 3, gates: ["G5"],
    description: "Approve proposed fixes; each run makes a new Silver version.",
    plannedFeatures: ["14 built-in cleaning rules or your own", "Every change reviewed before it is applied",
      "New version per run, with rollback", "Blocked while reviews are pending"],
  },
  {
    id: "mapping", label: "Mapping", href: "/mapping", icon: GitMerge, group: "Prepare", status: "planned", phase: 4,
    gates: ["G6"],
    description: "Match source columns to the canonical schema.",
    plannedFeatures: ["IntelliMap scoring: data, name and table similarity",
      "Auto-approve only at 0.90 or above; the rest reviewed", "Alternatives ranked for each column"],
  },
  {
    id: "pipelines", label: "Pipelines", href: "/pipelines", icon: Workflow, group: "Prepare", status: "planned",
    phase: 4, gates: ["G7"],
    description: "Combine sources with YAML pipelines, dry runs and reconciliation.",
    plannedFeatures: ["YAML pipeline definitions", "Dry run before every real run", "Row counts reconciled"],
  },
  {
    id: "warehouse", label: "Warehouse", href: "/warehouse", icon: Database, group: "Deliver", status: "planned",
    phase: 5, gates: ["G8"],
    description: "Load Gold data into PostgreSQL or MySQL after approval.",
    plannedFeatures: ["Connection test before loading", "Credentials encrypted at rest",
      "One-click load after approval", "Loaded counts checked"],
  },
  {
    id: "reports", label: "Reports", href: "/reports", icon: ScrollText, group: "Deliver", status: "planned",
    phase: 7, gates: ["G9"],
    description: "Reports whose numbers come only from stored queries.",
    plannedFeatures: ["Every number traced to a stored query", "A checker rejects unsupported numbers",
      "Export bundle"],
  },
  {
    id: "dashboard", label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, group: "Deliver",
    status: "planned", phase: 7, gates: ["G9"],
    description: "Build dashboards on Gold data with a live preview.",
    plannedFeatures: ["Live preview while you build", "Charts read Gold tables only", "Export for sharing"],
  },
  {
    id: "chat", label: "Chat", href: "/chat", icon: MessagesSquare, group: "Deliver", status: "planned", phase: 8,
    gates: ["G10"],
    description: "Ask questions about the analysed data.",
    plannedFeatures: ["Answers only from Gold tables", "Read-only SQL, checked before it runs",
      "Change requests become review proposals", "Out-of-scope questions politely refused"],
  },
  {
    id: "reviews", label: "Review Center", href: "/reviews", icon: ClipboardCheck, group: "Govern", status: "ready",
    phase: 0, gates: ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G10"],
    description: "Every proposal from every stage, waiting for a person or a fixed rule.",
  },
  {
    id: "audit", label: "Audit Log", href: "/audit", icon: Activity, group: "Govern", status: "ready", phase: 0,
    gates: [],
    description: "Append-only record of every decision and change, with tamper check.",
  },
  {
    id: "admin", label: "Admin", href: "/admin", icon: Settings2, group: "Govern", status: "ready", phase: 0,
    gates: [],
    description: "System health, LLM status, thresholds, gates and your preferences.",
  },
];

export const DESIGN_SYSTEM_TAB = {
  id: "design-system", label: "Design system", href: "/design-system", icon: Boxes,
} as const;

export const GROUPS: Tab["group"][] = ["Overview", "Collect", "Prepare", "Deliver", "Govern"];

export function tabById(id: string): Tab {
  const tab = TABS.find((t) => t.id === id);
  if (!tab) throw new Error(`unknown tab ${id}`);
  return tab;
}

export function tabForPath(pathname: string): Tab | undefined {
  if (pathname === "/") return TABS[0];
  return TABS.find((t) => t.href !== "/" && (pathname === t.href || pathname.startsWith(`${t.href}/`)));
}
