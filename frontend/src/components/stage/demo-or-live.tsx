"use client";

import type { ReactNode } from "react";

import { useWorkspace } from "@/lib/workspace";

/** Shows the Harbour Mutual sample screen in demo mode, the screen backed by the live API otherwise. */
export function DemoOrLive({ demo, live }: { demo: ReactNode; live: ReactNode }) {
  const { demoMode } = useWorkspace();
  return <>{demoMode ? demo : live}</>;
}
