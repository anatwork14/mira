// Direction B (Graphite) internal helpers: shell context (list-pane portal slot), key bus, tabs, key/value, inspector frame.
import React, { createContext, useContext, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Copy, X } from "lucide-react";
import { useT, useV3 } from "../context";
import { absoluteTime, relativeTime } from "../time";
import type { PageId } from "../types";

// ---------------------------------------------------------------- shell context
export interface BShell { slot: HTMLElement | null; listOpen: boolean; }
export const BShellContext = createContext<BShell>({ slot: null, listOpen: true });
export const useBShell = () => useContext(BShellContext);

/** Renders its children into the shell's contextual list pane. Without a shell (tests, embedding) it renders inline. */
export function ListPortal({ children, label }: { children: React.ReactNode; label: string }) {
  const { slot, listOpen } = useBShell();
  const body = <section className="b-ctxlist" aria-label={label}>{children}</section>;
  if (!slot) return body;
  return listOpen ? createPortal(body, slot) : null;
}

// ---------------------------------------------------------------- key bus (Shell dispatches, pages subscribe)
export type BKey = "j" | "k" | "Enter" | "Escape" | "r" | "f" | "o";
export function emitBKey(key: BKey) { window.dispatchEvent(new CustomEvent("b-key", { detail: { key } })); }
export function useBKeys(handler: (key: BKey) => void, enabled = true) {
  const ref = useRef(handler); ref.current = handler;
  useEffect(() => {
    if (!enabled) return;
    const on = (e: Event) => ref.current((e as CustomEvent).detail.key as BKey);
    window.addEventListener("b-key", on); return () => window.removeEventListener("b-key", on);
  }, [enabled]);
}
/** j/k move the selection inside `ids`; Enter calls onOpen(selected). */
export function useListNav(ids: string[], selected: string | undefined, onSelect: (id: string) => void, onOpen?: (id: string) => void, enabled = true) {
  useBKeys((k) => {
    if (!ids.length) return;
    const i = selected ? ids.indexOf(selected) : -1;
    if (k === "j") onSelect(ids[Math.min(ids.length - 1, i + 1)]);
    else if (k === "k") onSelect(ids[Math.max(0, i <= 0 ? 0 : i - 1)]);
    else if (k === "Enter" && selected && onOpen) onOpen(selected);
  }, enabled);
}

// ---------------------------------------------------------------- small components
export function Tabs<T extends string>({ tabs, value, onChange, label }: { tabs: { id: T; label: React.ReactNode }[]; value: T; onChange: (t: T) => void; label: string }) {
  const id = useId();
  const onKey = (e: React.KeyboardEvent) => {
    const i = tabs.findIndex((x) => x.id === value); let n = -1;
    if (e.key === "ArrowRight") n = (i + 1) % tabs.length; else if (e.key === "ArrowLeft") n = (i - 1 + tabs.length) % tabs.length; else if (e.key === "Home") n = 0; else if (e.key === "End") n = tabs.length - 1;
    if (n >= 0) { e.preventDefault(); onChange(tabs[n].id); document.getElementById(`${id}-${tabs[n].id}`)?.focus(); }
  };
  return (
    <div className="b-tabs" role="tablist" aria-label={label} onKeyDown={onKey}>
      {tabs.map((t) => (
        <button key={t.id} id={`${id}-${t.id}`} type="button" role="tab" aria-selected={t.id === value} tabIndex={t.id === value ? 0 : -1} className="b-tab" onClick={() => onChange(t.id)}>{t.label}</button>
      ))}
    </div>
  );
}

export function KV({ rows }: { rows: { k: React.ReactNode; v: React.ReactNode; mono?: boolean }[] }) {
  return <dl className="b-kv">{rows.map((r, i) => <React.Fragment key={i}><dt className="t-caption v3-muted">{r.k}</dt><dd className={r.mono ? "v3-mono" : "t-body-small"}>{r.v}</dd></React.Fragment>)}</dl>;
}

export function Kbd({ children }: { children: React.ReactNode }) { return <kbd className="b-kbd">{children}</kbd>; }

export function CopyButton({ text, label }: { text: string; label: string }) {
  const t = useT(); const [done, setDone] = useState(false);
  return (
    <button type="button" className="v3-iconbtn b-copy" aria-label={`${t("common.copy")}: ${label}`} title={t("common.copy")}
      onClick={() => { try { void navigator.clipboard?.writeText(text); } catch { /* clipboard unavailable */ } setDone(true); window.setTimeout(() => setDone(false), 1500); }}>
      <Copy width={14} height={14} aria-hidden="true" /><span className="v3-visually-hidden" role="status">{done ? t("common.copied") : ""}</span>
    </button>
  );
}

/** Right inspector frame (420 px; overlay below 1280 px). Esc/Close handled by the page via useBKeys + onClose. */
export function Inspector({ title, subtitle, onClose, children, footer, label }: { title: React.ReactNode; subtitle?: React.ReactNode; onClose: () => void; children: React.ReactNode; footer?: React.ReactNode; label: string }) {
  const t = useT();
  return (
    <aside className="b-inspector" aria-label={label}>
      <header className="b-inspector__head">
        <div className="b-inspector__title"><h2 className="t-section-title b-ellipsis">{title}</h2>{subtitle && <div className="t-caption v3-muted">{subtitle}</div>}</div>
        <button type="button" className="v3-iconbtn" onClick={onClose} aria-label={t("common.close")}><X width={16} height={16} aria-hidden="true" /></button>
      </header>
      <div className="b-inspector__body">{children}</div>
      {footer && <footer className="b-inspector__foot">{footer}</footer>}
    </aside>
  );
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="b-section"><h3 className="t-subsection">{title}</h3>{children}</section>;
}

export function relAbs(locale: "en" | "vi", ts: unknown) { return <time title={absoluteTime(locale, ts)}>{relativeTime(locale, ts)}</time>; }

/** Page ids shown in the list-pane page list per group are computed in Shell; this maps shortcut letters. */
export const GOTO_KEYS: Record<string, PageId> = { i: "inbox", o: "overview", a: "ai" };
export function useIsPersonal() { return useV3().preset === "personal"; }
