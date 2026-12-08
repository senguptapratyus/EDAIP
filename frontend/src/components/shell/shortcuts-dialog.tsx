"use client";

import { Keyboard } from "lucide-react";

import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Kbd } from "@/components/ui/kbd";

interface ShortcutRow {
  keys: string[];
  description: string;
  scope: string;
}

const SHORTCUTS: ShortcutRow[] = [
  { keys: ["Ctrl", "K"], description: "Open command palette (pages, datasets, actions)", scope: "Everywhere" },
  { keys: ["?"], description: "Open or close keyboard shortcuts", scope: "Everywhere" },
  { keys: ["J"], description: "Select next review item", scope: "Review Center" },
  { keys: ["K"], description: "Select previous review item", scope: "Review Center" },
  { keys: ["A"], description: "Approve selected pending item (opens confirmation for high risk)", scope: "Review Center" },
  { keys: ["R"], description: "Reject selected pending item (opens confirmation for high risk)", scope: "Review Center" },
  { keys: ["Esc"], description: "Close open drawer, dialog or palette", scope: "Everywhere" },
];

export function ShortcutsDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Keyboard aria-hidden className="size-4 text-muted-foreground" />
            Keyboard shortcuts
          </DialogTitle>
          <DialogDescription>
            Shortcuts are inactive while typing inside an input, text area or select menu.
          </DialogDescription>
        </DialogHeader>
        <ul className="divide-y divide-border border-t border-border">
          {SHORTCUTS.map((s) => (
            <li key={s.description} className="flex items-center justify-between gap-4 py-2.5 text-small">
              <div className="min-w-0">
                <p className="text-foreground">{s.description}</p>
                <p className="text-caption text-muted-foreground">{s.scope}</p>
              </div>
              <span className="flex shrink-0 items-center gap-1">
                {s.keys.map((k) => (
                  <Kbd key={k}>{k}</Kbd>
                ))}
              </span>
            </li>
          ))}
        </ul>
      </DialogContent>
    </Dialog>
  );
}
