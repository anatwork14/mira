import type { Locale } from "./types";

/** Accepts ISO strings or epoch seconds/milliseconds; returns epoch ms (NaN when unparsable). */
export function toMs(ts: unknown): number {
  if (typeof ts === "number") return ts < 1e12 ? ts * 1000 : ts;
  if (typeof ts === "string" && ts) { const n = Date.parse(ts); return Number.isNaN(n) ? NaN : n; }
  return NaN;
}

export function relativeTime(locale: Locale, ts: unknown, now = Date.now()): string {
  const ms = toMs(ts); if (Number.isNaN(ms)) return "—";
  const diff = Math.round((ms - now) / 1000); const abs = Math.abs(diff);
  const rtf = new Intl.RelativeTimeFormat(locale === "vi" ? "vi" : "en", { numeric: "auto" });
  if (abs < 60) return rtf.format(Math.round(diff), "second");
  if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
  return rtf.format(Math.round(diff / 86400), "day");
}

export function absoluteTime(locale: Locale, ts: unknown): string {
  const ms = toMs(ts); if (Number.isNaN(ms)) return "—";
  return new Intl.DateTimeFormat(locale === "vi" ? "vi-VN" : "en-GB", { dateStyle: "medium", timeStyle: "medium" }).format(new Date(ms));
}

export function clockTime(ts: unknown): string {
  const ms = toMs(ts); if (Number.isNaN(ms)) return "—";
  const d = new Date(ms); const p = (n: number, w = 2) => String(n).padStart(w, "0");
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

export function formatNum(locale: Locale, n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
}
