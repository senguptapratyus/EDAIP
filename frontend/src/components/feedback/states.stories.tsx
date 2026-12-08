import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { Inbox } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Stepper, type StepStatus } from "@/components/ui/stepper";
import { STAGES } from "@/lib/sample/harbour-mutual";

import {
  ChartSkeleton,
  EmptyState,
  ErrorState,
  ListSkeleton,
  NoPermissionState,
  OfflineState,
  PageHeader,
  TableSkeleton,
} from "./states";

const meta = { title: "Feedback/States and stepper" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

export const Empty: Story = {
  render: () => (
    <EmptyState
      icon={Inbox}
      title="No findings yet"
      description="Run an assessment on Customers v3 to see which rules fail and on how many rows. Nothing in the data changes."
      action={<Button>Run assessment</Button>}
    />
  ),
};
export const Error: Story = {
  render: () => (
    <ErrorState
      title="The assessment did not finish"
      error="Column 'signup_date' could not be read as a date in 611 rows."
      hint="Open the column settings and choose the date format, then run it again."
      onRetry={() => undefined}
    />
  ),
};
export const NoPermission: Story = { render: () => <NoPermissionState what="warehouse credentials" owner="Adaeze Okafor" /> };
export const Offline: Story = { render: () => <OfflineState onRetry={() => undefined} /> };
export const Skeletons: Story = {
  render: () => (
    <div className="grid gap-4 md:grid-cols-2">
      <TableSkeleton rows={4} />
      <ChartSkeleton height={160} />
      <ListSkeleton rows={3} />
    </div>
  ),
};
export const Header: Story = {
  render: () => (
    <PageHeader
      eyebrow="Stage 4 of 10 · gate G5"
      title="Quality"
      description="Assess data quality across six dimensions without changing the data."
      actions={<Button>Run assessment</Button>}
    />
  ),
};
export const HeaderLongText: Story = {
  render: () => (
    <PageHeader
      eyebrow="Stage 9 of 10 · gates G8, G9"
      title="Reports and dashboards for Harbour Mutual claims, policies and customer quality"
      description="Reports and dashboards on Gold data; every number comes from a stored query and is checked before publication, so nothing in a report is calculated by the language model."
      actions={<Button>Publish report</Button>}
    />
  ),
};

const steps = (done: number) =>
  STAGES.map((s, i) => ({
    id: s.id,
    label: s.label,
    hint: s.gate,
    status: (s.id === "ocr" ? "skipped" : i < done ? "done" : i === done ? "current" : "upcoming") as StepStatus,
  }));

export const StepperDefault: Story = { render: () => <Stepper steps={steps(4)} /> };
export const StepperCurrentLabelOnly: Story = {
  render: () => (
    <div className="max-w-md">
      <Stepper steps={steps(4)} labels="current" />
    </div>
  ),
};
export const StepperAllDone: Story = { render: () => <Stepper steps={steps(10)} /> };
export const StepperNarrow: Story = {
  name: "Stepper: narrow (labels wrap)",
  render: () => (
    <div className="max-w-sm">
      <Stepper steps={steps(4)} />
    </div>
  ),
};
export const Dark: Story = {
  render: () => (
    <div className="space-y-6">
      <Stepper steps={steps(4)} />
      <EmptyState icon={Inbox} title="No findings yet" description="Run an assessment to see results." />
      <ErrorState title="The assessment did not finish" error="Timeout after 120 s." onRetry={() => undefined} />
      <OfflineState />
    </div>
  ),
  globals: { theme: "dark" },
};
