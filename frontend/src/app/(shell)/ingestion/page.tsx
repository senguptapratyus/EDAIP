import type { Metadata } from "next";

import { IngestView } from "./ingestion-view";

export const metadata: Metadata = { title: "Ingest" };

export default function Page() {
  return <IngestView />;
}
