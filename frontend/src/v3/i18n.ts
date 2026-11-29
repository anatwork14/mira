import type { Locale } from "./types";
import { EN_CORE, VI_CORE } from "./i18n/core";
import { EN_WS, VI_WS } from "./i18n/workspace";
import { EN_PF, VI_PF } from "./i18n/platform";

type Dict = Record<string, string>;
const DICTS: Record<Locale, Dict> = { en: { ...EN_CORE, ...EN_WS, ...EN_PF }, vi: { ...VI_CORE, ...VI_WS, ...VI_PF } };

/** Directions/pages add their own strings (both locales) without touching the shared dictionary. */
export function registerStrings(en: Dict, vi: Dict): void { Object.assign(DICTS.en, en); Object.assign(DICTS.vi, vi); }

export function hasKey(locale: Locale, key: string): boolean { return key in DICTS[locale]; }
export function allKeys(locale: Locale): string[] { return Object.keys(DICTS[locale]); }

/** t3("en","x {n}",{n:2}). A missing key returns the key itself (visible in review, never blank). */
export function t3(locale: Locale, key: string, vars?: Record<string, string | number>): string {
  let s = DICTS[locale][key] ?? DICTS.en[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
}

/** Plain-language sentence for a reason code; unknown codes fall back to the raw code. */
export function reasonText(locale: Locale, code: string): string {
  const k = `reason.${code}`; return DICTS[locale][k] ?? DICTS.en[k] ?? code;
}
export function outcomeText(locale: Locale, raw?: string | null): string {
  if (!raw) return "—"; const k = `outcome.${raw}`; return DICTS[locale][k] ?? DICTS.en[k] ?? raw;
}
