import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ChartSkeleton } from "@/components/feedback/states";
import { formatShortDate } from "@/lib/format";
import { FAILED_RULES, QUALITY_DIMENSIONS, QUALITY_OVERALL, QUALITY_PREVIOUS, QUALITY_TREND } from "@/lib/sample/harbour-mutual";

import { ChartCard, SimpleTable, TrendLine } from "./charts";
import { DimensionBars } from "./dimension-bars";
import { ScoreGauge } from "./score-gauge";
import { Sparkline } from "./sparkline";

const meta = { title: "Charts/Quality" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

export const Gauge: Story = { render: () => <ScoreGauge value={QUALITY_OVERALL} previous={QUALITY_PREVIOUS} /> };
export const GaugeLow: Story = { render: () => <ScoreGauge value={41.3} previous={44.0} /> };
export const GaugeFirstRun: Story = { name: "Gauge: no previous run", render: () => <ScoreGauge value={72.9} /> };
export const GaugeReplay: Story = {
  render: function Replay() {
    const [k, setK] = useState(0);
    return (
      <div className="space-y-3">
        <Button variant="outline" size="sm" onClick={() => setK(k + 1)}>
          Replay
        </Button>
        <ScoreGauge key={k} value={QUALITY_OVERALL} previous={QUALITY_PREVIOUS} />
      </div>
    );
  },
};

export const Dimensions: Story = {
  render: () => (
    <div className="max-w-lg">
      <DimensionBars dimensions={QUALITY_DIMENSIONS} target={85} />
    </div>
  ),
};

export const Sparklines: Story = {
  render: () => (
    <ul className="space-y-2">
      {FAILED_RULES.map((r) => (
        <li key={r.id} className="flex items-center gap-4">
          <span className="w-72 text-small">{r.rule}</span>
          <Sparkline values={r.history} label={`${r.rule}: failed rows`} />
        </li>
      ))}
    </ul>
  ),
};

function Trend() {
  return (
    <div className="max-w-xl">
      <ChartCard
        title="Overall quality, last 8 runs"
        unit="score out of 100"
        updatedAt="2026-12-08T07:42:00Z"
        chart={
          <TrendLine
            data={QUALITY_TREND}
            xKey="run"
            yKey="score"
            name="Quality score"
            domain={[60, 100]}
            target={{ value: 85, label: "Target 85" }}
            formatX={formatShortDate}
          />
        }
        table={<SimpleTable headers={["Run", "Score"]} rows={QUALITY_TREND.map((r) => [r.run, r.score.toFixed(1)])} />}
      />
    </div>
  );
}

export const TrendChart: Story = { render: () => <Trend /> };
export const TrendLoading: Story = { render: () => <ChartSkeleton /> };
export const Dark: Story = {
  render: () => (
    <div className="flex flex-wrap items-start gap-8">
      <ScoreGauge value={QUALITY_OVERALL} previous={QUALITY_PREVIOUS} />
      <div className="w-96">
        <DimensionBars dimensions={QUALITY_DIMENSIONS} target={85} />
      </div>
      <Trend />
    </div>
  ),
  globals: { theme: "dark" },
};
