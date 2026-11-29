import type { Locale, PresetId, Proto } from "./types";

const K_PROTO = "mira.hub.v3.proto", K_PRESET = "mira.hub.v3.preset", K_LOCALE = "mira.hub.v3.locale";
// NOTE: these keys are separate from "mira.hub.appearance.v1" on purpose: prototypes must never write the user's appearance prefs.
const get = (k: string) => { try { return window.localStorage.getItem(k); } catch { return null; } };
const set = (k: string, v: string) => { try { window.localStorage.setItem(k, v); } catch { /* ignore */ } };

export function isV3Requested(): boolean {
  const q = new URLSearchParams(window.location.search); if (q.get("legacy") === "1") return false;
  return q.has("proto") || q.get("v3") === "1" || !!get(K_PROTO);
}
export function readProto(): Proto { const q = new URLSearchParams(window.location.search).get("proto")?.toUpperCase(); const s = (q || get(K_PROTO) || "A").toUpperCase(); return s === "B" || s === "C" ? (s as Proto) : "A"; }
export function writeProto(p: Proto) { set(K_PROTO, p); }
export function showProtoSwitch(): boolean { return !!(import.meta as any).env?.DEV || new URLSearchParams(window.location.search).has("proto"); }
export function readPreset(): PresetId { const s = get(K_PRESET); return s === "developer" || s === "admin" || s === "research" ? s : "personal"; }
export function writePreset(p: PresetId) { set(K_PRESET, p); }
export function readLocale(): Locale { const q = new URLSearchParams(window.location.search).get("lang"); const s = q || get(K_LOCALE); return s === "vi" ? "vi" : "en"; }
export function writeLocale(l: Locale) { set(K_LOCALE, l); }
/** ?scale=1.25 (0.875–1.25) lets reviewers/screenshot tools check text scaling in the prototypes. */
export function readScale(): number | null { const q = new URLSearchParams(window.location.search).get("scale"); const n = q ? parseFloat(q) : NaN; return Number.isFinite(n) ? Math.min(1.25, Math.max(0.875, n)) : null; }
