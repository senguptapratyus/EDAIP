"use client";

import { Bot, Boxes, ExternalLink, HeartPulse, ListChecks, RotateCcw, Settings2, SlidersHorizontal, Sparkles, UserRound } from "lucide-react";
import Link from "next/link";
import { useTheme } from "next-themes";
import { useId, useState } from "react";
import { toast } from "sonner";

import { ErrorState, ListSkeleton, PageHeader } from "@/components/feedback/states";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useHealth, useSeedDemo, useSystemInfo } from "@/lib/api/hooks";
import { useReviewerName } from "@/lib/reviewer";
import { useWorkspace } from "@/lib/workspace";

const COMPONENT_LABELS: Record<string, string> = {
  database: "Database (PostgreSQL)",
  object_store: "Object storage (MinIO)",
  queue: "Job queue (Redis)",
};

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-border/70 py-3 last:border-0">
      <dt className="text-body text-muted-foreground">{label}</dt>
      <dd className="text-right text-body">{children}</dd>
    </div>
  );
}

function Preferences() {
  const [reviewer, setReviewer] = useReviewerName();
  const [draft, setDraft] = useState<string | null>(null);
  const { theme, setTheme } = useTheme();
  const { demoMode, setDemoMode, density, setDensity, resetDemoWorkspace } = useWorkspace();
  const nameId = useId();
  const demoId = useId();
  const value = draft ?? reviewer;
  return (
    <Card id="preferences" className="scroll-mt-24">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UserRound aria-hidden className="size-4 text-muted-foreground" /> Your preferences</CardTitle>
        <CardDescription>Stored in this browser only.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <form
          className="space-y-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            setReviewer(value);
            setDraft(null);
            toast.success("Name saved", { description: "It will be recorded with your review decisions." });
          }}
        >
          <Label htmlFor={nameId}>Reviewer name</Label>
          <div className="flex gap-2">
            <Input id={nameId} value={value} onChange={(e) => setDraft(e.target.value)} placeholder="e.g. Priya Raman" />
            <Button type="submit" variant="outline" disabled={!value.trim() || value.trim() === reviewer}>Save</Button>
          </div>
          <p className="text-caption text-muted-foreground">
            There is no sign-in yet (planned). This name is what the audit log records for your decisions.
          </p>
        </form>
        <div className="flex flex-wrap gap-6">
          <div className="space-y-1.5">
            <Label>Theme</Label>
            <Select value={theme ?? "system"} onValueChange={setTheme}>
              <SelectTrigger className="w-44" aria-label="Theme"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="system">Follow system</SelectItem>
                <SelectItem value="light">Light</SelectItem>
                <SelectItem value="dark">Dark</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Default table density</Label>
            <Select value={density} onValueChange={(v) => setDensity(v as "comfortable" | "compact")}>
              <SelectTrigger className="w-44" aria-label="Default table density"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="comfortable">Comfortable (40 px)</SelectItem>
                <SelectItem value="compact">Compact (32 px)</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
        <div className="flex items-center justify-between gap-4 border-t border-border pt-4">
          <div className="space-y-0.5">
            <Label htmlFor={demoId}>Harbour Mutual demo workspace</Label>
            <p className="text-caption text-muted-foreground">
              Show sample datasets and interactive stage proposals across stages 1–10.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                resetDemoWorkspace();
                toast.success("Demo workspace reset");
              }}
            >
              <RotateCcw aria-hidden /> Reset
            </Button>
            <Switch id={demoId} checked={demoMode} onCheckedChange={setDemoMode} />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function SettingsPage() {
  const health = useHealth();
  const info = useSystemInfo();
  const seed = useSeedDemo();
  const t = info.data?.thresholds as
    | { mapping: { auto_approve: number }; ocr: { auto_approve: number }; review: { high_risk_reason_min_chars: number; max_affected_rows_in_item: number } }
    | undefined;
  const llm = info.data?.llm;

  return (
    <>
      <PageHeader icon={Settings2} title="Settings" description="System health, the optional LLM, review thresholds and gates, and your preferences." />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><HeartPulse aria-hidden className="size-4 text-muted-foreground" /> System health</CardTitle>
            <CardDescription>Checked every 30 seconds.</CardDescription>
          </CardHeader>
          <CardContent>
            {health.isError ? (
              <ErrorState title="Backend unreachable" error={health.error} onRetry={() => health.refetch()} />
            ) : health.isLoading || !health.data ? (
              <ListSkeleton rows={3} />
            ) : (
              <dl>
                {Object.entries(health.data.components).map(([name, c]) => (
                  <Row key={name} label={COMPONENT_LABELS[name] ?? name}>
                    <div className="flex flex-col items-end gap-1">
                      <StatusBadge tone={c.status === "ok" ? "success" : "danger"} label={c.status === "ok" ? "Running" : "Error"} />
                      <span className="text-caption text-muted-foreground tabular">{c.detail} · {c.latency_ms} ms</span>
                    </div>
                  </Row>
                ))}
                <Row label="Platform version"><span className="tabular">{health.data.version}</span></Row>
              </dl>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Bot aria-hidden className="size-4 text-muted-foreground" /> Language model (optional)</CardTitle>
            <CardDescription>Hosted, OpenAI-compatible. No local model is used. Everything works without it.</CardDescription>
          </CardHeader>
          <CardContent>
            {!llm ? (
              <ListSkeleton rows={2} />
            ) : (
              <>
                <dl>
                  <Row label="Status">
                    {llm.active ? (
                      <StatusBadge tone="success" label="Active" />
                    ) : (
                      <StatusBadge tone="neutral" label={llm.api_key_present ? "Disabled in config" : "Off · no API key"} />
                    )}
                  </Row>
                  <Row label="Provider"><span className="break-all">{llm.base_url}</span></Row>
                  <Row label="Model"><span className="font-mono text-caption">{llm.model}</span></Row>
                  <Row label="API key variable"><span className="font-mono text-caption">{llm.api_key_env}</span></Row>
                </dl>
                <div className="mt-4 rounded-lg bg-info-soft p-3 text-caption text-foreground/90">
                  <p className="font-medium text-info">What is shared with the provider</p>
                  <p className="mt-1">
                    Column names and types{llm.send_sample_values ? `, plus up to ${llm.max_sample_values} sample values per column` : " only (sample values are off)"}.
                    The model only proposes: it never changes data and never calculates report numbers.
                    {!llm.active ? ` To turn it on, add ${llm.api_key_env} to your .env file and restart.` : ""}
                  </p>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><SlidersHorizontal aria-hidden className="size-4 text-muted-foreground" /> Thresholds</CardTitle>
            <CardDescription>From the config registry (configs/defaults). At or above a threshold a fixed rule approves; the item is still logged and can be reviewed.</CardDescription>
          </CardHeader>
          <CardContent>
            {!t ? <ListSkeleton rows={2} /> : (
              <dl>
                <Row label="Mapping auto-approve"><span className="font-medium tabular">{t.mapping.auto_approve.toFixed(2)}</span></Row>
                <Row label="OCR auto-approve"><span className="font-medium tabular">{t.ocr.auto_approve.toFixed(2)}</span></Row>
                <Row label="High-risk reason, minimum length"><span className="tabular">{t.review.high_risk_reason_min_chars} characters</span></Row>
                <Row label="Affected rows kept per item"><span className="tabular">{t.review.max_affected_rows_in_item}</span></Row>
              </dl>
            )}
          </CardContent>
        </Card>

        <Preferences />

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><ListChecks aria-hidden className="size-4 text-muted-foreground" /> Review gates</CardTitle>
            <CardDescription>
              Provisional names from the brief; they will be checked against the plan document once it is available (configs/gates.yaml).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ol className="grid gap-3 sm:grid-cols-2">
              {info.data?.gates.map((g) => (
                <li key={g.id} className="flex gap-3 rounded-lg border border-border p-3">
                  <span className="flex h-7 min-w-9 items-center justify-center rounded-md bg-primary-soft text-caption font-semibold text-primary tabular">{g.id}</span>
                  <div className="min-w-0">
                    <p className="text-body font-medium">{g.name}</p>
                    <p className="text-caption text-muted-foreground">{g.description}</p>
                  </div>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Boxes aria-hidden className="size-4 text-muted-foreground" /> Developer tools</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button variant="outline" asChild><Link href="/design-system"><Boxes aria-hidden /> Design system</Link></Button>
            <Button variant="outline" asChild>
              <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer"><ExternalLink aria-hidden /> API documentation</a>
            </Button>
            {info.data?.env === "dev" ? (
              <Button
                variant="outline"
                disabled={seed.isPending}
                onClick={() => seed.mutate(undefined, {
                  onSuccess: (r) => toast.success(`Added ${r.total} demo review items`),
                  onError: (e) => toast.error("Could not add demo items", { description: e.message }),
                })}
              >
                <Sparkles aria-hidden /> Add demo review items
              </Button>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
