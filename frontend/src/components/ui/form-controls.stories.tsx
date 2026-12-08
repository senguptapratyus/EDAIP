import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";
import { userEvent, within } from "storybook/test";

import { Input } from "./input";
import { Label } from "./label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./select";
import { Switch } from "./switch";

const meta = { title: "Controls/Form controls" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

function Field({ invalid = false, disabled = false, value: initial = "priya.raman@harbour.example" }) {
  const [value, setValue] = useState(initial);
  return (
    <div className="grid max-w-md gap-1.5">
      <Label htmlFor="email">Reviewer email</Label>
      <Input
        id="email"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        aria-invalid={invalid || undefined}
        aria-describedby="email-msg"
        disabled={disabled}
      />
      <p id="email-msg" className={invalid ? "text-caption text-danger" : "text-caption text-muted-foreground"}>
        {invalid ? "Add the domain, e.g. priya.raman@harbour.example" : "Used to sign your approvals."}
      </p>
    </div>
  );
}

export const Input_Default: Story = { name: "Input", render: () => <Field /> };
export const Input_Error: Story = { name: "Input: error", render: () => <Field invalid value="priya.raman@harbour" /> };
export const Input_Disabled: Story = { name: "Input: disabled", render: () => <Field disabled /> };
export const Input_Empty: Story = { name: "Input: empty", render: () => <Field value="" /> };
export const Input_LongText: Story = {
  name: "Input: long text",
  render: () => <Field value="priya.raman.data-steward.customer-quality-programme@harbour-mutual-insurance.example" />,
};
export const Input_Focus: Story = {
  name: "Input: focus",
  render: () => <Field />,
  play: async ({ canvasElement }) => {
    await userEvent.click(within(canvasElement).getByLabelText("Reviewer email"));
  },
};

function DedupSelect({ disabled = false }) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor="dedup">Duplicates</Label>
      <Select defaultValue="keep-first" disabled={disabled}>
        <SelectTrigger id="dedup" className="w-56">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="keep-first">Keep the first</SelectItem>
          <SelectItem value="keep-last">Keep the last</SelectItem>
          <SelectItem value="keep-none">Drop all copies</SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
}

export const Select_Default: Story = { name: "Select", render: () => <DedupSelect /> };
export const Select_Disabled: Story = { name: "Select: disabled", render: () => <DedupSelect disabled /> };
export const Select_Open: Story = {
  name: "Select: open",
  render: () => <DedupSelect />,
  play: async ({ canvasElement }) => {
    await userEvent.click(within(canvasElement).getByRole("combobox"));
  },
};

export const Switch_States: Story = {
  name: "Switch",
  render: () => (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <Switch id="s1" defaultChecked />
        <Label htmlFor="s1">Suggest rule wording with the LLM</Label>
      </div>
      <div className="flex items-center gap-2">
        <Switch id="s2" />
        <Label htmlFor="s2">Auto-approve low-risk cleaning</Label>
      </div>
      <div className="flex items-center gap-2">
        <Switch id="s3" disabled />
        <Label htmlFor="s3">Load without approval (not allowed)</Label>
      </div>
    </div>
  ),
};

export const Dark: Story = {
  render: () => (
    <div className="space-y-6">
      <Field />
      <Field invalid value="priya.raman@harbour" />
      <DedupSelect />
    </div>
  ),
  globals: { theme: "dark" },
};
