import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { ShieldAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AffectedRowsTable } from "@/components/review/affected-rows";
import { ReasonField } from "@/components/review/decision-panel";

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "./alert-dialog";
import { Button } from "./button";
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "./command";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "./drawer";

const meta = { title: "Overlays/Dialog, drawer, toast, command", parameters: { layout: "fullscreen" } } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

const AFFECTED = [
  { row: 214, customer_id: "1002", reason: "Same customer_id as row 12", name: "Bob Stone" },
  { row: 3907, customer_id: "1187", reason: "Same customer_id as row 3,906", name: "Hana Kobayashi" },
  { row: 18022, customer_id: "20931", reason: "Same customer_id as row 18,020", name: "Lars Eriksen" },
];

function HighRiskDialog({ initialReason = "" }: { initialReason?: string }) {
  const [reason, setReason] = useState(initialReason);
  return (
    <AlertDialog open>
      <AlertDialogContent className="sm:max-w-2xl">
        <AlertDialogHeader>
          <AlertDialogTitle className="flex items-center gap-2">
            <ShieldAlert aria-hidden className="size-5 text-danger" />
            Approve a high-risk change?
          </AlertDialogTitle>
          <AlertDialogDescription>
            Drop 52 duplicate customers (keep first). 52 rows affected in Customers v3. Rows are kept in the previous
            version and can be restored.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AffectedRowsTable rows={AFFECTED} total={52} height={150} />
        <ReasonField value={reason} onChange={setReason} required minChars={10} />
        <AlertDialogFooter>
          <AlertDialogCancel>Go back</AlertDialogCancel>
          <Button disabled={reason.trim().length < 10}>Approve with reason</Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

export const DialogHighRisk: Story = { render: () => <HighRiskDialog /> };
export const DialogReasonGiven: Story = {
  render: () => <HighRiskDialog initialReason="Checked 10 of the 52 pairs; all are true duplicates from the 2019 import." />,
};
export const DialogDark: Story = { render: () => <HighRiskDialog />, globals: { theme: "dark" } };

function RuleDrawer() {
  return (
    <Drawer open>
      <DrawerContent size="md">
        <DrawerHeader>
          <DrawerTitle>Email address is well formed</DrawerTitle>
          <DrawerDescription>Validity · column email · Customers Silver v3</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="space-y-4">
          <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-small">
            <dt className="text-muted-foreground">Failed rows</dt>
            <dd className="font-mono tabular">2,184 of 48,212 (4.5%)</dd>
            <dt className="text-muted-foreground">Severity</dt>
            <dd>High</dd>
          </dl>
          <p className="text-muted-foreground">
            Values like <code className="font-mono text-data text-foreground">mailto:carla@example.net</code> fail
            this rule.
          </p>
        </DrawerBody>
        <DrawerFooter>
          <Button variant="outline">View 2,184 rows</Button>
          <Button>Propose a fix</Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}

export const DrawerOpen: Story = { render: () => <RuleDrawer /> };
export const DrawerDark: Story = { render: () => <RuleDrawer />, globals: { theme: "dark" } };

export const Toasts: Story = {
  render: () => (
    <div className="flex flex-wrap gap-2 p-6">
      <Button
        variant="outline"
        onClick={() => toast.success("Approved rv-1042", { description: "2,184 emails will be cleaned in Customers v4." })}
      >
        Success
      </Button>
      <Button
        variant="outline"
        onClick={() =>
          toast("Rejected rv-1052", {
            description: "The mapping stays unassigned.",
            action: { label: "Undo", onClick: () => toast.info("Rejection undone") },
          })
        }
      >
        With undo
      </Button>
      <Button
        variant="outline"
        onClick={() =>
          toast.error("Load failed", {
            description: "The warehouse refused the connection (timeout after 10 s). Test the connection, then try again.",
          })
        }
      >
        Error
      </Button>
    </div>
  ),
};

function Palette({ query = "" }: { query?: string }) {
  return (
    <div className="p-6">
      <Command className="max-w-lg rounded-lg border border-border shadow-dialog">
        <CommandInput placeholder="Go to a page or dataset…" defaultValue={query} />
        <CommandList>
          <CommandEmpty>Nothing matches “{query}”. Try a stage name or a dataset.</CommandEmpty>
          <CommandGroup heading="Datasets">
            <CommandItem>Customers · Silver v3</CommandItem>
            <CommandItem>Policies · Silver v2</CommandItem>
            <CommandItem>Claims · Bronze v1</CommandItem>
          </CommandGroup>
          <CommandGroup heading="Prepare data">
            <CommandItem>04 Quality</CommandItem>
            <CommandItem>05 Cleaning</CommandItem>
            <CommandItem>06 Mapping</CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>
    </div>
  );
}

export const CommandPalette: Story = { render: () => <Palette /> };
export const CommandPaletteEmpty: Story = { render: () => <Palette query="flood zones 2031" /> };
export const CommandPaletteDark: Story = { render: () => <Palette />, globals: { theme: "dark" } };
