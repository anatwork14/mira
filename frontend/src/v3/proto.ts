import type { Locale, PresetId } from "./types";

// v3 preferences live under their own keys. v3 code never writes "mira.hub.appearance.v1" (the legacy ThemeProvider owns that key).
const K_PRESET = "mira.hub.v3.preset", K_LOCALE = "mira.hub.v3.locale";
const get = (k: string) => { try { return window.localStorage.getItem(k); } catch { return null; } };
const set = (k: string, v: string) => { try { window.localStorage.setItem(k, v); } catch { /* ignore */ } };

/** v3 (Porcelain) is the default product UI; ?legacy=1 shows the old Hub 2.1 for comparison. */
export function isV3Requested(): boolean { return new URLSearchParams(window.location.search).get("legacy") !== "1"; }
export function readPreset(): PresetId { const s = get(K_PRESET); return s === "developer" || s === "admin" || s === "research" ? s : "personal"; }
export function writePreset(p: PresetId) { set(K_PRESET, p); }
export function readLocale(): Locale { const q = new URLSearchParams(window.location.search).get("lang"); const s = q || get(K_LOCALE); return s === "vi" ? "vi" : "en"; }
export function writeLocale(l: Locale) { set(K_LOCALE, l); }
/** ?scale=1.25 (0.875–1.25) lets reviewers check text scaling. */
export function readScale(): number | null { const q = new URLSearchParams(window.location.search).get("scale"); const n = q ? parseFloat(q) : NaN; return Number.isFinite(n) ? Math.min(1.25, Math.max(0.875, n)) : null; }
