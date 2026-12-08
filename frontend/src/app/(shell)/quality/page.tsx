import type { Metadata } from "next";

import { QualityView } from "./quality-view";

export const metadata: Metadata = { title: "Quality" };

export default function Page() {
  return <QualityView />;
}
