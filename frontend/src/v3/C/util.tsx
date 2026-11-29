import React from "react";
import { reasonText } from "../i18n";
import type { Locale } from "../types";

/** Splits a translated template on {placeholders} and substitutes React nodes (so hosts/decisions can be bold). */
export function tpl(s: string, map: Record<string, React.ReactNode>): React.ReactNode[] {
  return s.split(/(\{\w+\})/g).map((part, i) => { const m = part.match(/^\{(\w+)\}$/); return m && m[1] in map ? <React.Fragment key={i}>{map[m[1]]}</React.Fragment> : part; });
}
/** Lower-cases the first letter of a sentence fragment unless it is a raw code (all caps/underscores). */
export function lowerFirst(s: string): string { return /^[A-Z0-9_]{4,}$/.test(s) ? s : s.charAt(0).toLocaleLowerCase() + s.slice(1); }
export function firstReason(locale: Locale, codes: string[]): string | null { return codes.length ? lowerFirst(reasonText(locale, codes[0])) : null; }
/** Last query chosen in the palette / "See related activity"; consumed once by ActivityC. Module-level on purpose: Route has no query field. */
let pendingQuery = "";
export function setActivityQuery(q: string) { pendingQuery = q; }
/** Read without consuming (React StrictMode runs state initialisers twice); ActivityC clears it in an effect after mount. */
export function peekActivityQuery(): string { return pendingQuery; }
export function clearActivityQuery() { pendingQuery = ""; }
export function shortDigest(d: string): string { return d.length > 20 ? `${d.slice(0, 10)}…${d.slice(-8)}` : d; }

/** Findings arrive in backend order; show the most severe first (DENY_ > WARN_ > others > ALLOW_). */
export function orderFindings(codes: string[]): string[] {
  const rank = (c: string) => (c.startsWith("DENY") ? 0 : c.startsWith("WARN") ? 1 : c.startsWith("ALLOW") ? 3 : 2);
  return [...codes].sort((a, b) => rank(a) - rank(b));
}
