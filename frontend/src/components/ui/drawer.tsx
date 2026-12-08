"use client";

import { cva, type VariantProps } from "class-variance-authority";
import type * as React from "react";

import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

/**
 * Drawer: details on demand. Opens from the right over the current page, so the list behind it
 * keeps its scroll position and selection. Built on the shadcn Sheet; adds widths and a scrolling
 * body between a fixed header and footer.
 */
const drawerVariants = cva("gap-0 p-0", {
  variants: {
    size: {
      md: "data-[side=right]:w-full data-[side=right]:sm:max-w-md",
      lg: "data-[side=right]:w-full data-[side=right]:sm:max-w-2xl",
      xl: "data-[side=right]:w-full data-[side=right]:sm:max-w-4xl",
    },
  },
  defaultVariants: { size: "lg" },
});

function DrawerContent({
  className,
  size,
  ...props
}: React.ComponentProps<typeof SheetContent> & VariantProps<typeof drawerVariants>) {
  return <SheetContent side="right" className={cn(drawerVariants({ size }), className)} {...props} />;
}

function DrawerHeader({ className, ...props }: React.ComponentProps<typeof SheetHeader>) {
  return <SheetHeader className={cn("gap-1 border-b border-border px-6 py-4 pr-12", className)} {...props} />;
}

function DrawerBody({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("min-h-0 flex-1 overflow-y-auto px-6 py-5", className)} {...props} />;
}

function DrawerFooter({ className, ...props }: React.ComponentProps<typeof SheetFooter>) {
  return (
    <SheetFooter
      className={cn("mt-0 flex-row justify-end gap-2 border-t border-border bg-surface-2 px-6 py-3", className)}
      {...props}
    />
  );
}

export {
  Sheet as Drawer,
  SheetTrigger as DrawerTrigger,
  SheetClose as DrawerClose,
  DrawerContent,
  DrawerHeader,
  DrawerBody,
  DrawerFooter,
  SheetTitle as DrawerTitle,
  SheetDescription as DrawerDescription,
};
