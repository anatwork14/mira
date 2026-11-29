import React, { useRef } from "react";
export interface TabItem { id: string; label: string; count?: number; }
/** Underline tabs; roving tabindex; Left/Right/Home/End move AND activate (automatic activation). */
export function Tabs({ items, value, onChange, label }: { items: TabItem[]; value: string; onChange: (id: string) => void; label?: string }) {
  const refs = useRef<Record<string, HTMLButtonElement | null>>({});
  const move = (i: number) => { const it = items[(i + items.length) % items.length]; onChange(it.id); refs.current[it.id]?.focus(); };
  return (
    <div role="tablist" aria-label={label} className="ui-tabs" onKeyDown={(e) => { const i = items.findIndex((x) => x.id === value); if (e.key === "ArrowRight") { e.preventDefault(); move(i + 1); } else if (e.key === "ArrowLeft") { e.preventDefault(); move(i - 1); } else if (e.key === "Home") { e.preventDefault(); move(0); } else if (e.key === "End") { e.preventDefault(); move(items.length - 1); } }}>
      {items.map((it) => <button key={it.id} ref={(el) => { refs.current[it.id] = el; }} role="tab" id={`tab-${it.id}`} aria-selected={it.id === value} aria-controls={`panel-${it.id}`} tabIndex={it.id === value ? 0 : -1} className="ui-tab" onClick={() => onChange(it.id)}>{it.label}{it.count !== undefined && <span className="ui-tab__count t-caption">{it.count}</span>}</button>)}
    </div>
  );
}
export function TabPanel({ id, active, children }: { id: string; active: boolean; children: React.ReactNode }) { return <div role="tabpanel" id={`panel-${id}`} aria-labelledby={`tab-${id}`} hidden={!active} tabIndex={0}>{active ? children : null}</div>; }
