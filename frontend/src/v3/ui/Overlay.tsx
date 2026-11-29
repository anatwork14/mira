import React, { useEffect, useId, useRef, useState } from "react";
/** Tooltip: shown on hover and keyboard focus; Escape hides; content is referenced by aria-describedby. */
export function Tooltip({ text, children }: { text: string; children: React.ReactElement }) {
  const id = useId(); const [open, setOpen] = useState(false);
  return <span className="ui-tooltip-wrap" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}>{React.cloneElement(children as React.ReactElement<any>, { "aria-describedby": id })}{open && <span role="tooltip" id={id} className="ui-tooltip t-caption">{text}</span>}</span>;
}
export interface MenuItemDef { id: string; label: string; onSelect: () => void; danger?: boolean; }
/** Menu button: Enter/Space/ArrowDown opens, arrows move, Escape closes and returns focus to the trigger. */
export function Menu({ label, items, trigger }: { label: string; items: MenuItemDef[]; trigger?: React.ReactNode }) {
  const [open, setOpen] = useState(false); const [idx, setIdx] = useState(0); const btn = useRef<HTMLButtonElement>(null); const list = useRef<HTMLUListElement>(null);
  useEffect(() => { if (open) list.current?.querySelectorAll<HTMLElement>("[role=menuitem]")[idx]?.focus(); }, [open, idx]);
  const close = () => { setOpen(false); btn.current?.focus(); };
  return (
    <div className="ui-menu">
      <button ref={btn} type="button" className="ui-btn" data-variant="secondary" data-size="md" aria-haspopup="menu" aria-expanded={open} aria-label={label} onClick={() => { setIdx(0); setOpen((o) => !o); }} onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setIdx(0); setOpen(true); } }}>{trigger ?? label}</button>
      {open && <ul ref={list} role="menu" aria-label={label} className="ui-menu__list" onKeyDown={(e) => { if (e.key === "Escape") { e.preventDefault(); close(); } else if (e.key === "ArrowDown") { e.preventDefault(); setIdx((i) => (i + 1) % items.length); } else if (e.key === "ArrowUp") { e.preventDefault(); setIdx((i) => (i - 1 + items.length) % items.length); } }}>
        {items.map((it, i) => <li key={it.id} role="none"><button role="menuitem" type="button" tabIndex={i === idx ? 0 : -1} className="ui-menu__item" data-danger={it.danger || undefined} onClick={() => { it.onSelect(); close(); }}>{it.label}</button></li>)}
      </ul>}
    </div>
  );
}
