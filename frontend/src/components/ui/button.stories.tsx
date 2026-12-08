import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { Check, Download, Loader2, Search, Trash2 } from "lucide-react";
import { expect, userEvent, within } from "storybook/test";

import { Button } from "./button";

const meta = {
  title: "Controls/Button",
  component: Button,
  args: { children: "Approve", variant: "default", size: "default" },
  argTypes: {
    variant: { control: "select", options: ["default", "outline", "secondary", "ghost", "danger", "link"] },
    size: { control: "select", options: ["xs", "sm", "default", "lg", "icon"] },
  },
} satisfies Meta<typeof Button>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};

export const Variants: Story = {
  render: () => (
    <div className="flex flex-wrap items-center gap-2">
      <Button>
        <Check aria-hidden /> Approve
      </Button>
      <Button variant="outline">
        <Download aria-hidden /> Export
      </Button>
      <Button variant="secondary">Compare versions</Button>
      <Button variant="ghost">Skip</Button>
      <Button variant="danger">
        <Trash2 aria-hidden /> Drop 52 rows
      </Button>
      <Button variant="link">View affected rows</Button>
    </div>
  ),
};

export const Sizes: Story = {
  render: () => (
    <div className="flex items-center gap-2">
      <Button size="xs">Extra small</Button>
      <Button size="sm">Small</Button>
      <Button>Default</Button>
      <Button size="lg">Large</Button>
      <Button size="icon" variant="outline" aria-label="Search">
        <Search aria-hidden />
      </Button>
    </div>
  ),
};

export const Hover: Story = {
  args: { variant: "outline", children: "Export" },
  play: async ({ canvasElement }) => {
    await userEvent.hover(within(canvasElement).getByRole("button"));
  },
};

export const Focus: Story = {
  play: async ({ canvasElement }) => {
    await userEvent.tab();
    await expect(within(canvasElement).getByRole("button")).toHaveFocus();
  },
};

export const Disabled: Story = { args: { disabled: true } };

export const Loading: Story = {
  render: () => (
    <Button disabled aria-busy>
      <Loader2 aria-hidden className="motion-safe:animate-spin" /> Approving…
    </Button>
  ),
};

export const Danger: Story = { args: { variant: "danger", children: "Reject" } };

export const LongText: Story = {
  args: { children: "Approve and load 61,905 Gold policy rows into the analytics warehouse" },
  render: (args) => (
    <div className="max-w-xs">
      <Button {...args} className="max-w-full truncate" />
    </div>
  ),
};

export const Dark: Story = { ...Variants, globals: { theme: "dark" } };
