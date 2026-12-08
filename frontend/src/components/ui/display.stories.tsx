import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { userEvent, within } from "storybook/test";

import { LayerChip } from "@/components/status/layer-chip";
import { GateBadge, ReviewStatusBadge, RiskBadge, StatusBadge } from "@/components/status/status-badge";

import { Badge } from "./badge";
import { Kbd } from "./kbd";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs";
import { Tooltip, TooltipContent, TooltipTrigger } from "./tooltip";

const meta = { title: "Display/Badges, tabs, tooltip" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

function BadgeRow() {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <ReviewStatusBadge status="pending" />
      <ReviewStatusBadge status="approved" />
      <ReviewStatusBadge status="rejected" />
      <ReviewStatusBadge status="auto_approved" />
      <ReviewStatusBadge status="superseded" />
      <RiskBadge risk="high" />
      <RiskBadge risk="low" />
      <GateBadge gate="G6" name="Mapping" />
      <StatusBadge tone="info" label="Running" />
      <Badge variant="outline">Planned · phase 2</Badge>
      <Badge variant="brand">New</Badge>
    </div>
  );
}

export const Badges: Story = { render: () => <BadgeRow /> };

export const BadgeLongText: Story = {
  render: () => (
    <div className="max-w-xs">
      <StatusBadge tone="warning" label="Waiting for the warehouse owner to approve the load" className="max-w-full truncate" />
    </div>
  ),
};

function LayerRow() {
  return (
    <div className="flex gap-3">
      <LayerChip layer="bronze" version={1} />
      <LayerChip layer="silver" version={3} />
      <LayerChip layer="gold" />
    </div>
  );
}

export const LayerChips: Story = { render: () => <LayerRow /> };

function LineTabs() {
  return (
    <Tabs defaultValue="findings" className="max-w-xl">
      <TabsList>
        <TabsTrigger value="findings">Findings</TabsTrigger>
        <TabsTrigger value="rules">Rules</TabsTrigger>
        <TabsTrigger value="history">History</TabsTrigger>
        <TabsTrigger value="settings" disabled>
          Settings
        </TabsTrigger>
      </TabsList>
      <TabsContent value="findings">7 rules failed on Customers v3.</TabsContent>
      <TabsContent value="rules">31 rules, 4 written by you.</TabsContent>
      <TabsContent value="history">8 runs since 24 Nov.</TabsContent>
    </Tabs>
  );
}

export const TabsLine: Story = { render: () => <LineTabs /> };

export const TabsSegmented: Story = {
  render: () => (
    <Tabs defaultValue="chart" className="w-fit">
      <TabsList variant="segmented" aria-label="View as">
        <TabsTrigger value="chart">Chart</TabsTrigger>
        <TabsTrigger value="table">Table</TabsTrigger>
      </TabsList>
    </Tabs>
  ),
};

export const TabsFocus: Story = {
  ...TabsLine,
  play: async () => {
    await userEvent.tab();
  },
};

export const TooltipOpen: Story = {
  render: () => (
    <div className="pt-12">
      <Tooltip>
        <TooltipTrigger asChild>
          <button type="button" className="text-brand underline decoration-dotted underline-offset-4">
            Silver
          </button>
        </TooltipTrigger>
        <TooltipContent>Validated and cleaned data. Each cleaning run makes a new version.</TooltipContent>
      </Tooltip>
    </div>
  ),
  play: async ({ canvasElement }) => {
    await userEvent.hover(within(canvasElement).getByRole("button"));
  },
};

export const Keys: Story = {
  render: () => (
    <span className="inline-flex items-center gap-1.5 text-small text-muted-foreground">
      <Kbd>A</Kbd> approve <Kbd>R</Kbd> reject <Kbd>J</Kbd> next <Kbd>?</Kbd> all shortcuts
    </span>
  ),
};

export const Dark: Story = {
  render: () => (
    <div className="space-y-6">
      <BadgeRow />
      <LayerRow />
      <LineTabs />
    </div>
  ),
  globals: { theme: "dark" },
};
