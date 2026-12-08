import type { Metadata } from "next";

import { OcrView } from "./ocr-view";

export const metadata: Metadata = { title: "Read scans" };

export default function Page() {
  return <OcrView />;
}
