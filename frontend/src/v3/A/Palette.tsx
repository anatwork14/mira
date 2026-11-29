import React, { useEffect, useMemo, useRef, useState } from "react";
import { Dialog } from "../components/Dialog";
import { Icon } from "../components/NavIcon";
import { NAV } from "../nav";
import { useActivity } from "../data";
import { useT } from "../context";
import type { Route } from "../types";

interface Item { id: string; label: string; hint: string; icon: string; route: Route; }

/** Command palette (APG combobox + listbox inside a modal dialog): pages AND recent hosts, arrows/Enter/Escape, focus returns to the opener. */
export function Palette({ open, onClose, navigate }: { open: boolean; onClose: () => void; navigate: (r: Route) => void }) {
  const t = useT(); const [q, setQ] = useState(""); const [active, setActive] = useState(0); const input = useRef<HTMLInputElement>(null);
  const events = useActivity(60);
  const items = useMemo<Item[]>(() => {
    const pages: Item[] = NAV.map((n) => ({ id: `p-${n.id}`, label: t(n.labelKey), hint: t("a.palette.pages"), icon: n.icon, route: { page: n.id } }));
    const seen = new Set<string>(); const hosts: Item[] = [];
    for (const e of events.data || []) { if (seen.has(e.host)) continue; seen.add(e.host); hosts.push({ id: `h-${e.host}`, label: e.host, hint: t("a.palette.host"), icon: "Globe", route: { page: "activity", eventId: e.id } }); if (hosts.length >= 8) break; }
    const needle = q.trim().toLowerCase();
    return [...pages, ...hosts].filter((i) => !needle || i.label.toLowerCase().includes(needle));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, events.data, t("nav.overview")]);
  useEffect(() => { if (open) { setQ(""); setActive(0); const id = window.setTimeout(() => input.current?.focus(), 0); return () => window.clearTimeout(id); } }, [open]);
  useEffect(() => { setActive(0); }, [q]);
  const go = (i: Item | undefined) => { if (!i) return; onClose(); navigate(i.route); };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(items.length - 1, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); go(items[active]); }
  };
  return (
    <Dialog open={open} onClose={onClose} title={t("shell.search")} width={560}>
      <div className="a-palette">
        <input ref={input} className="v3-input a-palette__input" role="combobox" aria-expanded="true" aria-controls="a-palette-list" aria-activedescendant={items[active] ? `a-pal-${items[active].id}` : undefined} aria-label={t("shell.searchPlaceholder")}
          placeholder={t("shell.searchPlaceholder")} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} />
        <ul id="a-palette-list" role="listbox" className="a-palette__list" aria-label={t("shell.search")}>
          {items.length === 0 && <li className="a-palette__empty t-body-small v3-muted" role="presentation">{t("a.palette.empty")}</li>}
          {items.map((i, idx) => (
            <li key={i.id} id={`a-pal-${i.id}`} role="option" aria-selected={idx === active} className="a-palette__item" data-active={idx === active ? "true" : undefined} onMouseEnter={() => setActive(idx)} onClick={() => go(i)}>
              <Icon name={i.icon} /><span className="t-body-small a-palette__label">{i.label}</span><span className="t-caption v3-muted">{i.hint}</span>
            </li>
          ))}
        </ul>
      </div>
    </Dialog>
  );
}
