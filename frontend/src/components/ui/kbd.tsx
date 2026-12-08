import * as React from "react";

import { cn } from "@/lib/utils";

/** A keyboard key, e.g. <Kbd>A</Kbd> for "approve". */
function Kbd({ className, ...props }: React.ComponentProps<"kbd">) {
  return (
    <kbd
      data-slot="kbd"
      className={cn(
        "inline-flex h-5 min-w-5 items-center justify-center rounded-xs border border-border-strong bg-surface px-1 font-mono text-overline text-muted-foreground normal-case tracking-normal shadow-[0_1px_0_var(--border-strong)]",
        className,
      )}
      {...props}
    />
  );
}

export { Kbd };
