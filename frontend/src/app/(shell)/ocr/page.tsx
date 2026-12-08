import type { Metadata } from "next";

import { DemoOrLive } from "@/components/stage/demo-or-live";

import { OcrView } from "./ocr-view";
import { LiveOcrView } from "./live-ocr";

export const metadata: Metadata = { title: "Read scans" };

export default function Page() {
  return <DemoOrLive demo={<OcrView />} live={<LiveOcrView />} />;
}
