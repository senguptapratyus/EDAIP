"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

/** A section of the design-system page: overline number, title, one line of purpose. */
export function Section({
  id,
  index,
  title,
  description,
  children,
}: {
  id: string;
  index: string;
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-20 space-y-5">
      <div className="border-b border-border-strong pb-2">
        <p className="font-mono text-caption text-muted-foreground">{index}</p>
        <h2 id={`${id}-title`} className="text-section">
          {title}
        </h2>
        {description ? <p className="mt-0.5 max-w-3xl text-muted-foreground">{description}</p> : null}
      </div>
      {children}
    </section>
  );
}

/** A labelled specimen: what it is on the left, the thing itself on the right. */
export function Specimen({ label, note, children, className }: { label: string; note?: string; children: ReactNode; className?: string }) {
  return (
    <div className={cn("grid gap-3 border-b border-border py-4 last:border-b-0 md:grid-cols-[12rem_1fr]", className)}>
      <div>
        <p className="text-small font-medium">{label}</p>
        {note ? <p className="mt-0.5 text-caption text-muted-foreground">{note}</p> : null}
      </div>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("rounded-lg border border-border bg-surface p-5", className)}>{children}</div>;
}

/* ---- live contrast: measured from the rendered colours, so it is right in both themes ---- */

function parseRgb(css: string): [number, number, number] | null {
  const m = css.match(/rgba?\(([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)/);
  if (m) return [Number(m[1]), Number(m[2]), Number(m[3])];
  const s = css.match(/color\(srgb ([\d.]+) ([\d.]+) ([\d.]+)/);
  if (s) return [Number(s[1]) * 255, Number(s[2]) * 255, Number(s[3]) * 255];
  return null;
}

function luminance([r, g, b]: [number, number, number]) {
  const f = (c: number) => {
    const v = c / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

export function contrast(a: [number, number, number], b: [number, number, number]) {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}

/** Resolve a CSS variable to rgb by letting the browser compute it. */
function useResolved(token: string, deps: unknown[]) {
  const ref = useRef<HTMLSpanElement>(null);
  const [rgb, setRgb] = useState<[number, number, number] | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    setRgb(parseRgb(getComputedStyle(ref.current).color));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { ref, rgb, probe: <span ref={ref} aria-hidden className="hidden" style={{ color: `var(${token})` }} /> };
}

export function useThemeKey() {
  const [key, setKey] = useState("");
  useEffect(() => {
    const el = document.documentElement;
    const update = () => setKey(el.className);
    update();
    const mo = new MutationObserver(update);
    mo.observe(el, { attributes: true, attributeFilter: ["class"] });
    return () => mo.disconnect();
  }, []);
  return key;
}

/** A colour swatch with its token name and the contrast it achieves against a background. */
export function Swatch({
  token,
  name,
  against = "--surface",
  min,
  kind = "text",
}: {
  token: string;
  name: string;
  against?: string;
  /** Minimum ratio this token must meet against `against`; omitted for surfaces. */
  min?: number;
  kind?: "text" | "mark" | "surface";
}) {
  const theme = useThemeKey();
  const fg = useResolved(token, [theme]);
  const bg = useResolved(against, [theme]);
  const ratio = fg.rgb && bg.rgb ? contrast(fg.rgb, bg.rgb) : null;
  const pass = ratio !== null && min !== undefined ? ratio >= min : undefined;
  return (
    <div className="flex items-center gap-3 py-1.5">
      {fg.probe}
      {bg.probe}
      <span
        aria-hidden
        className={cn("size-9 shrink-0 border border-border", kind === "mark" ? "rounded-full" : "rounded-sm")}
        style={{ background: `var(${token})` }}
      />
      <div className="min-w-0 flex-1">
        <p className="text-small font-medium">{name}</p>
        <p className="font-mono text-caption text-muted-foreground">{token}</p>
      </div>
      {min !== undefined ? (
        <p className="text-right font-mono text-caption tabular">
          <span className={pass ? "text-foreground" : "text-danger"}>{ratio ? ratio.toFixed(2) : "…"}:1</span>
          <span className="block text-muted-foreground">
            {pass === false ? "fails" : "≥"} {min} on {against.replace("--", "")}
          </span>
        </p>
      ) : null}
    </div>
  );
}
