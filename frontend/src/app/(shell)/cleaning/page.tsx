import type { Metadata } from "next";

import { CleaningView } from "./cleaning-view";

export const metadata: Metadata = { title: "Cleaning" };

export default function Page() {
  return <CleaningView />;
}
