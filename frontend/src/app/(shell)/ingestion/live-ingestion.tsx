"use client";

import { Database, EyeOff, FileUp, Upload } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, ListSkeleton, TableSkeleton } from "@/components/feedback/states";
import { StageFrame } from "@/components/stage/stage-frame";
import { StatusBadge, type Tone } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Time } from "@/components/ui/time";
import type { Schemas } from "@/lib/api/client";
import { useAddDatabaseSource, useBronzePreview, useExcludeObjects, useReviews, useRuns, useUpload } from "@/lib/api/hooks";
import { formatInt } from "@/lib/format";
import { useReviewerName } from "@/lib/reviewer";
import { cn } from "@/lib/utils";

type Run = Schemas["RunOut"];

const RUN_TONE: Record<string, Tone> = { queued: "neutral", running: "info", succeeded: "success", failed: "danger" };
const REVIEW_TONE: Record<string, Tone> = {
  pending: "warning",
  approved: "success",
  auto_approved: "success",
  rejected: "danger",
  superseded: "neutral",
};

function bytes(n: number | null | undefined): string {
  if (n == null) return "–";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KiB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MiB`;
}

function UploadPanel({ user }: { user: string }) {
  const upload = useUpload();
  const [file, setFile] = useState<File | null>(null);
  return (
    <form
      className="space-y-3 rounded-lg border border-border bg-surface p-5"
      onSubmit={(e) => {
        e.preventDefault();
        if (!file) return;
        upload.mutate(
          { file, user },
          {
            onSuccess: (run) => {
              setFile(null);
              toast.success(`Landed ${run.objects.length} item(s) in Bronze`, { description: run.source_name });
            },
            onError: (err) => toast.error(err.message),
          },
        );
      }}
    >
      <h2 className="flex items-center gap-2 text-subsection">
        <FileUp aria-hidden className="size-4" /> Upload a file
      </h2>
      <p className="text-caption text-muted-foreground">
        CSV, Excel, JSON, Parquet, PDF or images, up to 100 MiB. The type is checked from the content, not the name.
      </p>
      <Input
        type="file"
        aria-label="File to upload"
        accept=".csv,.tsv,.txt,.xlsx,.xls,.json,.jsonl,.ndjson,.parquet,.pdf,.png,.jpg,.jpeg,.tif,.tiff"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
      />
      <Button type="submit" disabled={!file || !user || upload.isPending}>
        <Upload aria-hidden /> {upload.isPending ? "Uploading…" : "Upload to Bronze"}
      </Button>
    </form>
  );
}

function DatabasePanel({ user }: { user: string }) {
  const add = useAddDatabaseSource();
  const [f, setF] = useState({ engine: "postgres", host: "", port: "5432", database: "", username: "", password: "", table: "", schema_name: "" });
  const [save, setSave] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((p) => ({ ...p, [k]: e.target.value }));
  return (
    <form
      className="space-y-3 rounded-lg border border-border bg-surface p-5"
      onSubmit={(e) => {
        e.preventDefault();
        add.mutate(
          {
            user,
            engine: f.engine as "postgres" | "mysql",
            host: f.host,
            port: Number(f.port),
            database: f.database,
            username: f.username,
            password: f.password,
            table: f.table,
            schema_name: f.schema_name || null,
            row_limit: 100_000,
            save_credentials: save,
          },
          {
            onSuccess: (r) => {
              setF((p) => ({ ...p, password: "" }));
              if (r.queued) toast.success("Table read queued", { description: "It appears below when done." });
              else toast.error("Saved, but the job queue is not reachable");
            },
            onError: (err) => toast.error(err.message),
          },
        );
      }}
    >
      <h2 className="flex items-center gap-2 text-subsection">
        <Database aria-hidden className="size-4" /> Read a table from your database
      </h2>
      <p className="text-caption text-muted-foreground">
        Read-only, first 100,000 rows. Use an account that can only read. The password is encrypted and, unless you
        save it, discarded after the read.
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="space-y-1.5">
          <Label htmlFor="db-engine">Engine</Label>
          <select
            id="db-engine"
            className="h-9 w-full rounded-md border border-input bg-background px-2 text-body"
            value={f.engine}
            onChange={(e) => setF((p) => ({ ...p, engine: e.target.value, port: e.target.value === "mysql" ? "3306" : "5432" }))}
          >
            <option value="postgres">PostgreSQL</option>
            <option value="mysql">MySQL</option>
          </select>
        </div>
        {(
          [
            ["host", "Host"],
            ["port", "Port"],
            ["database", "Database"],
            ["schema_name", "Schema (optional)"],
            ["table", "Table"],
            ["username", "User"],
          ] as const
        ).map(([k, label]) => (
          <div key={k} className="space-y-1.5">
            <Label htmlFor={`db-${k}`}>{label}</Label>
            <Input id={`db-${k}`} value={f[k]} onChange={set(k)} required={k !== "schema_name"} autoComplete="off" />
          </div>
        ))}
        <div className="space-y-1.5">
          <Label htmlFor="db-password">Password</Label>
          <Input id="db-password" type="password" value={f.password} onChange={set("password")} required autoComplete="off" />
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-body">
          <Switch checked={save} onCheckedChange={setSave} aria-label="Save credentials for later reads" />
          Save credentials (encrypted) for later reads
        </label>
        <Button type="submit" disabled={!user || add.isPending}>
          Read table
        </Button>
      </div>
    </form>
  );
}

function Preview({ objectId }: { objectId: string }) {
  const p = useBronzePreview(objectId);
  if (p.isLoading) return <TableSkeleton rows={5} columns={4} />;
  if (p.isError) return <ErrorState error={p.error} onRetry={() => p.refetch()} />;
  if (!p.data) return null;
  if (!p.data.tables.length)
    return <p className="text-caption text-muted-foreground">{p.data.notes.join(" ") || "No table preview."}</p>;
  return (
    <div className="space-y-4">
      <p className="text-caption text-muted-foreground">
        {p.data.kind}
        {p.data.encoding && ` · ${p.data.encoding}`}
        {p.data.delimiter && ` · delimiter "${p.data.delimiter === "\t" ? "tab" : p.data.delimiter}"`}
        {" · "}
        {p.data.sha256_verified ? "checksum verified" : "CHECKSUM MISMATCH"}
        {p.data.notes.length > 0 && ` · ${p.data.notes.join("; ")}`}
      </p>
      {p.data.tables.map((t) => (
        <div key={t.name} className="space-y-1.5">
          <p className="text-caption">
            <span className="font-medium">{t.name}</span> · {formatInt(t.row_count)} rows × {t.column_count} columns
            {t.masked_columns.length > 0 && (
              <span className="ml-2 inline-flex items-center gap-1 text-warning">
                <EyeOff aria-hidden className="size-3.5" /> masked: {t.masked_columns.join(", ")}
              </span>
            )}
          </p>
          <div className="max-h-80 overflow-auto rounded-md border border-border">
            <table className="w-full text-data">
              <thead className="sticky top-0 bg-surface-2">
                <tr>
                  {t.columns.map((c) => (
                    <th key={c} scope="col" className="border-b border-border px-2 py-1.5 text-left font-medium">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {t.rows.map((r, i) => (
                  // Preview rows have no ids; the row position is stable for this read-only view.
                  <tr key={i} className="border-b border-border last:border-0">
                    {r.map((v, j) => (
                      <td key={j} className="px-2 py-1 font-mono whitespace-nowrap">
                        {v}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </div>
  );
}

function RunDetail({ run, reviewStatus, user }: { run: Run; reviewStatus?: string; user: string }) {
  const [selected, setSelected] = useState<string | null>(run.objects[0]?.object.id ?? null);
  const [drop, setDrop] = useState<string[]>([]);
  const [reason, setReason] = useState("");
  const exclude = useExcludeObjects();
  const canDrop = reviewStatus === "pending";
  return (
    <div className="space-y-4">
      <ul className="divide-y divide-border rounded-md border border-border">
        {run.objects.map(({ object: o, duplicate, original_name }) => (
          <li key={o.id} className={cn("flex flex-wrap items-center gap-3 px-3 py-2", selected === o.id && "bg-surface-2")}>
            {canDrop && !o.excluded && (
              <input
                type="checkbox"
                aria-label={`Drop ${original_name}`}
                checked={drop.includes(o.id)}
                onChange={(e) => setDrop((d) => (e.target.checked ? [...d, o.id] : d.filter((x) => x !== o.id)))}
              />
            )}
            <button type="button" className="min-w-0 flex-1 text-left" onClick={() => setSelected(o.id)}>
              <span className="font-mono text-data">{original_name}</span>
              <span className="ml-2 text-caption text-muted-foreground">
                {String(o.meta.kind ?? "")} · {bytes(o.size)}
                {o.row_count != null && ` · ${formatInt(o.row_count)} rows`}
                {o.sheet_names.length > 0 && ` · sheets: ${o.sheet_names.join(", ")}`}
              </span>
            </button>
            <span className="font-mono text-caption text-muted-foreground" title={o.sha256}>
              {o.sha256.slice(0, 12)}…
            </span>
            {duplicate && <StatusBadge tone="info" label="Already in Bronze" />}
            {o.pii_flags.length > 0 && <StatusBadge tone="warning" label="Personal data" />}
            {o.needs_ocr && <StatusBadge tone="accent" label="Goes to OCR" />}
            {o.excluded && <StatusBadge tone="neutral" label="Dropped" />}
          </li>
        ))}
      </ul>
      {canDrop && drop.length > 0 && (
        <div className="flex flex-wrap items-end gap-2 rounded-md border border-warning/40 bg-warning-soft p-3">
          <div className="min-w-64 flex-1 space-y-1.5">
            <Label htmlFor="drop-reason">Why drop {drop.length} item(s)? (Bronze keeps them)</Label>
            <Input id="drop-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          <Button
            variant="outline"
            disabled={!reason.trim() || !user || exclude.isPending}
            onClick={() =>
              exclude.mutate(
                { runId: run.id, user, objectIds: drop, reason },
                {
                  onSuccess: () => {
                    setDrop([]);
                    setReason("");
                    toast.success("Dropped from the pipeline", { description: "Now decide the G2 review." });
                  },
                  onError: (e) => toast.error(e.message),
                },
              )
            }
          >
            Drop from pipeline
          </Button>
        </div>
      )}
      {selected && <Preview objectId={selected} />}
    </div>
  );
}

export function LiveIngestionView() {
  const runs = useRuns();
  const g2 = useReviews(undefined, "G2");
  const [user, setUser] = useReviewerName();
  const [nameDraft, setNameDraft] = useState("");
  const [openRun, setOpenRun] = useState<string | null>(null);
  const reviewStatus = new Map((g2.data?.items ?? []).map((r) => [r.id, r.status]));
  const actor = user || nameDraft.trim();

  return (
    <StageFrame id="ingestion">
      {!user && (
        <div className="flex flex-wrap items-end gap-2 rounded-lg border border-border bg-surface p-4">
          <div className="min-w-64 space-y-1.5">
            <Label htmlFor="ingest-name">Your name (shown in the audit log)</Label>
            <Input id="ingest-name" value={nameDraft} onChange={(e) => setNameDraft(e.target.value)} />
          </div>
          <Button variant="outline" disabled={!nameDraft.trim()} onClick={() => setUser(nameDraft.trim())}>
            Remember
          </Button>
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <UploadPanel user={actor} />
        <DatabasePanel user={actor} />
      </div>

      <section aria-labelledby="runs-heading" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 id="runs-heading" className="text-subsection">
            What landed
          </h2>
          <Button asChild size="sm" variant="outline">
            <Link href="/reviews">Open G2 reviews</Link>
          </Button>
        </div>
        {runs.isLoading ? (
          <ListSkeleton rows={4} />
        ) : runs.isError ? (
          <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
        ) : !runs.data?.items.length ? (
          <EmptyState icon={Upload} title="Nothing landed yet" description="Upload a file, read a table, or approve sources on Discover." />
        ) : (
          <ul className="space-y-3">
            {runs.data.items.map((run) => {
              const status = run.review_item_id ? reviewStatus.get(run.review_item_id) : undefined;
              const open = openRun === run.id;
              return (
                <li key={run.id} className="rounded-lg border border-border bg-surface">
                  <button
                    type="button"
                    aria-expanded={open}
                    onClick={() => setOpenRun(open ? null : run.id)}
                    className="flex w-full flex-wrap items-center gap-3 p-4 text-left"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="font-medium">{run.source_name}</span>
                      <span className="ml-2 text-caption text-muted-foreground">
                        {run.objects.length} item(s) · {formatInt(run.rows ?? 0)} rows · {bytes(run.bytes)} ·{" "}
                        <Time value={run.created_at} relative />
                      </span>
                      {run.error && <span className="block text-caption text-danger">{run.error}</span>}
                    </span>
                    <StatusBadge tone={RUN_TONE[run.status] ?? "neutral"} label={run.status} />
                    {status && <StatusBadge tone={REVIEW_TONE[status] ?? "neutral"} label={`G2 ${status.replace("_", " ")}`} />}
                  </button>
                  {open && (
                    <div className="border-t border-border p-4">
                      <RunDetail run={run} reviewStatus={status} user={actor} />
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </StageFrame>
  );
}
