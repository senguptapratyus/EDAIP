"use client";

import { usePathname } from "next/navigation";
import { type ReactNode, useCallback, useState, useSyncExternalStore } from "react";

import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";

import { AppSidebar, SidebarNav } from "./app-sidebar";
import { BrandMark } from "./brand-mark";
import { CommandMenu } from "./command-menu";
import { TopBar } from "./top-bar";

const COLLAPSE_KEY = "edaip.sidebar-collapsed";
const collapseListeners = new Set<() => void>();
const subscribeCollapse = (cb: () => void) => {
  collapseListeners.add(cb);
  return () => collapseListeners.delete(cb);
};

export function AppShell({ children }: { children: ReactNode }) {
  const collapsed = useSyncExternalStore(
    subscribeCollapse,
    () => window.localStorage.getItem(COLLAPSE_KEY) === "1",
    () => false,
  );
  const toggle = useCallback(() => {
    window.localStorage.setItem(COLLAPSE_KEY, collapsed ? "0" : "1");
    collapseListeners.forEach((l) => l());
  }, [collapsed]);
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only z-(--z-toast) rounded-md bg-primary px-4 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <AppSidebar collapsed={collapsed} onToggle={toggle} />

      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetContent side="left" className="w-72 bg-sidebar p-0">
          <SheetHeader className="flex-row items-center gap-2.5 px-5 pt-5">
            <BrandMark />
            <SheetTitle>EDAIP</SheetTitle>
            <SheetDescription className="sr-only">Main navigation</SheetDescription>
          </SheetHeader>
          <SidebarNav collapsed={false} onNavigate={() => setMobileOpen(false)} />
        </SheetContent>
      </Sheet>

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onOpenMenu={() => setMobileOpen(true)} onOpenCommand={() => setCommandOpen(true)} />
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 outline-none sm:px-8">
          {/* Route change: a short fade and a 4px rise (fade only with reduced motion). */}
          <div key={pathname} className="animate-page-enter">
            {children}
          </div>
        </main>
      </div>
      <CommandMenu open={commandOpen} onOpenChange={setCommandOpen} />
    </div>
  );
}
