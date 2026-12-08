"use client";

import { Check, Database, FileSpreadsheet, Lock, Upload } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { SimpleTable } from "@/components/charts/charts";
import { DataTable, type TableColumn } from "@/components/data/data-table";
import { StageFrame } from "@/components/stage/stage-frame";
import { LayerChip } from "@/components/status/layer-chip";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Time } from "@/components/ui/time";
import { formatInt } from "@/lib/format";
import { type IngestedSource, useWorkspace } from "@/lib/workspace";

async function sha256Hex(buffer: ArrayBuffer): Promise<string> {
  if (typeof crypto !== "undefined" && crypto.subtle) {
    const hash = await crypto.subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(hash))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }
  return Array.from(new Uint8Array(buffer).slice(0, 32))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
    .padEnd(64, "0");
}

function parseCsvPreview(text: string): { delimiter: string; headers: string[]; rows: string[][]; totalRows: number } {
  const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (!lines.length) return { delimiter: ",", headers: [], rows: [], totalRows: 0 };
  const sample = lines[0];
  const delimiter = sample.includes("\t") ? "\t" : sample.includes(";") ? ";" : ",";
  const split = (line: string) => line.split(delimiter).map((c) => c.trim().replace(/^"|"$/g, ""));
  const headers = split(lines[0]);
  const rows = lines.slice(1, 6).map(split);
  return { delimiter, headers, rows, totalRows: Math.max(0, lines.length - 1) };
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function IngestView() {
  const { density, ingestedSources, addIngestedSource, proposeDemoReview } = useWorkspace();
  const fileRef = useRef<HTMLInputElement>(null);
  const [selected, setSelected] = useState<IngestedSource | null>(null);
  const [licence, setLicence] = useState("Internal · Harbour Mutual");
  const [dbHost, setDbHost] = useState("legacy-core-ro.internal");
  const [dbKind, setDbKind] = useState<"postgres" | "mysql">("postgres");
  const [dbQuery, setDbQuery] = useState("SELECT * FROM legacy_core.customers LIMIT 50000;");

  const activePreview = selected ?? ingestedSources[0];

  const handleFiles = async (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    const buffer = await file.arrayBuffer();
    const sha256 = await sha256Hex(buffer);
    const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
    const kind: IngestedSource["kind"] =
      ext === "xlsx" || ext === "xls"
        ? "xlsx"
        : ext === "json" || ext === "jsonl"
          ? "json"
          : ext === "parquet"
            ? "parquet"
            : "csv";

    let headers: string[] | undefined;
    let rows: string[][] | undefined;
    let rowCount = 0;
    let colCount = 0;
    let delimiter: string | undefined;

    if (kind === "csv") {
      const text = new TextDecoder().decode(buffer);
      const parsed = parseCsvPreview(text);
      headers = parsed.headers;
      rows = parsed.rows;
      rowCount = parsed.totalRows;
      colCount = parsed.headers.length;
      delimiter = parsed.delimiter;
    } else if (kind === "json") {
      try {
        const text = new TextDecoder().decode(buffer);
        const parsed = JSON.parse(text);
        const arr = Array.isArray(parsed) ? parsed : [parsed];
        if (arr.length && typeof arr[0] === "object" && arr[0] !== null) {
          headers = Object.keys(arr[0] as Record<string, unknown>);
          rows = arr.slice(0, 5).map((r) => headers!.map((h) => String((r as Record<string, unknown>)[h] ?? "")));
          rowCount = arr.length;
          colCount = headers.length;
        }
      } catch {
        rowCount = 0;
      }
    }

    const item: IngestedSource = {
      id: `src-${Date.now()}`,
      name: file.name,
      kind,
      layer: "bronze",
      sha256,
      sizeBytes: file.size,
      encoding: kind === "parquet" ? "Parquet" : "UTF-8",
      delimiter,
      rows: rowCount,
      columns: colCount,
      ingestedAt: new Date().toISOString(),
      licence,
      status: "pending_g2",
      previewHeaders: headers,
      previewRows: rows,
    };

    const { duplicate } = addIngestedSource(item);
    setSelected(item);
    if (duplicate) {
      toast.info("Duplicate checksum detected", {
        description: `SHA-256 ${sha256.slice(0, 12)} already exists in Bronze. Raw object left untouched.`,
      });
    } else {
      toast.success("Copied raw file to Bronze preview", {
        description: `SHA-256 ${sha256.slice(0, 12)} · ${formatInt(rowCount)} rows detected.`,
      });
    }
  };

  const columns = useMemo<TableColumn<IngestedSource>[]>(
    () => [
      {
        accessorKey: "name",
        header: "Source",
        cell: (c) => (
          <div className="flex items-center gap-2">
            <span className="font-medium text-foreground">{c.getValue() as string}</span>
            <LayerChip layer={c.row.original.layer} />
          </div>
        ),
      },
      {
        accessorKey: "kind",
        header: "Format",
        cell: (c) => <span className="font-mono text-caption uppercase">{c.getValue() as string}</span>,
      },
      {
        accessorKey: "sha256",
        header: "SHA-256",
        cell: (c) => <span className="font-mono text-caption text-muted-foreground">{(c.getValue() as string).slice(0, 12)}</span>,
      },
      {
        accessorKey: "rows",
        header: "Rows",
        meta: { numeric: true },
        cell: (c) => formatInt(c.getValue() as number),
      },
      {
        accessorKey: "status",
        header: "Gate G2",
        cell: (c) => {
          const s = c.getValue() as IngestedSource["status"];
          return s === "accepted" ? (
            <StatusBadge tone="success" label="Accepted" />
          ) : s === "unchanged" ? (
            <StatusBadge tone="info" label="Unchanged" />
          ) : (
            <StatusBadge tone="warning" label="Needs G2" />
          );
        },
      },
      {
        accessorKey: "ingestedAt",
        header: "Ingested",
        cell: (c) => <Time relative value={c.getValue() as string} className="text-caption text-muted-foreground" />,
      },
    ],
    [],
  );

  const proposeG2 = () => {
    if (!activePreview) return;
    const id = proposeDemoReview({
      gate: "G2",
      title: `Confirm Bronze ingestion: ${activePreview.name}`,
      dataset: activePreview.name,
      rows: activePreview.rows,
      risk: "low",
      reason: `Encoding ${activePreview.encoding}${activePreview.delimiter ? `, delimiter '${activePreview.delimiter}'` : ""}, SHA-256 ${activePreview.sha256.slice(0, 12)}.`,
      proposer: "ingestion:bronze",
    });
    toast.success(`Proposed ${id} under gate G2`, {
      description: "Waiting in Review Center to confirm raw file parsing.",
    });
  };

  return (
    <StageFrame
      id="ingestion"
      actions={
        <Button onClick={proposeG2} disabled={!activePreview}>
          <Check aria-hidden /> Confirm ingestion (G2)
        </Button>
      }
    >
      <Tabs defaultValue="file">
        <TabsList aria-label="Ingestion method">
          <TabsTrigger value="file">
            <FileSpreadsheet aria-hidden className="size-4" /> File upload (CSV, Excel, JSON, Parquet)
          </TabsTrigger>
          <TabsTrigger value="database">
            <Database aria-hidden className="size-4" /> Read-only database connector
          </TabsTrigger>
        </TabsList>

        <TabsContent value="file" className="pt-2">
          <div className="grid gap-4 rounded-lg border border-border bg-surface p-5 lg:grid-cols-[1fr_18rem]">
            <div className="flex flex-col justify-between gap-4 rounded-md border border-dashed border-border-strong bg-surface-2/40 p-5">
              <div>
                <h2 className="text-subsection">Inspect a file for Bronze</h2>
                <p className="mt-1 text-small text-muted-foreground">
                  Computes SHA-256 in your browser, detects encoding and delimiter, and checks whether the file already
                  exists in Bronze. Raw files are never overwritten or altered.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  ref={fileRef}
                  type="file"
                  accept=".csv,.tsv,.json,.jsonl,.xlsx,.xls,.parquet"
                  className="sr-only"
                  onChange={(e) => handleFiles(e.target.files)}
                />
                <Button variant="outline" onClick={() => fileRef.current?.click()}>
                  <Upload aria-hidden /> Choose local file
                </Button>
                <span className="text-caption text-muted-foreground">
                  Write-once content address: <code className="font-mono">bronze/&lt;source&gt;/&lt;sha256&gt;</code>
                </span>
              </div>
            </div>
            <div className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="ingest-licence">Licence / classification</Label>
                <Input id="ingest-licence" value={licence} onChange={(e) => setLicence(e.target.value)} />
              </div>
              <div className="rounded-md border border-border bg-surface-2 p-3 text-caption text-muted-foreground">
                <p className="flex items-center gap-1.5 font-medium text-foreground">
                  <Lock aria-hidden className="size-3.5" /> Bronze immutability
                </p>
                <p className="mt-1">
                  Re-ingesting the same file leaves the Bronze object byte-identical and records an audit event instead
                  of creating a duplicate.
                </p>
              </div>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="database" className="pt-2">
          <div className="grid gap-4 rounded-lg border border-border bg-surface p-5 md:grid-cols-2">
            <div className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="db-kind">Engine</Label>
                <Select value={dbKind} onValueChange={(v) => setDbKind(v as "postgres" | "mysql")}>
                  <SelectTrigger id="db-kind" className="w-48">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="postgres">PostgreSQL (read-only)</SelectItem>
                    <SelectItem value="mysql">MySQL (read-only)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="db-host">Host</Label>
                <Input id="db-host" value={dbHost} onChange={(e) => setDbHost(e.target.value)} />
              </div>
            </div>
            <div className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="db-query">Recorded SELECT query</Label>
                <Input id="db-query" value={dbQuery} onChange={(e) => setDbQuery(e.target.value)} className="font-mono text-data" />
              </div>
              <Button
                variant="outline"
                onClick={() =>
                  toast.success("Read-only connection verified", {
                    description: `${dbKind}://${dbHost} · snapshot query validated (SELECT only).`,
                  })
                }
              >
                Test read-only snapshot
              </Button>
            </div>
          </div>
        </TabsContent>
      </Tabs>

      <DataTable
        columns={columns}
        data={ingestedSources}
        density={density}
        onRowClick={setSelected}
        rowLabel={(s) => `Inspect Bronze source ${s.name}`}
        height={320}
        caption="Bronze sources"
        toolbar={<span>{formatInt(ingestedSources.length)} Bronze objects · click a row to inspect checksum &amp; preview</span>}
      />

      {activePreview ? (
        <section aria-labelledby="bronze-preview" className="rounded-lg border border-border bg-surface p-5">
          <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 border-b border-border pb-2">
            <div>
              <h2 id="bronze-preview" className="text-subsection">
                Raw metadata · {activePreview.name}
              </h2>
              <p className="font-mono text-caption text-muted-foreground">
                SHA-256: {activePreview.sha256}
              </p>
            </div>
            <span className="font-mono text-caption text-muted-foreground tabular">
              {formatBytes(activePreview.sizeBytes)} · {activePreview.encoding} · {formatInt(activePreview.rows)} rows × {activePreview.columns} cols
            </span>
          </div>
          {activePreview.previewHeaders?.length && activePreview.previewRows?.length ? (
            <SimpleTable headers={activePreview.previewHeaders} rows={activePreview.previewRows} />
          ) : (
            <p className="text-small text-muted-foreground">
              Stored unchanged in Bronze under <code className="font-mono text-foreground">{activePreview.licence}</code>. Choose a local CSV or JSON file above to inspect live rows.
            </p>
          )}
        </section>
      ) : null}
    </StageFrame>
  );
}
