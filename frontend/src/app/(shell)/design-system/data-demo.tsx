"use client";

import { DiffViewer } from "@/components/data/diff-viewer";
import { SqlBlock } from "@/components/data/sql-block";
import { Button } from "@/components/ui/button";
import {
  CHAT_SAMPLE,
  CUSTOMER_COLUMNS,
  CUSTOMERS_AFTER,
  CUSTOMERS_BEFORE,
  FAILED_RULES,
} from "@/lib/sample/harbour-mutual";

import { Section } from "./parts";

export function DataSection() {
  return (
    <Section
      id="data"
      title="Data display"
      description="Rule-divided tables with 44px rows, mono before/after diffs, and read-only SQL blocks."
    >
      <div className="space-y-8">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-small">
            <thead>
              <tr className="border-b border-border-strong text-left text-caption font-medium text-muted-foreground">
                <th scope="col" className="py-2 pr-4">Rule</th>
                <th scope="col" className="px-4 py-2">Column</th>
                <th scope="col" className="px-4 py-2">Dimension</th>
                <th scope="col" className="px-4 py-2 text-right">Failed rows</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {FAILED_RULES.slice(0, 4).map((r) => (
                <tr key={r.id} className="h-11">
                  <td className="py-2 pr-4 font-medium">{r.rule}</td>
                  <td className="px-4 py-2 font-mono text-data">{r.column}</td>
                  <td className="px-4 py-2 capitalize text-muted-foreground">{r.dimension}</td>
                  <td className="px-4 py-2 text-right font-mono tabular">{r.failedRows.toLocaleString("en-GB")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <DiffViewer
          before={CUSTOMERS_BEFORE.slice(0, 4)}
          after={CUSTOMERS_AFTER.slice(0, 4)}
          columns={CUSTOMER_COLUMNS}
          keyColumn="customer_id"
          caption="Customers v3 -> v4"
        />

        <SqlBlock sql={CHAT_SAMPLE.sql} title="q_active_by_product" collapsible defaultOpen={false} />
      </div>
    </Section>
  );
}

export function StatesSection() {
  return (
    <Section
      id="states"
      title="Empty state"
      description="One plain sentence and one action. No illustrations, no icons in circles."
    >
      <div className="border-y border-border py-5">
        <p className="text-body text-muted-foreground">
          No quality findings yet for this dataset version.
        </p>
        <Button className="mt-3" variant="outline">
          Assess quality
        </Button>
      </div>
    </Section>
  );
}
