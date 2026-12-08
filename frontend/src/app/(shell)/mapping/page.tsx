import type { Metadata } from "next";

import { MappingView } from "./mapping-view";

export const metadata: Metadata = { title: "Mapping" };

export default function Page() {
  return <MappingView />;
}
