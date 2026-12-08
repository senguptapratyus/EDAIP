"use client";

import { Check, ChevronDown, Download, Loader2, Search, ShieldAlert, Trash2, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { toast } from "sonner";

import { AffectedRowsTable } from "@/components/review/affected-rows";
import { ReasonField } from "@/components/review/decision-panel";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { GateBadge, ReviewStatusBadge, RiskBadge, StatusBadge } from "@/components/status/status-badge";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
  DrawerTrigger,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { Kbd } from "@/components/ui/kbd";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Time } from "@/components/ui/time";
import { formatInt } from "@/lib/format";
import { AUDIT_LOG, type AuditSample, REVIEW_QUEUE, type ReviewSample } from "@/lib/sample/harbour-mutual";

import { Panel, Section, Specimen } from "./parts";

export function ControlsSection() {
  const [email, setEmail] = useState("priya.raman@harbour");
  const invalid = !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email);
  return (
    <Section
      id="controls"
      index="06"
      title="Controls"
      description="One filled button per screen for the primary action. Risky actions are outlined in brick and never look like the primary one."
    >
      <Panel className="py-1">
        <Specimen label="Button variants" note="default · outline · secondary · ghost · danger · link">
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
        </Specimen>
        <Specimen label="Button states" note="focus (Tab to see) · loading · disabled">
          <div className="flex flex-wrap items-center gap-2">
            <Button disabled aria-busy>
              <Loader2 aria-hidden className="motion-safe:animate-spin" /> Approving…
            </Button>
            <Button disabled>Approve</Button>
            <Button variant="outline" disabled>
              Export
            </Button>
            <Button size="sm">Small</Button>
            <Button size="lg">Large</Button>
            <Button size="icon" variant="outline" aria-label="Search">
              <Search aria-hidden />
            </Button>
          </div>
        </Specimen>
        <Specimen label="Text input" note="Label above, hint below, inline validation">
          <div className="grid max-w-md gap-1.5">
            <Label htmlFor="ds-email">Reviewer email</Label>
            <Input
              id="ds-email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={invalid}
              aria-describedby="ds-email-msg"
            />
            <p id="ds-email-msg" className={invalid ? "text-caption text-danger" : "text-caption text-muted-foreground"}>
              {invalid ? "Add the domain, e.g. priya.raman@harbour.example" : "Used to sign your approvals."}
            </p>
          </div>
        </Specimen>
        <Specimen label="Select, switch" note="Disabled controls stay readable">
          <div className="flex flex-wrap items-end gap-6">
            <div className="grid gap-1.5">
              <Label htmlFor="ds-dedup">Duplicates</Label>
              <Select defaultValue="keep-first">
                <SelectTrigger id="ds-dedup" className="w-48">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="keep-first">Keep the first</SelectItem>
                  <SelectItem value="keep-last">Keep the last</SelectItem>
                  <SelectItem value="keep-none">Drop all copies</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="ds-disabled">Target warehouse</Label>
              <Input id="ds-disabled" disabled value="analytics-prod (no permission)" className="w-64" readOnly />
            </div>
            <div className="flex items-center gap-2 pb-1.5">
              <Switch id="ds-llm" defaultChecked />
              <Label htmlFor="ds-llm">Suggest rule wording with the LLM</Label>
            </div>
          </div>
        </Specimen>
        <Specimen label="Tabs" note="line (page sections) · segmented (small view switches)">
          <div className="space-y-4">
            <Tabs defaultValue="findings">
              <TabsList>
                <TabsTrigger value="findings">Findings</TabsTrigger>
                <TabsTrigger value="rules">Rules</TabsTrigger>
                <TabsTrigger value="history">History</TabsTrigger>
              </TabsList>
              <TabsContent value="findings" className="text-muted-foreground">
                7 rules failed on Customers v3.
              </TabsContent>
              <TabsContent value="rules" className="text-muted-foreground">
                31 rules, 4 written by you.
              </TabsContent>
              <TabsContent value="history" className="text-muted-foreground">
                8 runs since 24 Nov.
              </TabsContent>
            </Tabs>
            <Tabs defaultValue="chart" className="w-fit">
              <TabsList variant="segmented" aria-label="View as">
                <TabsTrigger value="chart">Chart</TabsTrigger>
                <TabsTrigger value="table">Table</TabsTrigger>
              </TabsList>
            </Tabs>
          </div>
        </Specimen>
        <Specimen label="Badges" note="Every status badge has an icon and a word">
          <div className="flex flex-wrap items-center gap-2">
            <ReviewStatusBadge status="pending" />
            <ReviewStatusBadge status="approved" />
            <ReviewStatusBadge status="rejected" />
            <ReviewStatusBadge status="auto_approved" />
            <RiskBadge risk="high" />
            <RiskBadge risk="low" />
            <GateBadge gate="G6" name="Mapping" />
            <StatusBadge tone="info" label="Running" />
            <Badge variant="outline">Planned · phase 2</Badge>
            <Badge variant="brand">New</Badge>
          </div>
        </Specimen>
        <Specimen label="Tooltip, keyboard" note="Jargon gets a tooltip; shortcuts are shown with keys">
          <div className="flex flex-wrap items-center gap-4">
            <Tooltip>
              <TooltipTrigger asChild>
                <button type="button" className="text-brand underline decoration-dotted underline-offset-4">
                  Silver
                </button>
              </TooltipTrigger>
              <TooltipContent>Validated and cleaned data. Each cleaning run makes a new version.</TooltipContent>
            </Tooltip>
            <span className="inline-flex items-center gap-1.5 text-small text-muted-foreground">
              <Kbd>A</Kbd> approve <Kbd>R</Kbd> reject <Kbd>J</Kbd> next <Kbd>?</Kbd> all shortcuts
            </span>
          </div>
        </Specimen>
        <Specimen label="Toast" note="Bottom right. Undo where undo is possible.">
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              onClick={() => toast.success("Approved rv-1042", { description: "2,184 emails will be cleaned in Customers v4." })}
            >
              Success toast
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
              Toast with undo
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                toast.error("Load failed", {
                  description: "The warehouse refused the connection (timeout after 10 s). Test the connection in Warehouse, then try again.",
                })
              }
            >
              Error toast
            </Button>
          </div>
        </Specimen>
      </Panel>
    </Section>
  );
}

/* ------------------------------------------------------------------- review pattern */

const AFFECTED = [
  { row: 214, customer_id: "1002", reason: "Same customer_id as row 12", name: "Bob Stone" },
  { row: 3_907, customer_id: "1187", reason: "Same customer_id as row 3,906", name: "Hana Kobayashi" },
  { row: 18_022, customer_id: "20931", reason: "Same customer_id as row 18,020", name: "Lars Eriksen" },
];

export function ReviewSection() {
  const [queue, setQueue] = useState<ReviewSample[]>(REVIEW_QUEUE);
  const [log, setLog] = useState<AuditSample[]>(AUDIT_LOG.slice(0, 3));
  const [confirm, setConfirm] = useState<ReviewSample | null>(null);
  const [reason, setReason] = useState("");
  const minChars = 10;

  const decide = (item: ReviewSample, decision: "approved" | "rejected") => {
    setQueue((q) => q.filter((i) => i.id !== item.id));
    setLog((l) => [
      {
        id: l[0].id + 1,
        at: new Date().toISOString(),
        actor: "Priya Raman",
        action: decision,
        subject: `${item.id} ${item.title}`,
        hash: Math.random().toString(16).slice(2, 10),
      },
      ...l,
    ]);
    const undo = () => {
      setQueue((q) => [...q, item].sort((a, b) => a.id.localeCompare(b.id)));
      setLog((l) => l.slice(1));
    };
    if (decision === "rejected") toast(`Rejected ${item.id}`, { action: { label: "Undo", onClick: undo } });
    else toast.success(`Approved ${item.id}`, { description: "Demo only: nothing was saved." });
  };

  return (
    <Section
      id="review"
      index="07"
      title="Review pattern"
      description="What changes, how many rows, the confidence and the reason. Approving collapses the row, the count updates and the audit entry slides in. High-risk items need a typed reason."
    >
      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <Panel className="p-0">
          <div className="flex items-center justify-between border-b border-border px-4 py-2.5">
            <h3 className="text-subsection">Waiting for review</h3>
            <span className="font-mono text-small tabular" aria-live="polite">
              {queue.length} pending
            </span>
          </div>
          <ul>
            <AnimatePresence initial={false}>
              {queue.map((item) => (
                <motion.li
                  key={item.id}
                  layout
                  exit={{ opacity: 0, height: 0 }}
                  transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}
                  className="overflow-hidden border-b border-border last:border-b-0"
                >
                  <div className="grid gap-2 px-4 py-3 md:grid-cols-[1fr_auto] md:items-center">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <GateBadge gate={item.gate} />
                        <span className="font-medium">{item.title}</span>
                        {item.risk === "high" ? <RiskBadge risk="high" /> : null}
                      </div>
                      <p className="mt-1 text-small text-muted-foreground">
                        {item.dataset} · {formatInt(item.rows)} rows · {item.reason}
                      </p>
                      {item.confidence !== null ? (
                        <ConfidenceMeter value={item.confidence} threshold={0.9} className="mt-1.5" />
                      ) : null}
                    </div>
                    <div className="flex gap-2">
                      {/* Row actions are outlined: many filled buttons in a list would all shout "primary". */}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => (item.risk === "high" ? setConfirm(item) : decide(item, "approved"))}
                      >
                        <Check aria-hidden className="text-brand" /> {item.risk === "high" ? "Approve…" : "Approve"}
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => decide(item, "rejected")}>
                        <X aria-hidden /> Reject
                      </Button>
                    </div>
                  </div>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
          {queue.length === 0 ? (
            <div className="flex items-center justify-between px-4 py-6 text-muted-foreground">
              Nothing waiting.
              <Button variant="outline" size="sm" onClick={() => setQueue(REVIEW_QUEUE)}>
                Reset demo
              </Button>
            </div>
          ) : null}
        </Panel>
        <Panel className="p-0">
          <div className="border-b border-border px-4 py-2.5">
            <h3 className="text-subsection">Audit log</h3>
          </div>
          <ol aria-live="polite">
            <AnimatePresence initial={false}>
              {log.map((e) => (
                <motion.li
                  key={e.id}
                  layout
                  initial={{ opacity: 0, y: -8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.2, ease: [0, 0, 0.2, 1] }}
                  className="border-b border-border px-4 py-2 last:border-b-0"
                >
                  <p className="text-small">
                    <span className="font-medium">{e.actor}</span> <span className="text-muted-foreground">{e.action}</span>{" "}
                    {e.subject}
                  </p>
                  <p className="font-mono text-caption text-muted-foreground">
                    #{e.id} · <Time value={e.at} /> · {e.hash}
                  </p>
                </motion.li>
              ))}
            </AnimatePresence>
          </ol>
        </Panel>
      </div>

      <AlertDialog open={confirm !== null} onOpenChange={(o) => !o && (setConfirm(null), setReason(""))}>
        <AlertDialogContent className="sm:max-w-2xl">
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <ShieldAlert aria-hidden className="size-5 text-danger" />
              Approve a high-risk change?
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirm?.title}. {formatInt(confirm?.rows)} rows affected in {confirm?.dataset}. Rows are kept in the
              previous version and can be restored.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AffectedRowsTable rows={AFFECTED} total={confirm?.rows ?? 0} height={150} />
          <ReasonField value={reason} onChange={setReason} required minChars={minChars} autoFocus />
          <AlertDialogFooter>
            <AlertDialogCancel>Go back</AlertDialogCancel>
            <Button
              disabled={reason.trim().length < minChars}
              onClick={() => {
                if (confirm) decide(confirm, "approved");
                setConfirm(null);
                setReason("");
              }}
            >
              Approve with reason
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Section>
  );
}

export function OverlaySection() {
  return (
    <Section
      id="overlays"
      index="08"
      title="Drawer and command palette"
      description="Details open in a drawer so the list keeps its place. Ctrl/⌘ K jumps to any page or dataset; ? lists the shortcuts."
    >
      <Panel className="flex flex-wrap items-center gap-3">
        <Drawer>
          <DrawerTrigger asChild>
            <Button variant="outline">
              Open rule details <ChevronDown aria-hidden className="-rotate-90" />
            </Button>
          </DrawerTrigger>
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
                <dt className="text-muted-foreground">Written by</dt>
                <dd>Built-in rule</dd>
              </dl>
              <p className="text-muted-foreground">
                Values like <code className="font-mono text-data text-foreground">mailto:carla@example.net</code> and{" "}
                <code className="font-mono text-data text-foreground">dan@example</code> fail this rule.
              </p>
            </DrawerBody>
            <DrawerFooter>
              <Button variant="outline">View 2,184 rows</Button>
              <Button>Propose a fix</Button>
            </DrawerFooter>
          </DrawerContent>
        </Drawer>
        <span className="text-small text-muted-foreground">
          Press <Kbd>Ctrl</Kbd> <Kbd>K</Kbd> for the command palette, or <Kbd>?</Kbd> for shortcuts.
        </span>
      </Panel>
    </Section>
  );
}
