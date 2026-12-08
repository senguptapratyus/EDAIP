import type { Metadata } from "next";

import { DemoOrLive } from "@/components/stage/demo-or-live";

import { IngestView } from "./ingestion-view";
import { LiveIngestionView } from "./live-ingestion";

export const metadata: Metadata = { title: "Ingest" };

export default function Page() {
  return <DemoOrLive demo={<IngestView />} live={<LiveIngestionView />} />;
}
