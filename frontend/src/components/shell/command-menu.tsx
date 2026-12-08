"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { DESIGN_SYSTEM_TAB, GROUPS, TABS } from "@/lib/nav";

/** Ctrl/⌘ + K: jump to any tab by typing. */
export function CommandMenu({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const router = useRouter();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onOpenChange]);

  const go = (href: string) => {
    onOpenChange(false);
    router.push(href);
  };

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange} title="Go to" description="Search pages">
      <CommandInput placeholder="Where do you want to go?" />
      <CommandList>
        <CommandEmpty>No page matches.</CommandEmpty>
        {GROUPS.map((group) => (
          <CommandGroup key={group} heading={group}>
            {TABS.filter((t) => t.group === group).map((tab) => {
              const Icon = tab.icon;
              return (
                <CommandItem key={tab.id} value={`${tab.label} ${tab.description}`} onSelect={() => go(tab.href)}>
                  <Icon aria-hidden />
                  <span>{tab.label}</span>
                  {tab.status === "planned" ? (
                    <span className="ml-auto text-caption text-muted-foreground">Planned</span>
                  ) : null}
                </CommandItem>
              );
            })}
          </CommandGroup>
        ))}
        <CommandGroup heading="Help">
          <CommandItem value="design system tokens components" onSelect={() => go(DESIGN_SYSTEM_TAB.href)}>
            <DESIGN_SYSTEM_TAB.icon aria-hidden />
            <span>{DESIGN_SYSTEM_TAB.label}</span>
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
