"use client";

import { Keyboard, Moon, Sparkles, Sun } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect } from "react";

import { LayerChip } from "@/components/status/layer-chip";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
  CommandShortcut,
} from "@/components/ui/command";
import { useDatasets } from "@/lib/api/hooks";
import { formatInt } from "@/lib/format";
import { DESIGN_SYSTEM_TAB, GROUPS, STAGE_TABS, TABS } from "@/lib/nav";
import { useWorkspace } from "@/lib/workspace";

/** Ctrl/⌘ + K: jump to any page, dataset or quick action. */
export function CommandMenu({
  open,
  onOpenChange,
  onOpenShortcuts,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onOpenShortcuts?: () => void;
}) {
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const { data: liveDatasets } = useDatasets();
  const { demoMode, setDemoMode, datasets: demoDatasets, datasetStages, setActiveDatasetId } = useWorkspace();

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
    <CommandDialog open={open} onOpenChange={onOpenChange} title="Go to" description="Search pages, datasets and actions">
      <CommandInput placeholder="Jump to a page, dataset or action…" />
      <CommandList>
        <CommandEmpty>No matching page, dataset or action.</CommandEmpty>

        {(liveDatasets?.items.length || demoMode) ? (
          <CommandGroup heading="Datasets">
            {liveDatasets?.items.map((d) => (
              <CommandItem
                key={d.id}
                value={`dataset ${d.name} ${d.topic} ${d.current_stage}`}
                onSelect={() => {
                  const stage = STAGE_TABS.find((s) => s.id === d.current_stage);
                  go(stage?.href ?? "/quality");
                }}
              >
                <span className="truncate font-medium">{d.name}</span>
                <span className="ml-auto font-mono text-caption text-muted-foreground">{d.current_stage}</span>
              </CommandItem>
            ))}
            {demoMode
              ? demoDatasets.map((d) => {
                  const stageId = datasetStages[d.id] ?? "quality";
                  const stage = STAGE_TABS.find((s) => s.id === stageId);
                  return (
                    <CommandItem
                      key={d.id}
                      value={`dataset ${d.name} ${d.table} ${d.layer} ${d.source}`}
                      onSelect={() => {
                        setActiveDatasetId(d.id);
                        go(stage?.href ?? "/quality");
                      }}
                    >
                      <span className="truncate font-medium">{d.name}</span>
                      <span className="font-mono text-caption text-muted-foreground">{d.table}</span>
                      <span className="ml-auto flex items-center gap-2">
                        <span className="font-mono text-caption text-muted-foreground tabular">{formatInt(d.rows)}</span>
                        <LayerChip layer={d.layer} version={d.version} />
                      </span>
                    </CommandItem>
                  );
                })
              : null}
          </CommandGroup>
        ) : null}

        <CommandSeparator />

        {GROUPS.map((group) => (
          <CommandGroup key={group} heading={group}>
            {TABS.filter((t) => t.group === group).map((tab) => {
              const Icon = tab.icon;
              return (
                <CommandItem key={tab.id} value={`${tab.label} ${tab.description}`} onSelect={() => go(tab.href)}>
                  <Icon aria-hidden />
                  <span>{tab.label}</span>
                  {tab.stage !== undefined ? (
                    <span className="ml-auto font-mono text-caption text-muted-foreground">{tab.gates[0]}</span>
                  ) : null}
                </CommandItem>
              );
            })}
          </CommandGroup>
        ))}

        <CommandSeparator />

        <CommandGroup heading="Actions & Help">
          <CommandItem
            value="toggle theme light dark"
            onSelect={() => {
              setTheme(theme === "dark" ? "light" : "dark");
              onOpenChange(false);
            }}
          >
            {theme === "dark" ? <Sun aria-hidden /> : <Moon aria-hidden />}
            <span>Switch to {theme === "dark" ? "light" : "dark"} theme</span>
          </CommandItem>
          <CommandItem
            value="toggle demo mode harbour mutual sample"
            onSelect={() => {
              setDemoMode(!demoMode);
              onOpenChange(false);
            }}
          >
            <Sparkles aria-hidden />
            <span>{demoMode ? "Turn off Harbour Mutual demo workspace" : "Load Harbour Mutual demo workspace"}</span>
          </CommandItem>
          {onOpenShortcuts ? (
            <CommandItem
              value="keyboard shortcuts help"
              onSelect={() => {
                onOpenChange(false);
                onOpenShortcuts();
              }}
            >
              <Keyboard aria-hidden />
              <span>Keyboard shortcuts</span>
              <CommandShortcut>?</CommandShortcut>
            </CommandItem>
          ) : null}
          <CommandItem value="design system tokens components" onSelect={() => go(DESIGN_SYSTEM_TAB.href)}>
            <DESIGN_SYSTEM_TAB.icon aria-hidden />
            <span>{DESIGN_SYSTEM_TAB.label}</span>
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
