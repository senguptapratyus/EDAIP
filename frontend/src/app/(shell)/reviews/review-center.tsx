"use client";

import { Check, ClipboardCheck, Inbox, PartyPopper, ShieldAlert, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, ListSkeleton, PageHeader } from "@/components/feedback/states";
import { ReasonField } from "@/components/review/decision-panel";
import { ReviewDetail } from "@/components/review/review-detail";
import { isTypingTarget } from "@/components/shell/app-shell";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { GateBadge, ReviewStatusBadge, RiskBadge } from "@/components/status/status-badge";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Kbd } from "@/components/ui/kbd";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Time } from "@/components/ui/time";
import type { ReviewItem, ReviewStatus } from "@/lib/api/client";
import { useDecideReview, useReviews, useReviewSummary, useSeedDemo, useSystemInfo } from "@/lib/api/hooks";
import { formatInt } from "@/lib/format";
import { useReviewerName } from "@/lib/reviewer";
import { cn } from "@/lib/utils";
import { type DemoReviewItem, useWorkspace } from "@/lib/workspace";

const STATUS_TABS: { value: ReviewStatus | "all"; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "auto_approved", label: "Auto-approved" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "all", label: "All" },
];

function ReviewRow({ item, selected, onSelect }: { item: ReviewItem; selected: boolean; onSelect: () => void }) {
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-current={selected ? "true" : undefined}
        className={cn(
          "w-full rounded-lg border bg-surface p-4 text-left outline-none",
          "hover:border-input/60 focus-visible:ring-2 focus-visible:ring-ring",
          selected ? "border-primary/60 ring-1 ring-primary/30" : "border-border",
        )}
      >
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <p className="line-clamp-2 text-body font-medium">{item.title}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <GateBadge gate={item.gate} />
              {item.risk === "high" ? <RiskBadge risk="high" /> : null}
              <Time relative value={item.created_at} className="text-caption text-muted-foreground" />
            </div>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-2">
            <ReviewStatusBadge status={item.status} />
            {item.confidence !== null && item.confidence !== undefined ? (
              <span className="text-caption text-muted-foreground tabular">conf. {item.confidence.toFixed(2)}</span>
            ) : null}
          </div>
        </div>
      </button>
    </li>
  );
}

function DemoReviewDetail({
  item,
  onDecide,
}: {
  item: DemoReviewItem;
  onDecide: (id: string, decision: "approved" | "rejected", reviewer: string, reason?: string) => void;
}) {
  const [reviewer, setReviewer] = useReviewerName();
  const [draftName, setDraftName] = useState("");
  const [reason, setReason] = useState("");
  const [confirm, setConfirm] = useState<"approved" | "rejected" | null>(null);
  const highRisk = item.risk === "high";
  const minChars = 10;
  const nameReady = Boolean(reviewer || draftName.trim());
  const reasonReady = !highRisk || reason.trim().length >= minChars;

  const submit = (decision: "approved" | "rejected") => {
    const name = reviewer || draftName.trim();
    if (!name) return;
    if (!reviewer) setReviewer(name);
    onDecide(item.id, decision, name, reason.trim() || undefined);
    setConfirm(null);
    setReason("");
    toast.success(decision === "approved" ? `Approved ${item.id}` : `Rejected ${item.id}`, {
      description: "Recorded in the Harbour Mutual demo audit trail.",
    });
  };

  return (
    <article className="space-y-6" aria-labelledby={`demo-review-${item.id}`}>
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <ReviewStatusBadge status={item.status} />
          <GateBadge gate={item.gate} />
          <RiskBadge risk={item.risk} />
        </div>
        <h2 id={`demo-review-${item.id}`} className="text-section">
          {item.title}
        </h2>
        <p className="text-body text-muted-foreground">{item.reason}</p>
        <div className="flex flex-wrap gap-x-6 gap-y-2 text-caption text-muted-foreground">
          <span>Dataset: {item.dataset}</span>
          <span className="tabular">{formatInt(item.rows)} rows</span>
          <span>Proposed by {item.proposer}</span>
          <Time value={item.createdAt} />
        </div>
      </div>

      {item.confidence !== null ? (
        <div className="space-y-1.5">
          <p className="text-caption text-muted-foreground">Confidence · auto-approve at 0.90</p>
          <ConfidenceMeter value={item.confidence} threshold={0.9} />
        </div>
      ) : null}

      {item.status === "pending" ? (
        <div className="space-y-4 rounded-lg border border-border bg-surface-2/50 p-5">
          <div>
            <h3 className="text-body font-semibold">Your decision</h3>
            <p className="mt-0.5 text-body text-muted-foreground">
              {highRisk
                ? "This is a high-risk action. Confirm the impact and provide a reason."
                : "Approving records your sign-off in the demo audit log."}
            </p>
          </div>
          {!reviewer ? (
            <div className="space-y-1.5">
              <Label htmlFor="demo-reviewer-name">Your name</Label>
              <Input
                id="demo-reviewer-name"
                value={draftName}
                onChange={(e) => setDraftName(e.target.value)}
                placeholder="Recorded with your decision"
              />
            </div>
          ) : (
            <p className="text-caption text-muted-foreground">
              Deciding as <span className="font-medium text-foreground">{reviewer}</span>
            </p>
          )}
          {!highRisk ? <ReasonField value={reason} onChange={setReason} required={false} minChars={minChars} /> : null}
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => (highRisk ? setConfirm("approved") : submit("approved"))} disabled={!nameReady}>
              <Check aria-hidden /> Approve
            </Button>
            <Button
              variant="outline"
              className="text-danger hover:bg-danger-soft hover:text-danger"
              onClick={() => (highRisk ? setConfirm("rejected") : submit("rejected"))}
              disabled={!nameReady}
            >
              <X aria-hidden /> Reject
            </Button>
          </div>
        </div>
      ) : (
        <div className="rounded-lg border border-border bg-surface-2/50 p-5 text-body">
          <p className="font-medium">Decided by {item.decidedBy ?? "—"}</p>
          <p className="mt-0.5 text-muted-foreground">
            <Time value={item.decidedAt} />
            {item.decisionReason ? ` · ${item.decisionReason}` : ""}
          </p>
        </div>
      )}

      <AlertDialog open={confirm !== null} onOpenChange={(open) => !open && setConfirm(null)}>
        <AlertDialogContent className="sm:max-w-lg">
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <ShieldAlert aria-hidden className="size-5 text-danger" />
              {confirm === "approved" ? "Approve high-risk action?" : "Reject high-risk action?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {item.title}. {formatInt(item.rows)} row(s) affected in {item.dataset}.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <ReasonField value={reason} onChange={setReason} required minChars={minChars} autoFocus />
          <AlertDialogFooter>
            <AlertDialogCancel>Go back</AlertDialogCancel>
            <Button
              variant={confirm === "rejected" ? "outline" : "default"}
              className={confirm === "rejected" ? "text-danger hover:bg-danger-soft hover:text-danger" : undefined}
              disabled={!reasonReady}
              onClick={() => confirm && submit(confirm)}
            >
              {confirm === "approved" ? <Check aria-hidden /> : <X aria-hidden />}
              {confirm === "approved" ? "Approve with reason" : "Reject with reason"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </article>
  );
}

export function ReviewCenter() {
  const [status, setStatus] = useState<ReviewStatus | "all">("pending");
  const [gate, setGate] = useState<string>("all");
  const [source, setSource] = useState<"api" | "demo">("api");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);

  const info = useSystemInfo();
  const summary = useReviewSummary();
  const reviews = useReviews(status === "all" ? undefined : status, gate === "all" ? undefined : gate);
  const seed = useSeedDemo();
  const decideApi = useDecideReview();
  const [reviewer] = useReviewerName();
  const { demoMode, demoReviews, decideDemoReview, pendingDemoCount } = useWorkspace();

  const apiItems = reviews.data?.items ?? [];
  const filteredDemo = useMemo(
    () =>
      demoReviews.filter((r) => {
        if (status !== "all" && r.status !== status) return false;
        if (gate !== "all" && r.gate !== gate) return false;
        return true;
      }),
    [demoReviews, status, gate],
  );

  // If the backend has no items or is offline while demoMode is enabled, let the user view Demo queue seamlessly.
  const activeSource: "api" | "demo" =
    source === "demo" || (demoMode && (reviews.isError || (!reviews.isLoading && apiItems.length === 0 && demoReviews.length > 0 && source === "api")))
      ? "demo"
      : "api";

  const activeListIds = activeSource === "api" ? apiItems.map((i) => i.id) : filteredDemo.map((i) => i.id);
  const selectedApi = apiItems.find((i) => i.id === selectedId) ?? apiItems[0];
  const selectedDemo = filteredDemo.find((i) => i.id === selectedId) ?? filteredDemo[0];
  const isDev = info.data?.env === "dev";

  const loadDemo = () =>
    seed.mutate(undefined, {
      onSuccess: (r) => toast.success(`Added ${r.total} demo items`, { description: "They are marked [Demo] and use fake data." }),
      onError: (e) => toast.error("Could not add demo items", { description: e.message }),
    });

  const select = (id: string) => {
    setSelectedId(id);
    if (window.matchMedia("(max-width: 1279px)").matches) setSheetOpen(true);
  };

  // Keyboard shortcuts: J / K next/previous, A / R quick approve/reject for low-risk pending items.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || isTypingTarget(e.target)) return;
      const key = e.key.toLowerCase();
      if (key === "j" || key === "k") {
        if (!activeListIds.length) return;
        e.preventDefault();
        const cur = selectedId ? activeListIds.indexOf(selectedId) : 0;
        const delta = key === "j" ? 1 : -1;
        const nextIdx = (cur + delta + activeListIds.length) % activeListIds.length;
        setSelectedId(activeListIds[nextIdx]);
      } else if ((key === "a" || key === "r") && reviewer) {
        const decision = key === "a" ? "approve" : "reject";
        if (activeSource === "api" && selectedApi && selectedApi.status === "pending" && selectedApi.risk === "low") {
          e.preventDefault();
          decideApi.mutate(
            { id: selectedApi.id, decision, reviewer },
            {
              onSuccess: () =>
                toast.success(decision === "approve" ? "Approved" : "Rejected", {
                  description: "Recorded via keyboard shortcut.",
                }),
            },
          );
        } else if (activeSource === "demo" && selectedDemo && selectedDemo.status === "pending" && selectedDemo.risk === "low") {
          e.preventDefault();
          decideDemoReview(selectedDemo.id, decision === "approve" ? "approved" : "rejected", reviewer);
          toast.success(`${decision === "approve" ? "Approved" : "Rejected"} ${selectedDemo.id}`, {
            description: "Recorded in demo audit log.",
          });
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [activeListIds, selectedId, activeSource, selectedApi, selectedDemo, reviewer, decideApi, decideDemoReview]);

  return (
    <>
      <PageHeader
        icon={ClipboardCheck}
        title="Review Center"
        description="Every proposal from every stage waits here. AI and rules propose; a person, or a fixed threshold rule, approves. Nothing is applied until it is approved."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {demoMode ? (
              <Tabs value={activeSource} onValueChange={(v) => { setSource(v as "api" | "demo"); setSelectedId(null); }}>
                <TabsList variant="segmented" aria-label="Queue source">
                  <TabsTrigger value="api">
                    API queue{summary.data?.pending ? ` (${summary.data.pending})` : ""}
                  </TabsTrigger>
                  <TabsTrigger value="demo">
                    Harbour Mutual{pendingDemoCount ? ` (${pendingDemoCount})` : ""}
                  </TabsTrigger>
                </TabsList>
              </Tabs>
            ) : null}
            {isDev ? (
              <Button variant="outline" onClick={loadDemo} disabled={seed.isPending}>
                <Sparkles aria-hidden /> Add demo items
              </Button>
            ) : null}
          </div>
        }
      />

      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs value={status} onValueChange={(v) => { setStatus(v as ReviewStatus | "all"); setSelectedId(null); }}>
          <TabsList aria-label="Filter by status">
            {STATUS_TABS.map((t) => {
              const count =
                t.value === "all"
                  ? undefined
                  : activeSource === "api"
                    ? summary.data?.by_status[t.value]
                    : demoReviews.filter((r) => r.status === t.value).length;
              return (
                <TabsTrigger key={t.value} value={t.value}>
                  {t.label}
                  {count ? <span className="ml-1.5 font-mono text-caption text-muted-foreground tabular">{count}</span> : null}
                </TabsTrigger>
              );
            })}
          </TabsList>
        </Tabs>
        <div className="flex flex-wrap items-center gap-3">
          <span className="hidden items-center gap-1.5 text-caption text-muted-foreground md:inline-flex">
            <Kbd>J</Kbd>/<Kbd>K</Kbd> navigate <Kbd>A</Kbd>/<Kbd>R</Kbd> low-risk decide
          </span>
          <Select value={gate} onValueChange={(v) => { setGate(v); setSelectedId(null); }}>
            <SelectTrigger className="w-full sm:w-64" aria-label="Filter by review gate">
              <SelectValue placeholder="All gates" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All gates</SelectItem>
              {(info.data?.gates ?? [
                { id: "G1", name: "Source approval" },
                { id: "G2", name: "Ingestion acceptance" },
                { id: "G3", name: "OCR corrections" },
                { id: "G4", name: "Quality findings" },
                { id: "G5", name: "Cleaning actions" },
                { id: "G6", name: "Mapping" },
                { id: "G7", name: "Pipeline and reconciliation" },
                { id: "G8", name: "Warehouse load" },
                { id: "G9", name: "Report publication" },
                { id: "G10", name: "Chat change requests" },
              ]).map((g) => (
                <SelectItem key={g.id} value={g.id}>
                  {g.id} · {g.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {activeSource === "demo" ? (
        filteredDemo.length === 0 ? (
          <EmptyState icon={Inbox} title="No matching demo items" description="Try another status or gate filter, or propose items from stages 1–10." />
        ) : (
          <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
            <ul className="space-y-3" aria-label="Demo review items">
              {filteredDemo.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => select(item.id)}
                    aria-current={selectedDemo?.id === item.id ? "true" : undefined}
                    className={cn(
                      "w-full rounded-lg border bg-surface p-4 text-left outline-none",
                      "hover:border-input/60 focus-visible:ring-2 focus-visible:ring-ring",
                      selectedDemo?.id === item.id ? "border-primary/60 ring-1 ring-primary/30" : "border-border",
                    )}
                  >
                    <div className="flex items-start gap-3">
                      <div className="min-w-0 flex-1">
                        <p className="line-clamp-2 text-body font-medium">{item.title}</p>
                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          <GateBadge gate={item.gate} />
                          {item.risk === "high" ? <RiskBadge risk="high" /> : null}
                          <span className="text-caption text-muted-foreground">{item.dataset}</span>
                          <Time relative value={item.createdAt} className="text-caption text-muted-foreground" />
                        </div>
                      </div>
                      <div className="flex shrink-0 flex-col items-end gap-2">
                        <ReviewStatusBadge status={item.status} />
                        {item.confidence !== null ? (
                          <span className="text-caption text-muted-foreground tabular">conf. {item.confidence.toFixed(2)}</span>
                        ) : null}
                      </div>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
            <div className="hidden xl:block">
              {selectedDemo ? (
                <div className="sticky top-24 rounded-lg border border-border bg-surface p-6">
                  <DemoReviewDetail item={selectedDemo} onDecide={decideDemoReview} />
                </div>
              ) : null}
            </div>
          </div>
        )
      ) : reviews.isError ? (
        <ErrorState title="Could not load reviews" error={reviews.error} onRetry={() => reviews.refetch()} />
      ) : reviews.isLoading ? (
        <ListSkeleton rows={5} />
      ) : apiItems.length === 0 ? (
        status === "pending" ? (
          <EmptyState
            icon={PartyPopper}
            title="You're all caught up"
            description="Nothing is waiting for a decision. New proposals from any stage will appear here."
            action={isDev ? <Button variant="outline" onClick={loadDemo} disabled={seed.isPending}><Sparkles aria-hidden /> Add demo items to try it</Button> : undefined}
          />
        ) : (
          <EmptyState icon={Inbox} title="No items here" description="Try another status or gate filter." />
        )
      ) : (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <ul className="space-y-3" aria-label="Review items">
            {apiItems.map((item) => (
              <ReviewRow key={item.id} item={item} selected={selectedApi?.id === item.id} onSelect={() => select(item.id)} />
            ))}
          </ul>
          <div className="hidden xl:block">
            {selectedApi ? (
              <div className="sticky top-24 rounded-lg border border-border bg-surface p-6">
                <ReviewDetail item={selectedApi} info={info.data} />
              </div>
            ) : null}
          </div>
        </div>
      )}

      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
          <SheetHeader className="sr-only">
            <SheetTitle>Review item</SheetTitle>
            <SheetDescription>Details and decision</SheetDescription>
          </SheetHeader>
          <div className="p-6">
            {activeSource === "demo"
              ? selectedDemo && <DemoReviewDetail item={selectedDemo} onDecide={decideDemoReview} />
              : selectedApi && <ReviewDetail item={selectedApi} info={info.data} />}
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
}
