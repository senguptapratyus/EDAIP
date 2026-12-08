"use client";

import { Check, Compass, Globe, Search, ShieldAlert, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { DataTable, type TableColumn } from "@/components/data/data-table";
import { StageFrame } from "@/components/stage/stage-frame";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatInt } from "@/lib/format";
import { useWorkspace } from "@/lib/workspace";

interface OpenSourceCandidate {
  id: string;
  title: string;
  publisher: string;
  connector: string;
  url: string;
  format: "Parquet" | "CSV" | "GeoJSON";
  licence: string;
  licenceAllowed: boolean;
  robotsAllowed: boolean;
  rateLimit: string;
  piiFlag: boolean;
  rows: number;
  topic: string;
  fields: string[];
}

const CANDIDATES: OpenSourceCandidate[] = [
  {
    id: "src-open-1",
    title: "Flood risk areas and coastal zones (2026)",
    publisher: "Environment Agency Open Data",
    connector: "data.gov.uk CKAN",
    url: "https://environment.data.gov.uk/flood-risk-areas.parquet",
    format: "Parquet",
    licence: "Open Government Licence v3.0",
    licenceAllowed: true,
    robotsAllowed: true,
    rateLimit: "60 req/min",
    piiFlag: false,
    rows: 3_418,
    topic: "flood risk",
    fields: ["zone_id", "river_basin", "flood_band", "annual_prob", "postcode_prefix", "updated_at", "geometry_wkt"],
  },
  {
    id: "src-open-2",
    title: "River level telemetry stations",
    publisher: "National Hydrology Service",
    connector: "Hydrology API",
    url: "https://environment.data.gov.uk/river-stations.csv",
    format: "CSV",
    licence: "Open Government Licence v3.0",
    licenceAllowed: true,
    robotsAllowed: true,
    rateLimit: "30 req/min",
    piiFlag: false,
    rows: 1_942,
    topic: "flood risk",
    fields: ["station_id", "river_name", "catchment", "stage_m", "warning_threshold_m", "measured_at"],
  },
  {
    id: "src-open-3",
    title: "Residential property flood claims directory",
    publisher: "Municipal Registry Mirror",
    connector: "Web crawl (sitemap)",
    url: "https://example.org/restricted/property-claims.csv",
    format: "CSV",
    licence: "No commercial reuse (NC-ND)",
    licenceAllowed: false,
    robotsAllowed: false,
    rateLimit: "Disallowed",
    piiFlag: true,
    rows: 18_400,
    topic: "flood risk",
    fields: ["owner_name", "street_address", "claim_year", "payout_gbp"],
  },
  {
    id: "src-open-4",
    title: "Insurer postcode exposure benchmark",
    publisher: "Open Insurance Commons",
    connector: "Open Data Portal",
    url: "https://example.org/open-data/postcode-exposure.csv",
    format: "CSV",
    licence: "CC BY 4.0",
    licenceAllowed: true,
    robotsAllowed: true,
    rateLimit: "120 req/min",
    piiFlag: false,
    rows: 9_850,
    topic: "insurance exposure",
    fields: ["postcode_district", "avg_sum_insured", "storm_index", "subsidence_band"],
  },
];

export function DiscoverView() {
  const { density, proposeDemoReview } = useWorkspace();
  const [topic, setTopic] = useState("flood risk");
  const [selected, setSelected] = useState<OpenSourceCandidate | null>(null);
  const [proposedIds, setProposedIds] = useState<string[]>([]);

  const filtered = useMemo(() => {
    const q = topic.trim().toLowerCase();
    if (!q) return CANDIDATES;
    return CANDIDATES.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        c.topic.toLowerCase().includes(q) ||
        c.publisher.toLowerCase().includes(q) ||
        c.licence.toLowerCase().includes(q),
    );
  }, [topic]);

  const columns = useMemo<TableColumn<OpenSourceCandidate>[]>(
    () => [
      {
        accessorKey: "title",
        header: "Source",
        cell: (c) => (
          <div>
            <p className="font-medium text-foreground">{c.getValue() as string}</p>
            <p className="text-caption text-muted-foreground">{c.row.original.publisher}</p>
          </div>
        ),
      },
      {
        accessorKey: "connector",
        header: "Connector",
        cell: (c) => <span className="text-muted-foreground">{c.getValue() as string}</span>,
      },
      {
        accessorKey: "licence",
        header: "Licence",
        cell: (c) => (
          <StatusBadge
            tone={c.row.original.licenceAllowed ? "success" : "danger"}
            label={c.getValue() as string}
          />
        ),
      },
      {
        id: "robots",
        header: "robots.txt",
        cell: (c) =>
          c.row.original.robotsAllowed ? (
            <StatusBadge tone="success" label={`Allowed · ${c.row.original.rateLimit}`} icon={ShieldCheck} />
          ) : (
            <StatusBadge tone="danger" label="Blocked · skipped" icon={ShieldAlert} />
          ),
      },
      {
        id: "pii",
        header: "PII check",
        cell: (c) =>
          c.row.original.piiFlag ? (
            <StatusBadge tone="warning" label="Personal data" />
          ) : (
            <StatusBadge tone="neutral" label="None detected" />
          ),
      },
      {
        accessorKey: "rows",
        header: "Est. rows",
        meta: { numeric: true },
        cell: (c) => formatInt(c.getValue() as number),
      },
    ],
    [],
  );

  const proposeSource = (item: OpenSourceCandidate) => {
    if (!item.robotsAllowed || !item.licenceAllowed) {
      toast.error("Source cannot be collected", {
        description: "robots.txt or licence forbids automated collection.",
      });
      return;
    }
    const id = proposeDemoReview({
      gate: "G1",
      title: `Accept open-data source: ${item.title}`,
      dataset: item.publisher,
      rows: item.rows,
      risk: item.piiFlag ? "high" : "low",
      reason: `Licence ${item.licence}; robots.txt allowed (${item.rateLimit}); PII ${item.piiFlag ? "flagged" : "none detected"}.`,
      proposer: "connector:open_data",
    });
    setProposedIds((prev) => [...prev, item.id]);
    setSelected(null);
    toast.success(`Proposed ${id} under gate G1`, {
      description: "Waiting in Review Center before anything is fetched into Bronze.",
    });
  };

  return (
    <StageFrame
      id="discover"
      actions={
        <Button
          variant="outline"
          onClick={() => setTopic("flood risk")}
        >
          <Globe aria-hidden /> Reset topic
        </Button>
      }
    >
      <form
        onSubmit={(e) => e.preventDefault()}
        className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:items-end"
      >
        <div className="flex-1 space-y-1.5">
          <Label htmlFor="discover-topic">Topic or open-data keyword</Label>
          <div className="relative">
            <Search aria-hidden className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              id="discover-topic"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. flood risk, insurance exposure"
              className="pl-8"
            />
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {["flood risk", "insurance exposure", ""].map((preset) => (
            <Button
              key={preset || "all"}
              type="button"
              size="sm"
              variant={topic === preset ? "secondary" : "outline"}
              onClick={() => setTopic(preset)}
            >
              {preset || "All sources"}
            </Button>
          ))}
        </div>
      </form>

      <DataTable
        columns={columns}
        data={filtered}
        density={density}
        onRowClick={setSelected}
        rowLabel={(r) => `Inspect source ${r.title}`}
        height={380}
        caption="Open-data candidates"
        empty="No open-data sources match that topic."
        toolbar={
          <span className="inline-flex items-center gap-2 text-small text-muted-foreground">
            <Compass aria-hidden className="size-4" />
            {formatInt(filtered.length)} sources checked against robots.txt, licence and PII rules
          </span>
        }
      />

      <Drawer open={selected !== null} onOpenChange={(o) => !o && setSelected(null)}>
        <DrawerContent size="md">
          <DrawerHeader>
            <DrawerTitle>{selected?.title}</DrawerTitle>
            <DrawerDescription>
              {selected?.publisher} · {selected?.format}
            </DrawerDescription>
          </DrawerHeader>
          {selected ? (
            <DrawerBody className="space-y-4">
              <dl className="grid grid-cols-[7.5rem_1fr] gap-y-2 text-small">
                <dt className="text-muted-foreground">URL</dt>
                <dd className="font-mono text-caption break-all">{selected.url}</dd>
                <dt className="text-muted-foreground">Licence</dt>
                <dd>{selected.licence}</dd>
                <dt className="text-muted-foreground">robots.txt</dt>
                <dd>{selected.robotsAllowed ? `Allowed (${selected.rateLimit})` : "Disallowed — collection skipped"}</dd>
                <dt className="text-muted-foreground">PII scan</dt>
                <dd>{selected.piiFlag ? "Personal data fields detected" : "No personal data detected"}</dd>
                <dt className="text-muted-foreground">Estimated rows</dt>
                <dd className="font-mono tabular">{formatInt(selected.rows)}</dd>
              </dl>
              <div>
                <h3 className="mb-1.5 text-small font-semibold">Detected schema fields</h3>
                <div className="flex flex-wrap gap-1.5">
                  {selected.fields.map((f) => (
                    <code key={f} className="rounded-xs border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-caption">
                      {f}
                    </code>
                  ))}
                </div>
              </div>
            </DrawerBody>
          ) : null}
          <DrawerFooter>
            <Button
              disabled={
                !selected ||
                !selected.robotsAllowed ||
                !selected.licenceAllowed ||
                proposedIds.includes(selected.id)
              }
              onClick={() => selected && proposeSource(selected)}
            >
              <Check aria-hidden />
              {selected && proposedIds.includes(selected.id)
                ? "Proposed for G1"
                : "Propose source (G1)"}
            </Button>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </StageFrame>
  );
}
