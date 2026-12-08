import type { Metadata } from "next";

import { WarehouseView } from "./warehouse-view";

export const metadata: Metadata = { title: "Warehouse" };

export default function Page() {
  return <WarehouseView />;
}
