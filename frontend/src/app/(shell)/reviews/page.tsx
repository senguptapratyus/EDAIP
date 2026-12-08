import type { Metadata } from "next";

import { ReviewCenter } from "./review-center";

export const metadata: Metadata = { title: "Review Center" };

export default function Page() {
  return <ReviewCenter />;
}
