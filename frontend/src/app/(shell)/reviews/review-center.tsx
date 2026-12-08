"use client";

import { ClipboardCheck, Inbox, PartyPopper, Sparkles } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, ListSkeleton, PageHeader } from "@/components/feedback/states";
import { ReviewDetail } from "@/components/review/review-detail";
import { GateBadge, ReviewStatusBadge, RiskBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { ReviewItem, ReviewStatus } from "@/lib/api/client";
import { useReviews, useReviewSummary, useSeedDemo, useSystemInfo } from "@/lib/api/hooks";
import { formatRelative } from "@/lib/format";
import { cn } from "@/lib/utils";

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
          "w-full rounded-xl border bg-surface p-4 text-left shadow-soft outline-none",
          "hover:border-input/60 focus-visible:ring-2 focus-visible:ring-ring",
          selected ? "border-primary/60 ring-1 ring-primary/30" : "border-border",
        )}
      >
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <p className="line-clamp-2 text-sm font-medium">{item.title}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <GateBadge gate={item.gate} />
              {item.risk === "high" ? <RiskBadge risk="high" /> : null}
              <span className="text-xs text-muted-foreground">{formatRelative(item.created_at)}</span>
            </div>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-2">
            <ReviewStatusBadge status={item.status} />
            {item.confidence !== null && item.confidence !== undefined ? (
              <span className="text-xs text-muted-foreground tabular">conf. {item.confidence.toFixed(2)}</span>
            ) : null}
          </div>
        </div>
      </button>
    </li>
  );
}

export function ReviewCenter() {
  const [status, setStatus] = useState<ReviewStatus | "all">("pending");
  const [gate, setGate] = useState<string>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const info = useSystemInfo();
  const summary = useReviewSummary();
  const reviews = useReviews(status === "all" ? undefined : status, gate === "all" ? undefined : gate);
  const seed = useSeedDemo();

  const items = reviews.data?.items ?? [];
  const selected = items.find((i) => i.id === selectedId) ?? items[0];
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

  return (
    <>
      <PageHeader
        icon={ClipboardCheck}
        title="Review Center"
        description="Every proposal from every stage waits here. AI and rules propose; a person, or a fixed threshold rule, approves. Nothing is applied until it is approved."
        actions={
          isDev ? (
            <Button variant="outline" onClick={loadDemo} disabled={seed.isPending}>
              <Sparkles aria-hidden /> Add demo items
            </Button>
          ) : null
        }
      />

      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs value={status} onValueChange={(v) => { setStatus(v as ReviewStatus | "all"); setSelectedId(null); }}>
          <TabsList aria-label="Filter by status">
            {STATUS_TABS.map((t) => {
              const count = t.value === "all" ? undefined : summary.data?.by_status[t.value];
              return (
                <TabsTrigger key={t.value} value={t.value}>
                  {t.label}
                  {count ? <span className="ml-1.5 text-xs text-muted-foreground tabular">{count}</span> : null}
                </TabsTrigger>
              );
            })}
          </TabsList>
        </Tabs>
        <Select value={gate} onValueChange={(v) => { setGate(v); setSelectedId(null); }}>
          <SelectTrigger className="w-full sm:w-64" aria-label="Filter by review gate">
            <SelectValue placeholder="All gates" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All gates</SelectItem>
            {info.data?.gates.map((g) => (
              <SelectItem key={g.id} value={g.id}>
                {g.id} · {g.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {reviews.isError ? (
        <ErrorState title="Could not load reviews" error={reviews.error} onRetry={() => reviews.refetch()} />
      ) : reviews.isLoading ? (
        <ListSkeleton rows={5} />
      ) : items.length === 0 ? (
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
            {items.map((item) => (
              <ReviewRow key={item.id} item={item} selected={selected?.id === item.id} onSelect={() => select(item.id)} />
            ))}
          </ul>
          <div className="hidden xl:block">
            {selected ? (
              <div className="sticky top-24 rounded-xl border border-border bg-surface p-6 shadow-soft">
                <ReviewDetail item={selected} info={info.data} />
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
          <div className="p-6">{selected ? <ReviewDetail item={selected} info={info.data} /> : null}</div>
        </SheetContent>
      </Sheet>
    </>
  );
}
