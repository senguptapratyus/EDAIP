"use client";

import { Compass, Pencil, Play, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback/states";
import { StageFrame } from "@/components/stage/stage-frame";
import { StatusBadge, type Tone } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Time } from "@/components/ui/time";
import type { Schemas } from "@/lib/api/client";
import { useCollectSource, useCreateTopic, useEditSource, useTopics } from "@/lib/api/hooks";
import { useReviewerName } from "@/lib/reviewer";

type Topic = Schemas["TopicOut"];
type Source = Schemas["SourceOut"];

const STATUS_TONE: Record<string, Tone> = {
  planned: "neutral",
  proposed: "warning",
  pending: "warning",
  approved: "success",
  rejected: "danger",
  removed: "neutral",
};

function NameField({ name, setName }: { name: string; setName: (v: string) => void }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor="actor-name">Your name</Label>
      <Input id="actor-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Shown in the audit log" />
    </div>
  );
}

function SourceRow({ source, topic, user }: { source: Source; topic: Topic; user: string }) {
  const edit = useEditSource();
  const collect = useCollectSource();
  const [editing, setEditing] = useState(false);
  const terms = (source.params.search_terms as string[] | undefined) ?? [];
  const [draft, setDraft] = useState(terms.join(", "));
  const scoped = source.connector === "worldbank";
  const countries = (source.params.countries as string | undefined) ?? "all";
  const years = (source.params.date as string | undefined) ?? "";
  const [countriesDraft, setCountriesDraft] = useState(countries);
  const [yearsDraft, setYearsDraft] = useState(years);
  const editable = topic.status === "proposed" && source.approval_status === "pending";

  const save = () => {
    const next = draft.split(",").map((t) => t.trim()).filter(Boolean);
    if (!next.length) return toast.error("Give at least one search term");
    edit.mutate(
      {
        id: source.id,
        user,
        search_terms: next,
        ...(scoped ? { countries: countriesDraft.trim(), date: yearsDraft.trim() } : {}),
      },
      {
        onSuccess: () => {
          setEditing(false);
          toast.success("Source changed", { description: "The G1 review was replaced with the edited list." });
        },
        onError: (e) => toast.error(e.message),
      },
    );
  };

  return (
    <li className="space-y-2 py-3 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium">{source.name}</p>
          <p className="text-caption text-muted-foreground">
            {source.connector} · licence <span className="font-medium text-foreground">{source.licence}</span>
          </p>
          <p className="mt-1 max-w-prose text-caption text-muted-foreground">{source.terms_note}</p>
        </div>
        <StatusBadge tone={STATUS_TONE[source.approval_status] ?? "neutral"} label={source.approval_status} />
      </div>
      {editing ? (
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-64 flex-1 space-y-1.5">
            <Label htmlFor={`terms-${source.id}`}>Search terms (comma-separated)</Label>
            <Input id={`terms-${source.id}`} value={draft} onChange={(e) => setDraft(e.target.value)} />
          </div>
          {scoped && (
            <>
              <div className="w-40 space-y-1.5">
                <Label htmlFor={`countries-${source.id}`}>Countries (ISO, ; separated)</Label>
                <Input
                  id={`countries-${source.id}`}
                  value={countriesDraft}
                  onChange={(e) => setCountriesDraft(e.target.value)}
                  placeholder="all or IND;BGD"
                />
              </div>
              <div className="w-32 space-y-1.5">
                <Label htmlFor={`years-${source.id}`}>Years</Label>
                <Input
                  id={`years-${source.id}`}
                  value={yearsDraft}
                  onChange={(e) => setYearsDraft(e.target.value)}
                  placeholder="2000:2025"
                />
              </div>
            </>
          )}
          <Button size="sm" onClick={save} disabled={edit.isPending || !user}>
            Save and re-propose
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
            Cancel
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-caption text-muted-foreground">Search terms:</span>
          {terms.map((t) => (
            <span key={t} className="rounded-sm bg-surface-2 px-1.5 py-0.5 font-mono text-caption">
              {t}
            </span>
          ))}
          {scoped && (
            <span className="text-caption text-muted-foreground">
              · countries <span className="font-mono text-foreground">{countries}</span> · years{" "}
              <span className="font-mono text-foreground">{years}</span>
            </span>
          )}
          {editable && (
            <>
              <Button size="sm" variant="ghost" onClick={() => setEditing(true)} disabled={!user}>
                <Pencil aria-hidden /> Edit
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={!user || edit.isPending}
                onClick={() =>
                  edit.mutate(
                    { id: source.id, user, remove: true },
                    { onSuccess: () => toast.success("Source removed from the proposal"), onError: (e) => toast.error(e.message) },
                  )
                }
              >
                <Trash2 aria-hidden /> Remove
              </Button>
            </>
          )}
          {source.approval_status === "approved" && (
            <Button
              size="sm"
              variant="outline"
              disabled={!user || collect.isPending}
              onClick={() =>
                collect.mutate(
                  { id: source.id, user },
                  {
                    onSuccess: (r) =>
                      r.queued
                        ? toast.success("Collection queued", { description: "Results appear on the Ingest page." })
                        : toast.error(r.detail || "Could not queue the job"),
                    onError: (e) => toast.error(e.message),
                  },
                )
              }
            >
              <Play aria-hidden /> Collect again
            </Button>
          )}
        </div>
      )}
    </li>
  );
}

export function LiveDiscoverView() {
  const topics = useTopics();
  const create = useCreateTopic();
  const [user, setUser] = useReviewerName();
  const [nameDraft, setNameDraft] = useState("");
  const [text, setText] = useState("");
  const name = user || nameDraft.trim();

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name) return toast.error("Enter your name first");
    if (!user) setUser(name);
    create.mutate(
      { text: text.trim(), user: name },
      {
        onSuccess: (t) => {
          setText("");
          toast.success(`Proposed ${t.sources.length} source(s) for G1`, {
            description: t.llm_used ? "Planned with the hosted LLM." : "Planned with the rule-based planner (no LLM key set).",
          });
        },
        onError: (err) => toast.error(err.message),
      },
    );
  };

  return (
    <StageFrame id="discover">
      <form onSubmit={submit} className="space-y-4 rounded-lg border border-border bg-surface p-5">
        <div className="grid gap-4 sm:grid-cols-[1fr_16rem]">
          <div className="space-y-1.5">
            <Label htmlFor="topic">Describe a topic</Label>
            <Input
              id="topic"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="e.g. electricity access in rural India since 2000"
              minLength={3}
              maxLength={500}
              required
            />
          </div>
          {user ? (
            <div className="space-y-1.5">
              <Label>Acting as</Label>
              <p className="py-1.5 text-body">{user}</p>
            </div>
          ) : (
            <NameField name={nameDraft} setName={setNameDraft} />
          )}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="max-w-prose text-caption text-muted-foreground">
            Only known open-data connectors are proposed, each with its licence. Nothing is collected until a person
            approves the list at G1.
          </p>
          <Button type="submit" disabled={create.isPending || text.trim().length < 3}>
            <Search aria-hidden /> Propose sources
          </Button>
        </div>
      </form>

      <section aria-labelledby="topics-heading" className="space-y-3">
        <h2 id="topics-heading" className="text-subsection">
          Topics
        </h2>
        {topics.isLoading ? (
          <ListSkeleton rows={3} />
        ) : topics.isError ? (
          <ErrorState error={topics.error} onRetry={() => topics.refetch()} />
        ) : !topics.data?.items.length ? (
          <EmptyState icon={Compass} title="No topics yet" description="Describe a topic above to get a proposed source list." />
        ) : (
          <ul className="space-y-4">
            {topics.data.items.map((t) => (
              <li key={t.id} className="rounded-lg border border-border bg-surface p-5">
                <div className="mb-3 flex flex-wrap items-start justify-between gap-2 border-b border-border pb-3">
                  <div>
                    <p className="text-body font-medium">{t.text}</p>
                    <p className="text-caption text-muted-foreground">
                      {t.created_by} · <Time value={t.created_at} relative /> ·{" "}
                      {t.llm_used ? "planned by the hosted LLM" : "planned by rules"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge tone={STATUS_TONE[t.status] ?? "neutral"} label={`G1 ${t.status}`} />
                    {t.status === "proposed" && t.review_item_id && (
                      <Button asChild size="sm" variant="outline">
                        <Link href="/reviews">Review at G1</Link>
                      </Button>
                    )}
                  </div>
                </div>
                {t.sources.length ? (
                  <ul className="divide-y divide-border">
                    {t.sources
                      .filter((s) => s.approval_status !== "removed")
                      .map((s) => (
                        <SourceRow key={s.id} source={s} topic={t} user={user} />
                      ))}
                  </ul>
                ) : (
                  <p className="text-caption text-muted-foreground">No known connector matches this topic yet.</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </StageFrame>
  );
}
