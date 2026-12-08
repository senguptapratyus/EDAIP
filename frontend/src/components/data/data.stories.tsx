import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import { StatusBadge } from "@/components/status/status-badge";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { TableSkeleton } from "@/components/feedback/states";
import { formatInt } from "@/lib/format";
import {
  CHAT_SAMPLE,
  CUSTOMER_COLUMNS,
  CUSTOMERS_AFTER,
  CUSTOMERS_BEFORE,
  FAILED_RULES,
  type FailedRule,
  MAPPING_THRESHOLD,
  MAPPINGS,
  type MappingRow,
} from "@/lib/sample/harbour-mutual";

import { DataTable, type TableColumn } from "./data-table";
import { DiffViewer } from "./diff-viewer";
import { SqlBlock } from "./sql-block";

const meta = { title: "Data/Table, diff, SQL" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

const SEVERITY = {
  high: { tone: "danger", label: "High" },
  medium: { tone: "warning", label: "Medium" },
  low: { tone: "neutral", label: "Low" },
} as const;

const RULES: TableColumn<FailedRule>[] = [
  { accessorKey: "rule", header: "Rule" },
  { accessorKey: "column", header: "Column", cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span> },
  {
    accessorKey: "severity",
    header: "Severity",
    cell: (c) => {
      const s = SEVERITY[c.getValue() as FailedRule["severity"]];
      return <StatusBadge tone={s.tone} label={s.label} />;
    },
  },
  { accessorKey: "failedRows", header: "Failed rows", meta: { numeric: true }, cell: (c) => formatInt(c.getValue() as number) },
];

const MAPS: TableColumn<MappingRow>[] = [
  { accessorKey: "source", header: "Source column", cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span> },
  { accessorKey: "target", header: "Proposed target", cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span> },
  { accessorKey: "confidence", header: "Confidence", cell: (c) => <ConfidenceMeter value={c.getValue() as number} threshold={MAPPING_THRESHOLD} /> },
];

export const Table: Story = {
  render: () => <DataTable caption="Failed rules" columns={RULES} data={FAILED_RULES} toolbar="7 rules failed · Customers Silver v3" />,
};
export const TableCompact: Story = {
  render: () => <DataTable caption="Mappings" columns={MAPS} data={MAPPINGS} density="compact" />,
};
export const TableEmpty: Story = {
  render: () => (
    <DataTable caption="Failed rules" columns={RULES} data={[]} toolbar="No rules failed" empty="Every rule passed on Customers v3." />
  ),
};
export const TableLoading: Story = { render: () => <TableSkeleton rows={5} columns={4} /> };
export const TableLongText: Story = {
  render: () => (
    <DataTable
      caption="Failed rules"
      columns={RULES}
      data={[
        {
          ...FAILED_RULES[0],
          rule: "Email address is well formed, has a domain with at least one dot, and is not a role mailbox such as info@ or admin@",
        },
        ...FAILED_RULES.slice(1, 3),
      ]}
    />
  ),
};
export const TableDark: Story = { ...Table, globals: { theme: "dark" } };

export const Diff: Story = {
  render: () => (
    <DiffViewer before={CUSTOMERS_BEFORE} after={CUSTOMERS_AFTER} columns={CUSTOMER_COLUMNS} keyColumn="customer_id" caption="Customers v3 → v4" />
  ),
};
export const DiffNoChanges: Story = {
  render: () => (
    <DiffViewer before={CUSTOMERS_BEFORE.slice(0, 1)} after={CUSTOMERS_AFTER.slice(0, 1)} columns={CUSTOMER_COLUMNS} keyColumn="customer_id" />
  ),
};
export const DiffDark: Story = { ...Diff, globals: { theme: "dark" } };

export const Sql: Story = { render: () => <SqlBlock sql={CHAT_SAMPLE.sql} /> };
export const SqlCollapsed: Story = { render: () => <SqlBlock sql={CHAT_SAMPLE.sql} collapsible defaultOpen={false} /> };
export const SqlNotValidated: Story = {
  render: () => <SqlBlock sql={"-- Stored query q_active_by_product\n" + CHAT_SAMPLE.sql} validated={false} title="Stored query" />,
};
export const SqlLong: Story = {
  render: () => (
    <div className="max-w-xl">
      <SqlBlock
        sql={`SELECT c.customer_id, c.full_name, p.policy_number, p.product_code, p.annual_premium, cl.claim_id, cl.claim_status, cl.loss_date
FROM gold.customers c JOIN gold.policies p ON p.customer_id = c.customer_id LEFT JOIN gold.claims cl ON cl.policy_number = p.policy_number
WHERE p.status = 'active' AND cl.loss_date >= DATE '2026-01-01'
ORDER BY cl.loss_date DESC
LIMIT 100;`}
      />
    </div>
  ),
};
export const SqlDark: Story = { ...Sql, globals: { theme: "dark" } };
