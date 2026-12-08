/**
 * Harbour Mutual: the one sample story used on every screen, Storybook and the design-system page.
 *
 * Harbour Mutual is a fictional insurer moving customer, policy and claim records from a legacy
 * system (LEG_*) to a new one (LP_*). Everything here is fake. The mapping scores are the real
 * output of the bundled model on the fake fixtures (tests/characterisation/mapping/golden), and the
 * messy customer rows mirror tests/fixtures/dq/customers_messy.csv, so screens show what the engine
 * actually produces rather than invented numbers.
 */

export type Layer = "bronze" | "silver" | "gold";

export interface DatasetSummary {
  id: string;
  name: string;
  table: string;
  layer: Layer;
  version: number;
  rows: number;
  columns: number;
  source: string;
  updatedAt: string; // ISO
  qualityScore: number | null; // 0..100
}

export const DATASETS: DatasetSummary[] = [
  { id: "ds-cust", name: "Customers", table: "LEG_CUSTOMER", layer: "silver", version: 3, rows: 48_212, columns: 11,
    source: "legacy_core.customers (PostgreSQL)", updatedAt: "2026-12-08T07:42:00Z", qualityScore: 87.4 },
  { id: "ds-pol", name: "Policies", table: "LEG_POLICY", layer: "silver", version: 2, rows: 61_905, columns: 9,
    source: "legacy_core.policies (PostgreSQL)", updatedAt: "2026-12-08T07:44:00Z", qualityScore: 91.2 },
  { id: "ds-clm", name: "Claims", table: "LEG_CLAIM", layer: "bronze", version: 1, rows: 12_384, columns: 8,
    source: "claims_export_2026-11.xlsx", updatedAt: "2026-12-07T16:05:00Z", qualityScore: 72.9 },
  { id: "ds-agt", name: "Agents", table: "LEG_AGENT", layer: "bronze", version: 1, rows: 0, columns: 3,
    source: "agents_template.csv (headers only)", updatedAt: "2026-12-07T16:06:00Z", qualityScore: null },
  { id: "ds-flood", name: "Flood risk areas", table: "flood_risk_areas", layer: "gold", version: 1, rows: 3_418, columns: 7,
    source: "Government open data portal (Open Government Licence)", updatedAt: "2026-12-06T09:30:00Z", qualityScore: 96.1 },
];

export const CURRENT_DATASET = DATASETS[0];

/* ---------------------------------------------------------------------------------------------
   Quality assessment of Customers v3 (six dimensions, scores 0..100)
   --------------------------------------------------------------------------------------------- */

export const QUALITY_DIMENSIONS = [
  { id: "completeness", label: "Completeness", score: 94.1, description: "Required values are present." },
  { id: "validity", label: "Validity", score: 81.6, description: "Values match their expected format." },
  { id: "uniqueness", label: "Uniqueness", score: 98.9, description: "No duplicate records." },
  { id: "consistency", label: "Consistency", score: 86.3, description: "The same fact is written the same way." },
  { id: "accuracy", label: "Accuracy", score: 83.0, description: "Values fall within plausible ranges." },
  { id: "timeliness", label: "Timeliness", score: 80.5, description: "Records were updated recently enough." },
] as const;

export const QUALITY_OVERALL = 87.4;
export const QUALITY_PREVIOUS = 79.8;

/** Overall score for the last eight assessment runs (oldest first). */
export const QUALITY_TREND = [
  { run: "2026-11-24", score: 71.2 },
  { run: "2026-11-26", score: 72.5 },
  { run: "2026-11-28", score: 74.0 },
  { run: "2026-11-30", score: 73.6 },
  { run: "2026-12-02", score: 76.9 },
  { run: "2026-12-04", score: 79.8 },
  { run: "2026-12-06", score: 84.7 },
  { run: "2026-12-08", score: 87.4 },
];

export interface FailedRule {
  id: string;
  rule: string;
  column: string;
  dimension: (typeof QUALITY_DIMENSIONS)[number]["id"];
  failedRows: number;
  severity: "high" | "medium" | "low";
  /** Failed rows in each of the last eight runs (oldest first). */
  history: number[];
}

export const FAILED_RULES: FailedRule[] = [
  { id: "r-email", rule: "Email address is well formed", column: "email", dimension: "validity", failedRows: 2_184,
    severity: "high", history: [5120, 4980, 4702, 4655, 3890, 3104, 2511, 2184] },
  { id: "r-phone", rule: "Phone number has a country code", column: "phone", dimension: "consistency", failedRows: 1_907,
    severity: "medium", history: [2400, 2390, 2350, 2310, 2205, 2060, 1950, 1907] },
  { id: "r-dob", rule: "Date of birth is before signup date", column: "signup_date", dimension: "accuracy", failedRows: 611,
    severity: "high", history: [640, 640, 633, 629, 628, 620, 615, 611] },
  { id: "r-post", rule: "Postcode keeps its leading zero", column: "postcode", dimension: "validity", failedRows: 428,
    severity: "medium", history: [910, 905, 880, 870, 702, 520, 450, 428] },
  { id: "r-status", rule: "Status is one of active, inactive, closed", column: "status", dimension: "consistency",
    failedRows: 236, severity: "low", history: [1820, 1790, 1200, 1100, 690, 410, 260, 236] },
  { id: "r-dup", rule: "Customer ID is unique", column: "customer_id", dimension: "uniqueness", failedRows: 52,
    severity: "high", history: [61, 61, 60, 58, 55, 54, 52, 52] },
  { id: "r-upd", rule: "Updated in the last 24 months", column: "updated_at", dimension: "timeliness", failedRows: 9_402,
    severity: "low", history: [9390, 9391, 9395, 9396, 9398, 9400, 9401, 9402] },
];

/* ---------------------------------------------------------------------------------------------
   Messy customer rows and the cleaning proposal (before/after), from the DQ fixture
   --------------------------------------------------------------------------------------------- */

export interface CustomerRow {
  customer_id: string;
  name: string;
  email: string;
  phone: string;
  signup_date: string;
  status: string;
  postcode: string;
}

export const CUSTOMERS_BEFORE: CustomerRow[] = [
  { customer_id: "1001", name: "Alice Martin", email: "alice.martin@example.com", phone: "+44 20 7946 0001",
    signup_date: "2024-01-15", status: "active", postcode: "01234" },
  { customer_id: "1002", name: "  bob   stone ", email: "BOB.STONE@EXAMPLE.COM", phone: "(020) 7946-0002",
    signup_date: "15/01/2024", status: "Active", postcode: "02345" },
  { customer_id: "1003", name: "\"Carla Diaz\"", email: "mailto:carla@example.net", phone: "020 7946 0003",
    signup_date: "2024/02/01", status: "ACTIVE ", postcode: "03456" },
  { customer_id: "1004", name: "Dan ‘Danny’ Oster", email: "dan@example", phone: "+1-202-555-0104",
    signup_date: "03.02.2024", status: "inactive", postcode: "04567" },
  { customer_id: "1005", name: "Eun-ji Park", email: "eunji.park@example.kr", phone: "+82 2 3140 0105",
    signup_date: "2024-02-19", status: "active", postcode: "4567" },
  { customer_id: "1006", name: "Tomás Ó Briain", email: "tomas.obriain@example.ie", phone: "01 555 0106",
    signup_date: "2024-03-02", status: "Closed", postcode: "D02 X285" },
];

export const CUSTOMERS_AFTER: CustomerRow[] = [
  { ...CUSTOMERS_BEFORE[0] },
  { customer_id: "1002", name: "Bob Stone", email: "bob.stone@example.com", phone: "+44 20 7946 0002",
    signup_date: "2024-01-15", status: "active", postcode: "02345" },
  { customer_id: "1003", name: "Carla Diaz", email: "carla@example.net", phone: "+44 20 7946 0003",
    signup_date: "2024-02-01", status: "active", postcode: "03456" },
  { customer_id: "1004", name: "Dan 'Danny' Oster", email: "dan@example", phone: "+1 202 555 0104",
    signup_date: "2024-02-03", status: "inactive", postcode: "04567" },
  { ...CUSTOMERS_BEFORE[4] },
  { customer_id: "1006", name: "Tomás Ó Briain", email: "tomas.obriain@example.ie", phone: "+353 1 555 0106",
    signup_date: "2024-03-02", status: "closed", postcode: "D02 X285" },
];

export const CUSTOMER_COLUMNS: (keyof CustomerRow)[] = [
  "customer_id", "name", "email", "phone", "signup_date", "status", "postcode",
];

/* ---------------------------------------------------------------------------------------------
   Column mappings LEG_* → LP_* (real scores from the bundled model on the fake fixtures)
   --------------------------------------------------------------------------------------------- */

export interface MappingRow {
  source: string;
  target: string;
  confidence: number;
  ml: number | null;
  name: number;
  correct: boolean;
}

export const MAPPINGS: MappingRow[] = [
  { source: "LEG_CLAIM.CLM_STAT", target: "LP_CLAIM.claim_status", confidence: 0.843, ml: 0.958, name: 0.473, correct: true },
  { source: "LEG_POLICY.CUST_ID", target: "LP_POLICY.customer_id", confidence: 0.837, ml: 0.902, name: 0.582, correct: true },
  { source: "LEG_POLICY.PROD_CD", target: "LP_POLICY.product_code", confidence: 0.823, ml: 0.958, name: 0.393, correct: true },
  { source: "LEG_CUSTOMER.STATUS_CD", target: "LP_CUSTOMER.status", confidence: 0.787, ml: 0.78, name: 0.674, correct: true },
  { source: "LEG_CLAIM.CLM_ID", target: "LP_CLAIM.claim_id", confidence: 0.595, ml: 0.486, name: 0.616, correct: true },
  { source: "LEG_CUSTOMER.CUST_ID", target: "LP_CUSTOMER.customer_id", confidence: 0.587, ml: 0.486, name: 0.582, correct: true },
  { source: "LEG_POLICY.PREM_AMT", target: "LP_POLICY.annual_premium", confidence: 0.507, ml: 0.495, name: 0.239, correct: true },
  { source: "LEG_CUSTOMER.EMAIL_ADDR", target: "LP_CUSTOMER.email_address", confidence: 0.422, ml: 0.168, name: 0.685, correct: true },
  { source: "LEG_CLAIM.POL_NO", target: "LP_POLICY.policy_number", confidence: 0.402, ml: 0.535, name: 0.278, correct: false },
  { source: "LEG_CUSTOMER.CUST_NM", target: "LP_CUSTOMER.full_name", confidence: 0.326, ml: 0.21, name: 0.2, correct: true },
  { source: "LEG_CLAIM.CLM_TXT", target: "LP_CLAIM.claim_status", confidence: 0.224, ml: 0.004, name: 0.285, correct: false },
];

export const MAPPING_THRESHOLD = 0.9;

/* ---------------------------------------------------------------------------------------------
   Review queue and audit log
   --------------------------------------------------------------------------------------------- */

export interface ReviewSample {
  id: string;
  gate: string;
  title: string;
  dataset: string;
  rows: number;
  confidence: number | null;
  risk: "low" | "high";
  reason: string;
  proposer: string;
  createdAt: string;
}

export const REVIEW_QUEUE: ReviewSample[] = [
  { id: "rv-1042", gate: "G5", title: "Lower-case and trim email addresses", dataset: "Customers v3", rows: 2_184,
    confidence: null, risk: "low", reason: "Rule email.normalise matched 2,184 rows.", proposer: "rule:edaip_dq",
    createdAt: "2026-12-08T07:43:10Z" },
  { id: "rv-1043", gate: "G5", title: "Drop 52 duplicate customers (keep first)", dataset: "Customers v3", rows: 52,
    confidence: null, risk: "high", reason: "Same customer_id appears more than once.", proposer: "rule:edaip_dq",
    createdAt: "2026-12-08T07:43:12Z" },
  { id: "rv-1051", gate: "G6", title: "Map LEG_CLAIM.CLM_STAT → LP_CLAIM.claim_status", dataset: "Claims v1", rows: 12_384,
    confidence: 0.843, risk: "low", reason: "Model 0.96, name similarity 0.47.", proposer: "model:edaip_mapping",
    createdAt: "2026-12-08T07:50:02Z" },
  { id: "rv-1052", gate: "G6", title: "Map LEG_CLAIM.POL_NO → LP_POLICY.policy_number", dataset: "Claims v1", rows: 12_384,
    confidence: 0.402, risk: "low", reason: "Right column name, different table.", proposer: "model:edaip_mapping",
    createdAt: "2026-12-08T07:50:02Z" },
  { id: "rv-1060", gate: "G7", title: "Load Gold policies to the analytics warehouse", dataset: "Policies v2", rows: 61_905,
    confidence: null, risk: "high", reason: "Connection test passed 2026-12-08 07:55.", proposer: "user:a.okafor",
    createdAt: "2026-12-08T07:56:40Z" },
];

export interface AuditSample {
  id: number;
  at: string;
  actor: string;
  action: string;
  subject: string;
  hash: string;
}

export const AUDIT_LOG: AuditSample[] = [
  { id: 3188, at: "2026-12-08T07:58:12Z", actor: "Priya Raman", action: "approved", subject: "rv-1039 Trim customer names", hash: "9f3c1a7e" },
  { id: 3187, at: "2026-12-08T07:56:40Z", actor: "Adaeze Okafor", action: "proposed", subject: "rv-1060 Load Gold policies", hash: "41b0de92" },
  { id: 3186, at: "2026-12-08T07:50:02Z", actor: "model:edaip_mapping", action: "proposed", subject: "23 column mappings (G6)", hash: "c7a24f15" },
  { id: 3185, at: "2026-12-08T07:43:12Z", actor: "rule:edaip_dq", action: "proposed", subject: "9 cleaning actions (G5)", hash: "0e9d6b3c" },
  { id: 3184, at: "2026-12-08T07:42:00Z", actor: "Mateus Silva", action: "created", subject: "Customers Silver v3", hash: "b25f80aa" },
];

/* ---------------------------------------------------------------------------------------------
   Pipeline: the ten stages and where Customers is
   --------------------------------------------------------------------------------------------- */

export const STAGES = [
  { id: "discover", label: "Discover", gate: "G1" },
  { id: "ingest", label: "Ingest", gate: "G2" },
  { id: "ocr", label: "Read scans", gate: "G3" },
  { id: "quality", label: "Quality", gate: "G5" },
  { id: "cleaning", label: "Cleaning", gate: "G5" },
  { id: "mapping", label: "Mapping", gate: "G6" },
  { id: "pipelines", label: "Pipelines", gate: "G6" },
  { id: "warehouse", label: "Warehouse", gate: "G7" },
  { id: "reports", label: "Reports", gate: "G8–G9" },
  { id: "chat", label: "Chat", gate: "G10" },
] as const;

export type StageId = (typeof STAGES)[number]["id"];

/** Customers v3: quality assessed, cleaning proposals waiting for review. */
export const CUSTOMERS_PROGRESS: { done: StageId[]; current: StageId; skipped: StageId[] } = {
  done: ["discover", "ingest", "quality"],
  current: "cleaning",
  skipped: ["ocr"],
};

/* ---------------------------------------------------------------------------------------------
   Chat: one grounded answer
   --------------------------------------------------------------------------------------------- */

export const CHAT_SAMPLE = {
  question: "How many active policies does each product have?",
  answer:
    "Motor has the most active policies (24,118), followed by Home (19,402) and Travel (6,377). " +
    "Figures come from the Gold table gold.policies, refreshed 2026-12-08 07:44.",
  sql: `SELECT product_code, COUNT(*) AS active_policies
FROM gold.policies
WHERE status = 'active'
GROUP BY product_code
ORDER BY active_policies DESC
LIMIT 100;`,
  rows: [
    { product_code: "MOTOR", active_policies: 24_118 },
    { product_code: "HOME", active_policies: 19_402 },
    { product_code: "TRAVEL", active_policies: 6_377 },
    { product_code: "PET", active_policies: 2_051 },
  ],
};

export const PEOPLE = ["Priya Raman", "Adaeze Okafor", "Mateus Silva", "Hana Kobayashi", "Lars Eriksen"];
