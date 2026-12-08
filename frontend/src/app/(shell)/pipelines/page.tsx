import type { Metadata } from "next";

import { PlannedPage } from "@/components/planned-page";

export const metadata: Metadata = { title: "Pipelines" };

export default function Page() {
  return <PlannedPage id="pipelines" />;
}
