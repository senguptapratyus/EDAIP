import { APP_LOCALE } from "./i18n/locale";

const dateTime = new Intl.DateTimeFormat(APP_LOCALE, { dateStyle: "medium", timeStyle: "short" });
const integer = new Intl.NumberFormat(APP_LOCALE, { maximumFractionDigits: 0 });

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : dateTime.format(d);
}

export function formatRelative(value: string | null | undefined, now: Date = new Date()): string {
  if (!value) return "—";
  const d = new Date(value);
  const seconds = Math.round((now.getTime() - d.getTime()) / 1000);
  if (Number.isNaN(seconds)) return value;
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days} d ago`;
  return formatDateTime(value);
}

export function formatInt(n: number | null | undefined): string {
  return n === null || n === undefined ? "—" : integer.format(n);
}

export function formatScore(n: number | null | undefined): string {
  return n === null || n === undefined ? "—" : n.toFixed(2);
}

const fixedFormats = new Map<number, Intl.NumberFormat>();

/** A number with a fixed number of decimals, in the user's locale (1,234.5 / 1.234,5). */
export function formatNumber(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  let f = fixedFormats.get(digits);
  if (!f) {
    f = new Intl.NumberFormat(APP_LOCALE, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    fixedFormats.set(digits, f);
  }
  return f.format(n);
}

const shortDate = new Intl.DateTimeFormat(APP_LOCALE, { day: "numeric", month: "short" });

/** "8 Dec" style date for axes and compact lists. */
export function formatShortDate(value: string): string {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : shortDate.format(d);
}
