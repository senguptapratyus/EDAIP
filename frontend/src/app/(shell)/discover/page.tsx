import type { Metadata } from "next";

import { DemoOrLive } from "@/components/stage/demo-or-live";

import { DiscoverView } from "./discover-view";
import { LiveDiscoverView } from "./live-discover";

export const metadata: Metadata = { title: "Discover" };

export default function Page() {
  return <DemoOrLive demo={<DiscoverView />} live={<LiveDiscoverView />} />;
}
